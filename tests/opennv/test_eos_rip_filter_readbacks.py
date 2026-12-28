"""Recheck cEOS RIP policy attempts, including the rejected keyword form."""

import json
from pathlib import Path

import pytest

from lab.eos.campaign.run import filter_readback, get_case_set
from lab.eos.campaign.validate_report import validate_report
from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.references import check_references

REPO = Path(__file__).parents[2]
CAPTURES = REPO / "fixtures/captures/eos/rip-filters"


def test_literal_interface_keyword_rejection_is_retained():
    path = CAPTURES / "trial-1.json"
    rows = validate_report(path)
    assert len(rows) == 9
    assert all(row[1] == "passed" for row in rows[:-1])
    assert rows[-1][0:2] == ("ethernet-out-literal", "cli_rejected")
    report = json.loads(path.read_text())
    assert report["overall_status"] == "mismatches"
    assert report["case_set_id"] == "eos-rip-filters-v1"
    last = report["cases"][-1]
    assert last["readback"] == ["router rip"]
    assert last["failed_command"] == "distribute-list out route-map EOS-RIP-I-OUT intf ethernet 1"
    assert last["commands"][-2]["cli_reason"] == "invalid_input"
    with pytest.raises(ConfigError):
        parse("eos", "router rip\n   " + last["failed_command"] + "\n")


def test_scoped_policy_commands_have_no_cross_process_matches():
    _, cases, _ = get_case_set("eos-rip-filters-v2")
    for row in cases[-4:]:
        scope, line = row["expected"]
        assert scope == "router rip"
        for other in ("router rip vrf GUEST", "router bgp 65001", "interface Ethernet1"):
            readback = f"{scope}\n!\n{other}\n{line}\n"
            assert filter_readback(readback, [scope, line]) == ([scope], [line])
    body = "\n!\n".join("\n".join(case["expected"]) for case in cases)
    model = parse("eos", body)
    assert not check_references(model)
    assert parse("eos", translate("eos", model)) == model
    process = model[ROOT]["rip"]["rip-process"][0]
    assert process["distribute-route-map-in"] == "EOS-RIP-G-IN"
    assert process["distribute-route-map-out"] == "EOS-RIP-G-OUT"
    assert process["rip-interface"] == [
        {
            "name": "Ethernet1",
            "distribute-route-map-in": "EOS-RIP-I-IN",
            "distribute-route-map-out": "EOS-RIP-I-OUT",
        }
    ]


def test_second_trial_has_both_scoped_bindings():
    path = CAPTURES / "trial-2.json"
    report = json.loads(path.read_text())
    assert report["overall_status"] == "passed"
    assert report["case_set_id"] == "eos-rip-filters-v2"
    _, cases, _ = get_case_set(report["case_set_id"])
    assert validate_report(path) == [(case["id"], "passed", [], [], "roundtrip") for case in cases]
    for row, plan in zip(report["cases"], cases, strict=True):
        if plan["id"] == "isolated-ethernet1":
            assert row["readback"] == [
                "interface Ethernet1",
                "   description EOS-RIP-FILTER-LAB",
                "   shutdown",
                "   no switchport",
                "   ip address 192.0.2.1/30",
            ]
        else:
            assert row["readback"] == plan["expected"]
    # Individual projections have different observation times.
    for row in report["cases"]:
        model = parse("eos", "\n".join(row["readback"]) + "\n")
        assert parse("eos", translate("eos", model)) == model
