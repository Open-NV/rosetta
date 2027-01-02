"""Offline replay checks for the fixed cEOS routing applicability probe."""

import json
from pathlib import Path

import pytest

from lab.eos.applicability.probe import CASES, IMAGE, checked_report


def sample_report():
    rows = []
    for case, command, prompt, after in CASES:
        status = "accepted"
        actual = after
        if case in {"hsrp-v1", "hsrp-v2", "eigrp", "rpl"} and not command.startswith("interface "):
            status, actual = "cli_rejected", prompt
        if case == "hsrp-v2" and command == "standby 42 ip 192.0.2.42":
            status, actual = "not_run", rows[-1]["actual_prompt"]
        if case == "rpl" and command != "route-policy ROSETTA-APPLICABILITY":
            status, actual = "not_run", rows[-1]["actual_prompt"]
        rows.append(
            {
                "case": case,
                "command": command,
                "prompt": prompt,
                "status": status,
                "actual_prompt": actual,
            }
        )
    return {"image": IMAGE, "complete": True, "checks": rows}


def test_replay_keeps_native_positive_controls_and_candidate_results_separate():
    capture = (
        Path(__file__).resolve().parents[2]
        / "fixtures/captures/eos/applicability/observations.json"
    )
    report = json.loads(capture.read_text())
    assert report == sample_report()
    rows = checked_report(report)
    outcomes = {(row["case"], row["command"]): row["status"] for row in rows}
    assert outcomes[("vrrp-control", "vrrp 42 ipv4 192.0.2.42")] == "accepted"
    assert outcomes[("hsrp-v1", "standby 42 ip 192.0.2.42")] == "cli_rejected"
    assert outcomes[("hsrp-v2", "standby version 2")] == "cli_rejected"
    assert outcomes[("hsrp-v2", "standby 42 ip 192.0.2.42")] == "not_run"
    assert outcomes[("ospf-control", "router ospf 42")] == "accepted"
    assert outcomes[("eigrp", "router eigrp 64512")] == "cli_rejected"
    assert outcomes[("rpl", "route-policy ROSETTA-APPLICABILITY")] == "cli_rejected"
    assert outcomes[("rpl", "pass")] == "not_run"
    assert outcomes[("route-map-control", "set local-preference 125")] == "accepted"


def test_replay_rejects_a_failed_positive_control():
    report = sample_report()
    report["checks"][1]["status"] = "cli_rejected"
    report["checks"][1]["actual_prompt"] = "interface"
    with pytest.raises(ValueError, match="positive control"):
        checked_report(report)


def test_replay_accepts_a_complete_rpl_prompt_sequence():
    report = sample_report()
    for row, (_, _, _, after) in zip(report["checks"], CASES, strict=True):
        if row["case"] == "rpl":
            row["status"] = "accepted"
            row["actual_prompt"] = after
    assert [row["status"] for row in checked_report(report) if row["case"] == "rpl"] == [
        "accepted",
        "accepted",
        "accepted",
        "accepted",
        "accepted",
    ]


def test_replay_rejects_unplanned_commands_and_wrong_image():
    report = sample_report()
    report["checks"][0]["command"] = "interface Ethernet1"
    with pytest.raises(ValueError, match="fixed probe"):
        checked_report(report)
    report = sample_report()
    report["image"] = "cEOSarm-lab-other"
    with pytest.raises(ValueError, match="image"):
        checked_report(report)
