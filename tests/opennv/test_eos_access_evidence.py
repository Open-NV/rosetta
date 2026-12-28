"""Replay the captured EOS access campaign and explain its two readback gaps."""

from __future__ import annotations

import sys
from pathlib import Path

from opennv_rosetta import ROOT, parse

REPO = Path(__file__).parents[2]
CAMPAIGN_DIR = REPO / "lab" / "eos" / "campaign"
sys.path.insert(0, str(CAMPAIGN_DIR))

import validate_report  # noqa: E402

TRIAL = REPO / "fixtures" / "captures" / "eos" / "access" / "trial-1.json"


def test_access_trial_replays_exact_case_outcomes():
    assert validate_report.validate_report(TRIAL) == [
        ("sflow-global", "passed", [], [], "roundtrip"),
        ("mac-acl-ethernet1", "passed", [], [], "roundtrip"),
        (
            "port-security-ethernet2",
            "readback_mismatch",
            ["   switchport mode access"],
            [],
            "roundtrip",
        ),
        ("dot1x-global", "passed", [], [], "roundtrip"),
        (
            "dot1x-authenticator-ethernet3",
            "readback_mismatch",
            ["   switchport mode access"],
            [],
            "roundtrip",
        ),
    ]


def test_typed_access_mismatches_are_only_the_missing_mode_lines():
    import json

    report = json.loads(TRIAL.read_text(encoding="utf-8"))
    cases = {case["id"]: case for case in report["cases"]}
    for case_id, interface_name in (
        ("port-security-ethernet2", "Ethernet2"),
        ("dot1x-authenticator-ethernet3", "Ethernet3"),
    ):
        case = cases[case_id]
        assert case["missing"] == ["   switchport mode access"]
        expected = parse("eos", "\n".join(case["expected_readback"]) + "\n")[ROOT]
        observed = parse("eos", "\n".join(case["readback"]) + "\n")[ROOT]
        expected_interfaces = expected["interfaces"]["interface"]
        observed_interfaces = observed["interfaces"]["interface"]
        assert [row["name"] for row in expected_interfaces] == [interface_name]
        assert [row["name"] for row in observed_interfaces] == [interface_name]
        expected_interfaces[0]["config"].pop("mode")
        assert expected == observed
