"""Offline checks for the additive EOS access-services campaign."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
CAMPAIGN_DIR = ROOT / "lab" / "eos" / "campaign"
sys.path.insert(0, str(CAMPAIGN_DIR))

import run as campaign  # noqa: E402
import validate_report  # noqa: E402


def test_access_manifest_is_fixed_and_allows_only_the_five_requested_cases():
    case_set_id, cases, markers = campaign.get_case_set("eos-access-v1")
    assert case_set_id == "eos-access-v1"
    assert {case["id"] for case in cases} == {
        "sflow-global",
        "mac-acl-ethernet1",
        "port-security-ethernet2",
        "dot1x-global",
        "dot1x-authenticator-ethernet3",
    }
    assert markers
    campaign.validate_cases(cases)
    assert all(case["source"].startswith("https://www.arista.com/") for case in cases)
    assert all(
        validate_report._typed_parse_status(case["expected"]) == "roundtrip" for case in cases
    )


def test_mac_acl_case_requires_named_acl_and_ingress_binding_on_ethernet1():
    _, cases, _ = campaign.get_case_set("eos-access-v1")
    case = next(row for row in cases if row["id"] == "mac-acl-ethernet1")
    assert [(step["command"], step["mode"]) for step in case["steps"]] == [
        ("configure", "global"),
        ("mac access-list LAB-ACCESS", "mac-acl"),
        ("10 permit any any", "mac-acl"),
        ("exit", "global"),
        ("interface Ethernet1", "interface"),
        ("mac access-group LAB-ACCESS in", "interface"),
    ]
    assert campaign.prompt_matches("ROSETTA", "ROSETTA(config-mac-acl-LAB-ACCESS)#", "mac-acl")
    assert not campaign.prompt_matches("ROSETTA", "ROSETTA(config)#", "mac-acl")


def test_access_cases_keep_port_security_and_authentication_on_distinct_veths():
    _, cases, _ = campaign.get_case_set("eos-access-v1")
    by_id = {case["id"]: case for case in cases}
    assert "interface Ethernet2" in by_id["port-security-ethernet2"]["expected"]
    assert (
        "   switchport port-security mac-address maximum 2"
        in by_id["port-security-ethernet2"]["expected"]
    )
    authenticator = by_id["dot1x-authenticator-ethernet3"]
    assert "interface Ethernet3" in authenticator["expected"]
    assert "   dot1x pae authenticator" in authenticator["expected"]
    assert "   dot1x port-control auto" in authenticator["expected"]
    assert "dot1x system-auth-control" in authenticator["expected"]
    assert any(
        step["command"] == "dot1x system-auth-control" for step in by_id["dot1x-global"]["steps"]
    )


def test_mac_acl_readback_must_remain_under_acl_and_interface_contexts():
    _, cases, _ = campaign.get_case_set("eos-access-v1")
    expected = next(row for row in cases if row["id"] == "mac-acl-ethernet1")["expected"]
    correct = (
        "mac access-list LAB-ACCESS\n   10 permit any any\n"
        "interface Ethernet1\n   mac access-group LAB-ACCESS in\n"
    )
    assert campaign.filter_readback(correct, expected) == (expected, [])
    wrong = (
        "mac access-list LAB-ACCESS\n   10 permit any any\n"
        "interface Ethernet2\n   mac access-group LAB-ACCESS in\n"
    )
    actual, missing = campaign.filter_readback(wrong, expected)
    assert actual == expected[:2]
    assert missing == expected[2:]


def test_sflow_readback_mismatch_is_recorded_without_matching_extra_lines():
    _, cases, _ = campaign.get_case_set("eos-access-v1")
    plan = next(row for row in cases if row["id"] == "sflow-global")
    record = campaign.new_case_report(plan)
    for command in record["commands"]:
        command.update(status="accepted", attempts=1)
    record["commands"].append(
        {
            "index": len(plan["steps"]),
            "command": "end",
            "mode": "exec",
            "status": "accepted",
            "attempts": 1,
        }
    )
    record["cli_status"] = "accepted"
    record["status"] = "readback_mismatch"
    record["readback"] = plan["expected"][:-1]
    record["missing"] = [plan["expected"][-1]]
    missing, missing_commands = validate_report._check_case(record, plan)
    assert missing == ["sflow run"]
    assert missing_commands == []


def test_cli_rejection_report_requires_the_exact_failed_step_and_reason():
    _, cases, _ = campaign.get_case_set("eos-access-v1")
    plan = next(row for row in cases if row["id"] == "mac-acl-ethernet1")
    record = campaign.new_case_report(plan)
    record["commands"][0].update(status="accepted", attempts=1)
    record["commands"][1].update(status="cli_rejected", attempts=1, cli_reason="invalid_input")
    for command in record["commands"][2:]:
        command.update(status="not_run", attempts=0)
    record["commands"].append(
        {
            "index": len(plan["steps"]),
            "command": "end",
            "mode": "exec",
            "status": "accepted",
            "attempts": 1,
        }
    )
    record.update(
        {
            "cli_status": "cli_rejected",
            "status": "cli_rejected",
            "readback": [],
            "missing": plan["expected"],
            "failed_command_index": 1,
            "failed_command": "mac access-list LAB-ACCESS",
            "failure_category": "cli_rejected",
        }
    )
    missing, missing_commands = validate_report._check_case(record, plan)
    assert missing == plan["expected"]
    assert missing_commands == [step["command"] for step in plan["steps"][1:]]
    record["commands"][1]["command"] = "mac access-list OTHER"
    with pytest.raises(validate_report.InvalidReport):
        validate_report._check_case(record, plan)
