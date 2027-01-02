"""Check ingress filtering before NAT translation and output filtering."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, check_nat_flows, parse, translate

BASE = Path(__file__).resolve().parents[2]
CONFIG = (BASE / "examples/ios-nat-dual-filter.cfg").read_text()
FLOWS = json.loads((BASE / "examples/ios-nat-dual-filter-flows.json").read_text())


def one(config, flow, platform="iosxe"):
    return check_nat_flows(platform, config, json.dumps([flow]))["results"][0]


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_dual_filter_example_round_trips_with_same_results(platform):
    report = check_nat_flows(platform, CONFIG, json.dumps(FLOWS))
    assert report["passed_known_checks"]
    assert report == check_nat_flows(
        platform, translate(platform, parse(platform, CONFIG)), json.dumps(FLOWS)
    )


def test_automatic_ingress_detection_reports_unexpected_deny_without_mapping():
    flow = {**FLOWS[2], "expected": FLOWS[0]["expected"]}
    flow.pop("ingress-acl")
    result = one(CONFIG, flow)
    assert result["actual"] == "blocked-at-ingress"
    assert result["mapping"] is None
    assert result["ingress-acl"] == {"action": "deny", "sequence": 30, "implicit": False}
    assert not result["matched"]
    assert "egress-acl" not in result


def test_permit_uses_original_public_address_and_port_then_checks_egress():
    flow = FLOWS[0]
    result = one(CONFIG, flow)
    assert result["actual"] == "static-port"
    assert result["ingress-acl"]["sequence"] == 10
    assert result["egress-acl"]["sequence"] == 10
    # A packet that only matches the translated destination and port is denied at ingress.
    changed = {**flow, "destination": "192.0.2.10", "destination-port": 443}
    assert one(CONFIG, changed)["actual"] == "blocked-at-ingress"


def test_explicit_and_implicit_ingress_denials_report_blocked_at_ingress():
    flow = FLOWS[2]
    result = one(CONFIG, flow)
    assert result["matched"] and result["mapping"] is None
    assert result["actual"] == "blocked-at-ingress"
    implicit_config = CONFIG.replace(" 30 deny ip any any\n", "")
    implicit = {**flow, "ingress-acl": {"name": "WAN-IN", "action": "deny"}}
    result = one(implicit_config, implicit)
    assert result["actual"] == "blocked-at-ingress"
    assert result["ingress-acl"] == {"action": "deny", "sequence": None, "implicit": True}


@pytest.mark.parametrize(
    "config",
    [
        CONFIG.replace(" ip access-group WAN-IN in\n", ""),
        CONFIG.replace(" ip access-group WAN-IN in\n", " ip access-group WAN-IN out\n"),
    ],
)
def test_expected_deny_does_not_pass_without_ingress_binding(config):
    result = one(config, FLOWS[2])
    assert result["actual"] != "blocked-at-ingress"
    assert not result["matched"]


def test_undefined_ingress_acl_does_not_satisfy_expected_denial():
    config = CONFIG.replace(
        " 10 permit tcp 198.51.100.0 0.0.0.255 host 198.51.100.1 eq 8443\n"
        " 20 permit udp 198.51.100.0 0.0.0.255 host 198.51.100.1 eq 8443\n"
        " 30 deny ip any any",
        " 10 remark waiting for ACL entries",
    )
    result = one(config, FLOWS[2])
    assert result["actual"] == "unverified-ingress"
    assert not result["matched"]
    assert result["ingress-acl"]["action"] == "undefined"


@pytest.mark.parametrize(
    "ingress",
    [
        None,
        {"action": "deny"},
        {"name": "WAN-IN", "action": "allow"},
        {"name": "WAN-IN", "action": "deny", "sequence": False},
        {"name": "WAN-IN", "action": "deny", "sequence": 0},
        {"name": "WAN-IN", "action": "deny", "extra": True},
    ],
)
def test_malformed_ingress_expectations_fail_closed(ingress):
    flow = {**FLOWS[2], "ingress-acl": ingress}
    with pytest.raises(ConfigError):
        one(CONFIG, flow)


def test_first_matching_ingress_permit_precedes_later_deny():
    config = CONFIG.replace(
        "ip access-list extended WAN-IN\n",
        "ip access-list extended WAN-IN\n 5 permit ip any any\n",
    )
    flow = FLOWS[2]
    result = one(config, flow)
    assert result["actual"] == "static-port"
    assert result["ingress-acl"]["action"] == "permit"
    assert not result["matched"]


def test_outbound_ingress_role_is_inside_before_overload():
    config = (BASE / "lab/c8000v/dual-wan.cfg").read_text()
    config = config.replace(
        "hostname ROSETTA-C8000V\n",
        "hostname ROSETTA-C8000V\n"
        "ip access-list extended LAN-IN\n"
        " 10 deny udp host 192.0.2.21 eq 45000 any\n"
        " 20 permit ip any any\n",
    ).replace(" ip nat inside\n", " ip nat inside\n ip access-group LAN-IN in\n", 1)
    flow = json.loads((BASE / "examples/iosxe-nat-dual-wan-flows.json").read_text())[0]
    flow.update(
        expected={"kind": "blocked-at-ingress"},
        **{"ingress-acl": {"name": "LAN-IN", "action": "deny", "sequence": 10}},
    )
    result = one(config, flow)
    assert result["actual"] == "blocked-at-ingress"
    assert result["mapping"] is None
    assert "egress-acl" not in result


@pytest.mark.parametrize(
    "flow",
    [
        {**FLOWS[2], "egress-acl": FLOWS[0]["egress-acl"]},
        {**FLOWS[2], "ingress-acl": FLOWS[0]["ingress-acl"]},
        {**FLOWS[0], "ingress-acl": FLOWS[2]["ingress-acl"]},
        {k: v for k, v in FLOWS[2].items() if k != "ingress-acl"},
    ],
)
def test_expected_denial_requires_an_input_rule_and_no_later_decisions(flow):
    with pytest.raises(ConfigError):
        one(CONFIG, flow)


def test_overlapping_inside_sources_follow_their_own_subinterface_filter():
    # Only the baseline came from a router. This is an offline change to VLAN 10.
    folder = BASE / "fixtures/captures/iosxe/c8000v-vrf-filter/trial-1"
    saved = (folder / "running-readback.cfg").read_text()
    flows = json.loads((BASE / "examples/iosxe-nat-vrf-filter-flows.json").read_text())
    blue, green = flows[2], flows[6]
    assert blue["source"] == green["source"] == "192.0.2.128"
    acl = "ip access-list standard CLIENTS\n 10 deny host 192.0.2.128\n 20 permit any\n"
    candidate = saved.replace(
        " ip nat inside\n", " ip nat inside\n ip access-group CLIENTS in\n", 1
    )
    candidate += "\n" + acl
    assert one(candidate, green) == one(saved, green)
    assert one(candidate, green)["matched"]
    assert not one(candidate, blue)["matched"]
    blue["expected"] = {"kind": "blocked-at-ingress", "vrf": "BLUE"}
    blue["ingress-acl"] = {"name": "CLIENTS", "action": "deny", "sequence": 10}
    del blue["egress-acl"]
    assert one(candidate, blue)["matched"]
    blue["expected"]["vrf"] = "GREEN"
    assert one(candidate, blue)["different"] == ["vrf"]


def test_rename_and_resequence_do_not_silently_pass_an_expected_block():
    renamed = CONFIG.replace("WAN-IN", "WAN-NEW")
    assert one(renamed, FLOWS[2])["different"] == ["ingress-acl.name"]
    moved = CONFIG.replace(" 30 deny ip any any", " 40 deny ip any any", 1)
    assert one(moved, FLOWS[2])["different"] == ["ingress-acl.sequence"]
