"""Offline checks for the isolated packaged-FRR split-mode syntax probe."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from lab.sonic.split import probe
from opennv_rosetta import ConfigError, parse

ROOT = Path(__file__).parents[2]
CASES = json.loads(probe.CASES.read_text())
CID = "f" * 64


def test_case_manifest_is_hash_pinned_and_covers_three_frr_families():
    assert hashlib.sha256(probe.CASES.read_bytes()).hexdigest() == probe.CASES_SHA
    assert len(CASES) == 9
    assert {case["feature"] for case in CASES} == set(probe.FEATURE_DAEMONS)
    assert sum(case["expect_syntax"] for case in CASES) == 6
    assert all(
        set(case) == {"id", "feature", "expect_syntax", "source", "native"} for case in CASES
    )
    assert all(case["native"].endswith("\n") for case in CASES)
    assert len({case["id"] for case in CASES}) == len(CASES)
    assert all(case["id"].startswith("split-") for case in CASES)


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_fragments_are_frr_native_not_sonic_config_db(case):
    assert case["source"].startswith("https://github.com/")
    with pytest.raises(ConfigError):
        parse("sonic", case["native"])


@pytest.mark.parametrize(
    ("case_id", "required_lines"),
    [
        ("split-ospfv3-interface", ("ipv6 ospf6 area 0.0.0.0", "ipv6 ospf6 cost 30")),
        ("split-ospfv3-passive-loopback", ("ipv6 ospf6 passive",)),
        ("split-isis-level2-p2p", ("isis network point-to-point", "is-type level-2-only")),
        ("split-isis-ipv6-topology", ("ipv6 router isis LAB6", "topology ipv6-unicast")),
        ("split-pbr-ipv4-source-group", ("match src-ip 198.51.100.0/24", "pbr-policy LAB-IN")),
        ("split-pbr-ipv6-destination-hop", ("match dst-ip 2001:db8:100::/64", "pbr-policy LAB6")),
    ],
)
def test_documented_variants_keep_interface_and_process_scope(case_id, required_lines):
    native = next(case["native"] for case in CASES if case["id"] == case_id)
    for line in required_lines:
        assert line in native
    assert native.count("interface ") <= 2


def test_negative_cases_are_deliberate_parser_failures():
    for case in CASES:
        if case["expect_syntax"] is False:
            assert "rosetta-invalid" in case["native"] or "seq 701" in case["native"]
    assert (
        next(case for case in CASES if case["id"] == "split-pbr-invalid-sequence")["expect_syntax"]
        is False
    )


def test_syntax_acceptance_is_exact_and_diagnostics_are_value_free():
    for case in CASES:
        expected = (
            {"exit": 0, "diagnostic": False, "unknown_command": False}
            if case["expect_syntax"]
            else {"exit": 2, "diagnostic": True, "unknown_command": True}
        )
        assert probe.accepted(case, expected)
        for changed in (
            dict(expected, exit=124),
            dict(expected, diagnostic=not expected["diagnostic"]),
            dict(expected, unknown_command=not expected["unknown_command"]),
        ):
            assert not probe.accepted(case, changed)


def _inspect_result(labels, *, name=probe.NAME, cid=CID, network="none"):
    return json.dumps(
        [
            {
                "Id": cid,
                "Name": "/" + name,
                "Image": probe.IMAGE,
                "Mounts": [],
                "Config": {
                    "User": "frr",
                    "Entrypoint": ["/usr/bin/python3"],
                    "Labels": labels,
                },
                "HostConfig": {
                    "NetworkMode": network,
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


@pytest.mark.parametrize("problem", ["name", "cid", "network", "owner"])
def test_container_verification_rejects_scope_or_ownership_drift(problem, monkeypatch):
    owner = {probe.OWNER: "run"}
    monkeypatch.setattr(
        probe,
        "docker",
        lambda *args, **kwargs: _inspect_result(
            {} if problem == "owner" else owner,
            name="foreign" if problem == "name" else probe.NAME,
            cid="e" * 64 if problem == "cid" else CID,
            network="bridge" if problem == "network" else "none",
        ),
    )
    with pytest.raises(ValueError):
        probe.verify_container(CID, "run")


def test_container_lifecycle_uses_network_none_owned_container_and_cleanup(monkeypatch):
    calls = []
    labels = {}
    report_rows = [
        {"exit": 0, "diagnostic": False, "unknown_command": False}
        if case["expect_syntax"]
        else {"exit": 2, "diagnostic": True, "unknown_command": True}
        for case in CASES
    ]

    def fake(*args, **kwargs):
        calls.append(args)
        if args[0] == "ps":
            return ""
        if args[0] == "create":
            labels[args[args.index("--label") + 1].split("=", 1)[0]] = args[
                args.index("--label") + 1
            ].split("=", 1)[1]
            assert args[args.index("--name") + 1] == probe.NAME
            assert args[args.index("--pull") + 1] == "never"
            assert args[args.index("--network") + 1] == "none"
            assert args[args.index("--cap-drop") + 1] == "ALL"
            assert args[args.index("--entrypoint") + 1] == "/usr/bin/python3"
            assert "--privileged" not in args and "-v" not in args
            assert args[-5:-1] == (probe.IMAGE, "-I", "-c", probe.GUEST)
            assert json.loads(args[-1]) == [case["native"] for case in CASES]
            return CID
        if args[0] == "inspect":
            assert args[1] == CID
            return _inspect_result(labels)
        if args[0] == "start":
            assert args == ("start", "--attach", CID)
            return json.dumps(
                {
                    "daemons": {
                        name: {"executable": True, "packaged_setting": "no"}
                        for name in probe.FEATURE_DAEMONS.values()
                    },
                    "results": report_rows,
                }
            )
        assert args == ("rm", "--force", CID)
        return CID

    monkeypatch.setattr(probe, "docker", fake)
    result = probe.probe()
    assert result["matched"] is True
    assert result["network"] == "none" and result["config_db_applied"] is False
    assert result["routing_daemons_started"] is False and result["traffic_generated"] is False
    assert [call[0] for call in calls] == ["ps", "create", "inspect", "start", "inspect", "rm"]


@pytest.mark.parametrize("failure", ["occupied", "unowned", "startup"])
def test_probe_refuses_collision_and_cleans_owned_container_after_failures(monkeypatch, failure):
    calls = []
    labels = {}

    def fake(*args, **kwargs):
        calls.append(args)
        if args[0] == "ps":
            return CID if failure == "occupied" else ""
        if args[0] == "create":
            label = args[args.index("--label") + 1]
            labels[label.split("=", 1)[0]] = label.split("=", 1)[1]
            return CID
        if args[0] == "inspect":
            if failure == "unowned":
                labels.clear()
            return _inspect_result(labels)
        if args[0] == "start":
            raise TimeoutError
        if args[0] == "rm":
            return CID
        raise AssertionError(args)

    monkeypatch.setattr(probe, "docker", fake)
    if failure == "occupied":
        with pytest.raises(ValueError):
            probe.probe()
        assert [call[0] for call in calls] == ["ps"]
    elif failure == "unowned":
        with pytest.raises(ValueError):
            probe.probe()
        assert not any(call[0] == "rm" for call in calls)
    else:
        with pytest.raises(TimeoutError):
            probe.probe()
        assert calls[-1] == ("rm", "--force", CID)


def test_changed_manifest_is_rejected_before_container_operations(tmp_path, monkeypatch):
    changed = tmp_path / "cases.json"
    changed.write_bytes(probe.CASES.read_bytes() + b" ")
    monkeypatch.setattr(probe, "CASES", changed)
    monkeypatch.setattr(probe, "docker", lambda *args, **kwargs: pytest.fail("Docker was called"))
    with pytest.raises(ValueError):
        probe.probe()


def test_packaged_vtysh_report_records_syntax_results_independently_of_runtime():
    record = json.loads((ROOT / "fixtures/captures/sonic/split/vtysh.json").read_text())
    assert record["image_config_id"] == probe.IMAGE
    assert record["build"] == probe.PIN["build_label"]
    assert record["archive_sha256"] == probe.PIN["artifact_sha256"]
    assert record["cases_sha256"] == probe.CASES_SHA
    assert record["matched"] is True and record["command"] == "vtysh -C -f"
    assert record["network"] == "none" and record["read_only_root"] is True
    assert record["cpu_limit"] == 0.5 and record["memory_mib"] == 512
    assert record["mode"] == "split-frr-file-syntax-only"
    for key in ("config_db_applied", "routing_daemons_started", "traffic_generated"):
        assert record[key] is False
    assert set(record["results"]) == {case["id"] for case in CASES}
    probe.check_report(
        {"daemons": record["daemons"], "results": list(record["results"].values())}, len(CASES)
    )
    for name in ("ospf6d", "isisd", "pbrd"):
        assert record["daemons"][name] == {"executable": True, "packaged_setting": "no"}
    for case in CASES:
        assert probe.accepted(case, record["results"][case["id"]])
