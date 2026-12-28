"""Offline checks for the isolated SONiC packaged-FRR SR-MPLS parser probe."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from lab.sonic.segment import probe
from opennv_rosetta import ConfigError, parse

ROOT = Path(__file__).parents[2]
CASES = json.loads(probe.CASES.read_text())
CID = "f" * 64


def test_segment_manifest_is_hash_pinned_and_has_positive_negative_controls():
    assert hashlib.sha256(probe.CASES.read_bytes()).hexdigest() == probe.CASES_SHA
    assert len(CASES) == 6
    assert {case["feature"] for case in CASES} == {"IS-IS"}
    assert sum(case["expect_syntax"] for case in CASES) == 4
    assert len({case["id"] for case in CASES}) == 6
    assert all(case["id"].startswith("segment-") for case in CASES)
    assert all(case["assumption"] and case["source"].endswith("#segment-routing") for case in CASES)
    assert all(case["native"].endswith("\n") for case in CASES)


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_cases_are_frr_fragments_not_sonic_config_db(case):
    with pytest.raises(ConfigError):
        parse("sonic", case["native"])


def test_positive_cases_cover_documented_is_is_sr_mpls_forms():
    positives = [case["native"] for case in CASES if case["expect_syntax"]]
    joined = "\n".join(positives)
    for command in (
        "segment-routing on",
        "segment-routing global-block 16000 23999",
        "segment-routing prefix 192.0.2.1/32 index 101",
        "segment-routing node-msd 8",
        "segment-routing prefix 2001:db8:100::1/128 index 102 explicit-null",
        "segment-routing prefix 192.0.2.4/32 absolute 16004 no-php-flag",
    ):
        assert command in joined
    assert all("interface Ethernet0" in native for native in positives)


def test_negative_controls_are_explicit_unknown_children():
    negatives = [case for case in CASES if not case["expect_syntax"]]
    assert len(negatives) == 2
    assert all("rosetta-invalid" in case["native"] for case in negatives)


def _inspect_result(labels):
    return json.dumps(
        [
            {
                "Id": CID,
                "Name": "/" + probe.NAME,
                "Image": probe.shared.IMAGE,
                "Mounts": [],
                "Config": {
                    "User": "frr",
                    "Entrypoint": ["/usr/bin/python3"],
                    "Labels": labels,
                },
                "HostConfig": {
                    "NetworkMode": "none",
                    "Privileged": False,
                    "ReadonlyRootfs": True,
                    "NanoCpus": 500000000,
                    "Memory": 512 * 1024**2,
                    "MemorySwap": 512 * 1024**2,
                    "PortBindings": {},
                    "Binds": [],
                    "CapDrop": ["ALL"],
                    "Tmpfs": {"/tmp": "noexec"},
                    "PidsLimit": 32,
                    "SecurityOpt": ["no-new-privileges"],
                    "CapAdd": None,
                    "Devices": [],
                },
            }
        ]
    )


def test_parameterized_runner_uses_isolated_owned_container_and_removes_it(monkeypatch):
    calls = []
    labels = {}
    results = [
        {"exit": 0, "diagnostic": False, "unknown_command": False}
        if case["expect_syntax"]
        else {"exit": 2, "diagnostic": True, "unknown_command": True}
        for case in CASES
    ]

    def fake(*args, **kwargs):
        calls.append(args)
        if args[0] == "ps":
            assert args[3] == "name=^/" + probe.NAME + "$"
            return ""
        if args[0] == "create":
            assert args[args.index("--name") + 1] == probe.NAME
            assert args[args.index("--network") + 1] == "none"
            assert args[args.index("--cpus") + 1] == "0.5"
            assert args[args.index("--read-only")] == "--read-only"
            assert args[args.index("--cap-drop") + 1] == "ALL"
            assert args[args.index("--label") + 1].startswith(probe.OWNER + "=")
            assert "-v" not in args and "--privileged" not in args
            i = args.index(probe.shared.GUEST)
            assert json.loads(args[i + 1]) == [case["native"] for case in CASES]
            assert json.loads(args[i + 2]) == ["isisd"]
            return CID
        if args[0] == "inspect":
            return _inspect_result(labels)
        if args[0] == "start":
            assert args == ("start", "--attach", CID)
            return json.dumps(
                {
                    "daemons": {"isisd": {"executable": True, "packaged_setting": "no"}},
                    "results": results,
                }
            )
        assert args == ("rm", "--force", CID)
        return CID

    def record_label(*args, **kwargs):
        if args and args[0] == "create":
            label = args[args.index("--label") + 1]
            labels[label.split("=", 1)[0]] = label.split("=", 1)[1]
        return fake(*args, **kwargs)

    monkeypatch.setattr(probe.shared, "docker", record_label)
    report = probe.probe()
    assert report["matched"] is True
    assert report["mode"] == "experimental-sr-mpls-frr-syntax-only"
    assert report["routing_daemons_started"] is False
    assert report["config_db_applied"] is False and report["traffic_generated"] is False
    assert [call[0] for call in calls] == ["ps", "create", "inspect", "start", "inspect", "rm"]


def test_frozen_sonic_parser_outcomes_are_scoped_to_experimental_frr_syntax():
    record = json.loads((ROOT / "fixtures/captures/sonic/segment/vtysh.json").read_text())
    assert record["image_config_id"] == probe.shared.IMAGE
    assert record["build"] == probe.shared.PIN["build_label"]
    assert record["archive_sha256"] == probe.shared.PIN["artifact_sha256"]
    assert record["cases_sha256"] == probe.CASES_SHA
    assert record["matched"] is True and record["command"] == "vtysh -C -f"
    assert record["network"] == "none" and record["read_only_root"] is True
    assert record["cpu_limit"] == 0.5 and record["memory_mib"] == 512
    assert record["mode"] == "experimental-sr-mpls-frr-syntax-only"
    for key in ("config_db_applied", "routing_daemons_started", "traffic_generated"):
        assert record[key] is False
    assert set(record["results"]) == {case["id"] for case in CASES}
    probe.shared.check_report(
        {"daemons": record["daemons"], "results": list(record["results"].values())},
        len(CASES),
        probe.FEATURE_DAEMONS,
    )
    assert record["daemons"]["isisd"] == {"executable": True, "packaged_setting": "no"}
    for case in CASES:
        assert probe.shared.accepted(case, record["results"][case["id"]])
