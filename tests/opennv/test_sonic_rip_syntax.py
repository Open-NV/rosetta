"""FRR syntax and isolation checks, entirely offline in CI."""

import csv
import hashlib
import json
from pathlib import Path

import pytest

from lab.sonic.rip import probe
from opennv_rosetta import ConfigError, parse

ROOT = Path(__file__).parents[2]
CASES = json.loads(probe.CASES.read_bytes())
REPORT = json.loads((ROOT / "fixtures/captures/sonic/rip/vtysh.json").read_text())
CID = "f" * 64


def test_pinned_syntax_report_does_not_promote_config_db_support():
    assert REPORT["image_config_id"] == probe.IMAGE
    assert REPORT["archive_sha256"] == probe.PIN["artifact_sha256"]
    assert REPORT["build"] == probe.PIN["build_label"]
    assert (
        REPORT["cases_sha256"]
        == probe.CASES_SHA
        == hashlib.sha256(probe.CASES.read_bytes()).hexdigest()
    )
    assert REPORT["command"] == "vtysh -C -f"
    assert REPORT["matched"] is True
    assert REPORT["network"] == "none" and REPORT["read_only_root"] is True
    assert (
        REPORT["image_user"] == "frr" and REPORT["memory_mib"] == 512 and REPORT["cpu_limit"] == 0.5
    )
    for key in ("config_db_applied", "daemons_started", "traffic_generated"):
        assert REPORT[key] is False
    assert REPORT["daemons"] == {
        key: {"executable": True, "packaged_setting": "no"} for key in ("ripd", "ripngd")
    }
    assert set(REPORT["results"]) == {c["id"] for c in CASES}
    assert len(CASES) == len(REPORT["results"]) == 14
    assert sum(c["expect_syntax"] for c in CASES) == 10
    with (ROOT / "inventory/gaps.csv").open() as stream:
        (row,) = [
            r
            for r in csv.DictReader(stream)
            if r["platform"] == "sonic" and r["feature"] == "RIP and RIPng"
        ]
    assert row["primary_case"] == "missing" and row["lab_plan"] == "P"
    assert row["local_observations"].split() == [
        "local-syntax",
        "local-incomplete",
        "local-readback",
        "local-control-plane",
        "local-reachability",  # Separate cEOS and FRR link trial, independent of CONFIG_DB.
    ]
    assert "native CONFIG_DB integration and persistence" in row["open_checks"]


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_each_syntax_result_and_control(case):
    result = REPORT["results"][case["id"]]
    assert probe.accepted(case, result)
    negative = "-invalid-" in case["id"]
    assert case["expect_syntax"] is not negative
    assert result["exit"] == (2 if negative else 0)
    assert result["unknown_command"] is negative
    assert result["diagnostic"] is negative
    assert not probe.accepted(case, dict(result, exit=124))
    assert (
        case["source"]
        == "https://docs.frrouting.org/en/latest/"
        + ("ripngd" if case["id"].startswith("ripng") else "ripd")
        + ".html"
    )
    with pytest.raises(ConfigError):
        parse("sonic", case["native"])


@pytest.mark.parametrize("family", ["rip", "ripng"])
def test_extranet_filters_agree_at_opposite_ends(family):
    def endpoints(side):
        lines = next(
            c["native"].splitlines() for c in CASES if c["id"] == f"{family}-partner-{side}"
        )
        assert lines[-1].endswith("PARTNER-OUT out Ethernet0")
        assert lines[-2].endswith("PARTNER-IN in Ethernet0")
        return tuple(line.split()[-1] for line in lines[:2])

    west, east = endpoints("west"), endpoints("east")
    assert west == east[::-1] and west[0] != west[1]


@pytest.mark.parametrize(
    "scenario",
    [
        "ok",
        "occupied",
        "network",
        "ownership",
        "missing-results",
        "foreign-output",
        "timeout",
        "unrecognized-exit",
    ],
)
def test_guest_lifecycle_and_output_boundary(monkeypatch, scenario):
    calls = []
    labels = {}

    def fake(*args, **kwargs):
        calls.append(args)
        if args[0] == "ps":
            return CID if scenario == "occupied" else ""
        if args[0] == "create":
            key, value = args[args.index("--label") + 1].split("=", 1)
            labels[key] = value
            assert args[args.index("--name") + 1] == probe.NAME
            assert args[args.index("--pull") + 1] == "never"
            assert args[args.index("--network") + 1] == "none"
            assert args[args.index("--entrypoint") + 1] == "/usr/bin/python3"
            assert args[args.index("--user") + 1] == "frr"
            assert args[args.index("--cap-drop") + 1] == "ALL"
            assert args[args.index("--security-opt") + 1] == "no-new-privileges"
            assert "--privileged" not in args and "--read-only" in args and "-v" not in args
            assert args[-5:][:4] == (probe.IMAGE, "-I", "-c", probe.GUEST)
            assert json.loads(args[-1]) == [row["native"] for row in CASES]
            return CID
        if args[0] == "inspect":
            assert args[1] == CID
            return json.dumps(
                [
                    {
                        "Id": CID,
                        "Name": "/" + probe.NAME,
                        "Image": probe.IMAGE,
                        "Mounts": [],
                        "Config": {
                            "User": "frr",
                            "Entrypoint": ["/usr/bin/python3"],
                            "Labels": {} if scenario == "ownership" else labels,
                        },
                        "HostConfig": {
                            "NetworkMode": "bridge" if scenario == "network" else "none",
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
        if args[0] == "start":
            assert args[1:] == ("--attach", CID)
            if scenario == "timeout":
                raise TimeoutError
            results = [dict(REPORT["results"][row["id"]]) for row in CASES]
            if scenario == "missing-results":
                results.pop()
            if scenario == "foreign-output":
                results[1]["raw"] = "forbidden"
            if scenario == "unrecognized-exit":
                results[-1]["exit"] = 124
            return json.dumps({"daemons": REPORT["daemons"], "results": results})
        assert args == ("rm", "--force", CID)
        return CID

    monkeypatch.setattr(probe, "docker", fake)
    if scenario in {"ok", "unrecognized-exit"}:
        assert probe.probe()["matched"] is (scenario == "ok")
    else:
        with pytest.raises((ValueError, TimeoutError)):
            probe.probe()
    steps = [r[0] for r in calls]
    assert ("rm" in steps) == (scenario not in {"occupied", "ownership"})
    assert ("start" in steps) == (scenario not in {"occupied", "ownership", "network"})
    if scenario == "occupied":
        assert steps == ["ps"]


def test_changed_inputs_never_start_a_guest(tmp_path, monkeypatch):
    path = tmp_path / "cases.json"
    path.write_bytes(probe.CASES.read_bytes() + b" ")
    monkeypatch.setattr(probe, "CASES", path)
    monkeypatch.setattr(probe, "docker", lambda *args: pytest.fail("Unexpected Docker request"))
    with pytest.raises(ValueError):
        probe.probe()
