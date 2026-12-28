"""Validate the isolated EOS Ethernet WAN campaign capture."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lab.eos.campaign.run import filter_readback, get_case_set, initial_config_conflict
from lab.eos.campaign.validate_report import InvalidReport, validate_report
from opennv_rosetta import ROOT, parse, translate

BASE = Path(__file__).parents[2]
TRIAL = BASE / "fixtures/captures/eos/wan/trial-1.json"
CASE_SET_ID = "eos-wan-v1"


def _native(expected: list[str]) -> str:
    return "\n".join(expected) + "\n"


def test_wan_report_passes_fixed_allowlist_and_typed_roundtrip():
    _, plans, markers = get_case_set(CASE_SET_ID)
    summary = validate_report(TRIAL)
    assert [row[0] for row in summary] == [
        "wan-routed",
        "wan-partner-vrf",
        "wan-tagged",
        "wan-rip",
    ]
    assert summary == [(plan["id"], "passed", [], [], "roundtrip") for plan in plans]
    report = json.loads(TRIAL.read_text(encoding="utf-8"))
    assert report["case_set_id"] == CASE_SET_ID
    assert report["network_mode"] == "none"
    assert report["raw_cli_output_retained"] is False
    assert report["overall_status"] == "passed"
    assert not initial_config_conflict("hostname cEOS\n", markers)

    for plan, record in zip(plans, report["cases"], strict=True):
        candidate = parse("eos", _native(plan["expected"]))
        readback = parse("eos", "\n".join(record["readback"]) + "\n")
        assert readback == candidate == parse("eos", translate("eos", candidate))


def test_routed_vlan_and_rip_are_joined_in_partner_vrf():
    _, plans, _ = get_case_set(CASE_SET_ID)
    expected = "\n!\n".join(_native(plan["expected"]) for plan in plans)
    report = json.loads(TRIAL.read_text(encoding="utf-8"))
    observed = "\n!\n".join("\n".join(case["readback"]) for case in report["cases"]) + "\n"
    model = parse("eos", observed)
    assert model == parse("eos", expected)
    assert model == parse("eos", translate("eos", model))

    device = model[ROOT]
    instance = device["network-instances"]["network-instance"]
    assert instance == [{"name": "PARTNER", "config": {"name": "PARTNER", "ipv4-routing": True}}]
    subinterface = next(
        entry for entry in device["interfaces"]["interface"] if entry["name"] == "Ethernet1.410"
    )
    assert subinterface["config"]["vrf"] == "PARTNER"
    assert subinterface["config"]["dot1q"] == {"outer-id": 410}
    assert subinterface["config"]["address"] == ["198.51.100.0/31", "2001:db8:410::1/127"]
    process = device["rip"]["rip-process"][0]
    assert process["vrf"] == subinterface["config"]["vrf"]
    assert process["rip-network"] == [{"address": "198.51.100.0/31"}]


def test_wan_scoped_readbacks_do_not_borrow_children_from_other_interfaces():
    _, plans, _ = get_case_set(CASE_SET_ID)
    plan = next(row for row in plans if row["id"] == "wan-tagged")
    wrong_parent = """interface Ethernet1.411
   encapsulation dot1q vlan 410
   vrf PARTNER
   ip address 198.51.100.0/31
   ipv6 address 2001:db8:410::1/127
"""
    actual, missing = filter_readback(wrong_parent, plan["expected"])
    assert actual == []
    assert missing == plan["expected"]

    wrong_rip_vrf = """router rip vrf OTHER
   no shutdown
   network 198.51.100.0/31
"""
    rip = next(row for row in plans if row["id"] == "wan-rip")
    actual, missing = filter_readback(wrong_rip_vrf, rip["expected"])
    assert "router rip vrf PARTNER" not in actual
    assert "network 198.51.100.0/31" not in actual
    assert missing


@pytest.mark.parametrize(
    "collision",
    [
        "interface Ethernet1.410\n",
        "vrf instance PARTNER\n",
        "ip address 198.51.100.0/31\n",
        "router rip vrf PARTNER\n",
    ],
)
def test_wan_preflight_rejects_preexisting_campaign_collisions(collision: str):
    _, _, markers = get_case_set(CASE_SET_ID)
    assert initial_config_conflict(collision, markers) == "pre-existing routing campaign object"


def test_changed_address_or_vrf_in_capture_is_rejected(tmp_path):
    report = json.loads(TRIAL.read_text(encoding="utf-8"))
    tagged = next(case for case in report["cases"] if case["id"] == "wan-tagged")
    tagged["readback"] = [
        line.replace("198.51.100.0/31", "198.51.100.2/31") for line in tagged["readback"]
    ]
    bad_address = tmp_path / "changed-address.json"
    bad_address.write_text(json.dumps(report), encoding="utf-8")
    with pytest.raises(InvalidReport):
        validate_report(bad_address)

    report = json.loads(TRIAL.read_text(encoding="utf-8"))
    tagged = next(case for case in report["cases"] if case["id"] == "wan-tagged")
    tagged["readback"] = [line.replace("vrf PARTNER", "vrf OTHER") for line in tagged["readback"]]
    bad_vrf = tmp_path / "changed-vrf.json"
    bad_vrf.write_text(json.dumps(report), encoding="utf-8")
    with pytest.raises(InvalidReport):
        validate_report(bad_vrf)
