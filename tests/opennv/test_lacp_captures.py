"""Replay only the allowlisted cEOS command and packet evidence."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.eos.campaign.validate_report import validate_report
from opennv_rosetta import check_device
from tools.eos_campaign_audit import inspect_case

REPO = Path(__file__).resolve().parents[2]
CAPTURES = REPO / "fixtures/captures/eos/lacp"
WORKERS = REPO / "lab/eos/lacp"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(name):
    doc = json.loads((CAPTURES / name).read_text())
    assert doc["network_mode"] == "none"
    return doc


@pytest.mark.parametrize("name", ["trial-1.json", "trial-2.json", "trial-3.json", "minimum-1.json"])
def test_replay_full_command_groups_and_retained_settings(name):
    report = load(name)
    minimum = name.startswith("minimum")
    plan = "minimum" if minimum else "peer"
    assert report["case_set_id"] == f"eos-lacp-{plan}-v1"
    assert report["overall_status"] == "passed" and report["raw_cli_output_retained"] is False
    expected = [
        "minimum-two-routed-bundle" if minimum else "routed-lag",
        "first-active-member",
        "second-active-member",
        "separate-routed-link",
    ]
    assert [(r[0], r[1]) for r in validate_report(CAPTURES / name)] == [
        (case_id, "passed") for case_id in expected
    ]
    cases = report["cases"]
    assert [case["id"] for case in cases] == expected
    for case in cases:
        replay = inspect_case(case, name)
        assert replay["comparison"] in ("identical", "equivalent-model")

    def combined(key):
        return "!\n".join("\n".join(c[key]) + "\n" for c in cases)

    topology = "minimum" if minimum else "routed"
    cases_by_id = {
        c["id"]: c for c in json.loads((REPO / "fixtures/research/eos.json").read_text())
    }
    native = cases_by_id[f"eos-lacp-{topology}-topology"]["native"]
    assert native == combined("expected_readback")
    result = check_device("eos", native, readback=combined("readback"))
    assert result.comparison == "equivalent-model"
    for side in (result.candidate, result.readback):
        assert side.round_trip and not side.unresolved
        assert "lacp-peer-and-platform-review-required" in side.issues
        assert ("lacp-global-review-timer-affects-all-bundles" in side.issues) == minimum
    assert not result.passed_offline_checks
    changed = combined("readback").replace("lacp port-priority 8192", "lacp port-priority 8191")
    assert check_device("eos", native, readback=changed).comparison == "different"


def behavior(name, config, worker):
    doc = load(name)
    assert doc["raw_cli_retained"] is False
    assert doc["config_sha256"] == digest(CAPTURES / config)
    assert doc["worker_sha256"] == digest(WORKERS / worker)
    commands = load(config)
    assert doc["case_set_id"] == commands["case_set_id"]
    assert doc["captured_utc"] >= commands["captured_utc"]
    assert doc["peer_bond"] == "802.3ad"
    assert doc["peer_namespaces"] == ["rosetta-lacp", "rosetta-far"]
    return doc


def states(members):
    return {f"{p}_collecting_distributing": members for p in ("actor", "partner", "linux")}


def test_negotiation_both_single_total_loss_and_recovery():
    report = behavior("failover-3.json", "trial-3.json", "invoke.py")
    assert report["actor_priority"] == 24576
    assert report["member_priorities"] == [4096, 8192]
    assert report["pings_per_direction"] == 3
    expected = []
    for phase, members in (
        ("both", [2, 3]),
        ("loss-2", [3]),
        ("rejoin-2", [2, 3]),
        ("loss-3", [2]),
        ("all-down", []),
        ("restored", [2, 3]),
    ):
        transit = (
            {"line_protocol": "up", "far_to_bond": 3, "bond_to_far": 3}
            if members
            else {"line_protocol": "lowerLayerDown", "far_to_bond": 0, "far_to_gateway": 3}
        )
        expected.append({"phase": phase, **states(members), **transit})
    assert report["observations"] == expected


def test_interrupted_checkpoints_are_distinct_from_full_recovery():
    partial = load("incomplete-2.json")
    assert partial["config_sha256"] == digest(CAPTURES / "trial-2.json")
    assert partial["raw_cli_retained"] is False
    assert partial["error"] == "unexpected aggregate line protocol"
    assert partial["stopped_at"] == "all-down" and partial["recovery_observed"] is False
    assert partial["observations"] == load("failover-3.json")["observations"][:4]


def test_minimum_two_and_zero_review_interval_stop_transit_with_one_link_up():
    report = behavior("threshold-1.json", "minimum-1.json", "minimum.py")
    assert report["base_sha256"] == digest(WORKERS / "invoke.py")
    assert (report["min_links"], report["review_interval"], report["pings_per_phase"]) == (2, 0, 3)
    success = {"line_protocol": "up", "far_to_bond": 3, "far_to_gateway": 3, **states([2, 3])}
    assert report["observations"] == [
        {"phase": "both", **success},
        {
            "phase": "loss-2",
            "line_protocol": "lowerLayerDown",
            "link_status": "notconnect",
            "peer_admin_up": [3],
            "far_to_bond": 0,
            "far_to_gateway": 3,
        },
        {"phase": "restored", **success},
    ]
