"""Protect the partner BGP session, both VLANs, port alerts and NAT on one edge."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import check_nat_flows, parse, translate
from opennv_rosetta.bgp_filter_check import check_filters
from opennv_rosetta.references import check_references

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
CONFIG = (EXAMPLES / "ios-partner-wan.cfg").read_text()
FLOWS = (EXAMPLES / "ios-partner-wan-flows.json").read_text()
ROUTES = json.loads((EXAMPLES / "ios-partner-wan-routes.json").read_text())


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_partner_route_filters_and_nat_survive_a_tagged_handoff(platform):
    model = parse(platform, CONFIG)
    assert not check_references(model)
    rendered = translate(platform, model)
    assert parse(platform, rendered) == model
    blocks = {
        b.splitlines()[0]: b
        for b in rendered.split("interface ")[1:]
        if b.startswith("GigabitEthernet") and "\n" in b
    }
    lan = blocks["GigabitEthernet0/0"]
    wan = blocks["GigabitEthernet0/1"]
    assert "no snmp trap link-status" in lan and "logging event" not in lan
    assert "no logging event link-status" in wan and "snmp trap" not in wan
    assert rendered.count("link-status") == 2
    assert check_filters(platform, model, ROUTES)["passed"]
    report = check_nat_flows(platform, rendered, FLOWS)
    assert report == check_nat_flows(platform, CONFIG, FLOWS)
    assert report["passed_known_checks"]
    permitted, denied, _, blocked, unselected, overload = report["results"]
    assert permitted["egress-acl"]["action"] == "permit"
    assert denied["actual"] == "static-port" and denied["egress-acl"]["action"] == "deny"
    assert blocked["mapping"] is None and "egress-acl" not in blocked
    assert unselected["actual"] == "no-match" and unselected["egress-acl"]["action"] == "deny"
    assert (
        overload["actual"] == "interface-overload" and overload["egress-acl"]["action"] == "permit"
    )


@pytest.mark.parametrize(
    "before,after,failures",
    [
        ("dot1Q 110", "dot1Q 10", [1, 2, 3, 4, 5, 6]),
        ("dot1Q 210", "dot1Q 20", [1, 2, 3, 4, 5, 6]),
        ("192.0.2.10 443 interface", "192.0.2.10 444 interface", [1, 2, 3]),
        ("0.0.0.63 host", "0.0.0.127 host", [2, 3]),
        ("0.0.0.127 host", "0.0.0.255 host", [4]),
        ("permit 192.0.2.128 0.0.0.127", "permit 192.0.2.0 0.0.0.255", [5]),
        ("deny 192.0.2.0", "permit 192.0.2.0", [5]),
    ],
)
def test_nat_drift_does_not_hide_behind_working_route_filters(before, after, failures):
    broken = CONFIG.replace(before, after)
    assert check_filters("iosxe", parse("iosxe", broken), ROUTES)["passed"]
    report = check_nat_flows("iosxe", broken, FLOWS)
    assert [item["row"] for item in report["results"] if not item["matched"]] == failures


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_wrong_outbound_advertisement_does_not_hide_behind_working_nat(platform):
    broken = CONFIG.replace("permit 198.51.100.0/30", "permit 192.0.2.0/24")
    assert check_nat_flows(platform, broken, FLOWS)["passed_known_checks"]
    result = check_filters(platform, parse(platform, broken), ROUTES)
    assert not result["passed"]
    assert [r["case"] for r in result["routes"] if r["expected"] != r["actual"]] == [5, 6]
