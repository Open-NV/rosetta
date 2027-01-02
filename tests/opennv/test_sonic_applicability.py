"""Offline checks for the isolated pinned SONiC VS FRR syntax probe."""

import hashlib
import json

import pytest

from lab.sonic.applicability import probe

CID = "f" * 64


def expected_result(case):
    if case["expect_syntax"]:
        return {"exit": 0, "diagnostic": False, "unknown_command": False}
    return {"exit": 2, "diagnostic": True, "unknown_command": True}


def test_pinned_cases_are_syntax_only_and_have_positive_controls():
    raw = probe.CASES.read_bytes()
    cases = json.loads(raw)
    assert hashlib.sha256(raw).hexdigest() == probe.CASES_SHA
    assert len(cases) == 6
    assert {case["id"] for case in cases} == {
        "hsrp-v1-interface",
        "hsrp-v2-interface",
        "iosxr-rpl-entry",
        "iosxr-rpl-condition",
        "ospf-control",
        "route-map-control",
    }
    assert sum(case["expect_syntax"] for case in cases) == 2
    assert probe.IMAGE == probe.PIN["image_config_id"]
    assert "CONFIG_DB" in probe.LIMITATION and "other distributions" in probe.LIMITATION


def test_expected_statuses_are_exact_and_nonzero_exit_is_not_acceptance():
    cases = json.loads(probe.CASES.read_bytes())
    for case in cases:
        expected = expected_result(case)
        assert probe.accepted(case, expected)
        assert not probe.accepted(case, dict(expected, exit=124))
        assert not probe.accepted(
            case, dict(expected, unknown_command=not expected["unknown_command"])
        )


@pytest.mark.parametrize(
    "scenario", ["pass", "occupied", "ownership", "network", "unexpected-parser-result"]
)
def test_isolated_lifecycle_checks_ownership_and_cleans_only_its_container(monkeypatch, scenario):
    calls = []
    labels = {}
    cases = json.loads(probe.CASES.read_bytes())

    def fake(*args, timeout=15):
        calls.append(args)
        if args[0] == "ps":
            return CID if scenario == "occupied" else ""
        if args[0] == "create":
            assert args[args.index("--name") + 1] == probe.NAME
            key, value = args[args.index("--label") + 1].split("=", 1)
            labels[key] = value
            assert args[args.index("--pull") + 1] == "never"
            assert args[args.index("--network") + 1] == "none"
            assert args[args.index("--user") + 1] == "frr"
            assert args[args.index("--read-only") + 1] == "--cap-drop"
            assert args[args.index("--entrypoint") + 1] == "/usr/bin/python3"
            assert "--privileged" not in args and "-v" not in args
            assert json.loads(args[-1]) == [case["native"] for case in cases]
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
                            "Labels": {} if scenario == "ownership" else labels,
                            "User": "frr",
                            "Entrypoint": ["/usr/bin/python3"],
                        },
                        "HostConfig": {
                            "PidsLimit": 32,
                            "CapAdd": None,
                            "Devices": [],
                            "SecurityOpt": ["no-new-privileges"],
                            "NetworkMode": "bridge" if scenario == "network" else "none",
                            "Privileged": False,
                            "ReadonlyRootfs": True,
                            "NanoCpus": 500000000,
                            "Memory": 512 * 1024**2,
                            "MemorySwap": 512 * 1024**2,
                            "PortBindings": {},
                            "Binds": [],
                            "Tmpfs": {"/tmp": "noexec"},
                            "CapDrop": ["ALL"],
                        },
                    }
                ]
            )
        if args[0] == "start":
            assert args[1:] == ("--attach", CID)
            results = [expected_result(case) for case in cases]
            if scenario == "unexpected-parser-result":
                results[0] = {"exit": 0, "diagnostic": False, "unknown_command": False}
            return json.dumps({"results": results})
        assert args == ("rm", "--force", CID)
        return CID

    monkeypatch.setattr(probe, "docker", fake)
    if scenario in {"occupied", "ownership", "network"}:
        with pytest.raises(ValueError):
            probe.probe()
    else:
        result = probe.probe()
        assert result["matched"] is (scenario == "pass")
        assert result["config_db_applied"] is False
        assert result["routing_daemons_started"] is False
        assert result["traffic_generated"] is False
    operations = [call[0] for call in calls]
    assert ("rm" in operations) == (scenario not in {"occupied", "ownership"})
    assert ("start" in operations) == (scenario not in {"occupied", "ownership", "network"})


def test_modified_case_file_never_reaches_docker(tmp_path, monkeypatch):
    changed = tmp_path / "cases.json"
    changed.write_bytes(probe.CASES.read_bytes() + b" ")
    monkeypatch.setattr(probe, "CASES", changed)
    monkeypatch.setattr(
        probe, "docker", lambda *args, **kwargs: pytest.fail("Docker must not be called")
    )
    with pytest.raises(ValueError):
        probe.probe()


def test_pinned_sonic_parser_results_from_the_disposable_container():
    recorded = json.loads(
        (probe.ROOT / "fixtures/captures/sonic/applicability/observations.json").read_text()
    )
    assert recorded["build"] == probe.PIN["build_label"]
    assert recorded["image_config_id"] == probe.IMAGE
    assert recorded["archive_sha256"] == probe.PIN["artifact_sha256"]
    assert recorded["cases_sha256"] == probe.CASES_SHA
    assert recorded["command"] == "vtysh -C -f" and recorded["matched"] is True
    assert recorded["results"] == {
        case["id"]: expected_result(case) for case in json.loads(probe.CASES.read_text())
    }
    assert recorded["network"] == "none" and recorded["read_only_root"] is True
    assert recorded["scope_limit"] == probe.LIMITATION
    for key in ("config_db_applied", "routing_daemons_started", "traffic_generated"):
        assert recorded[key] is False
