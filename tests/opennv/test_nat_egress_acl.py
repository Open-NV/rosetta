"""Keep a NAT selector and an output access list independent on each path."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, check_nat_flows, parse, translate
from opennv_rosetta.cli import main

BASE = Path(__file__).resolve().parents[2]
EXAMPLES = BASE / "examples"
LAB = BASE / "lab/c8000v"
SERVER = (EXAMPLES / "ios-nat-port-filter.cfg").read_text()
INBOUND = (EXAMPLES / "ios-nat-port-filter-flows.json").read_text()
WAN = (LAB / "vrf-filter.cfg").read_text()
OUTBOUND = (EXAMPLES / "iosxe-nat-vrf-filter-flows.json").read_text()


def single(config, case):
    return check_nat_flows("iosxe", config, json.dumps([case]))["results"][0]


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_filter_sees_private_destination_and_translated_port(platform):
    report = check_nat_flows(platform, SERVER, INBOUND)
    assert report["passed_known_checks"]
    assert [row["egress-acl"]["sequence"] for row in report["results"]] == [10, 20, 30, 30]
    rendered = translate(platform, parse(platform, SERVER))
    assert report == check_nat_flows(platform, rendered, INBOUND)
    inside, outside = rendered.split("interface GigabitEthernet0/1\n", 1)
    assert "no snmp trap link-status" in inside and "no logging event link-status" not in inside
    assert "no logging event link-status" in outside and "no snmp trap link-status" not in outside
    for bad in (
        SERVER.replace("eq 443", "eq 8443"),
        SERVER.replace("host 192.0.2.10", "host 198.51.100.1"),
    ):
        result = check_nat_flows(platform, bad, INBOUND)["results"][0]
        assert result["different"] == ["egress-acl.action", "egress-acl.sequence"]
        assert result["egress-acl"] == {"action": "deny", "sequence": 30, "implicit": False}


@pytest.mark.parametrize("replacement", ["", " ip access-group SERVER-OUT in"])
def test_missing_or_input_only_filter_never_satisfies_denial(replacement):
    case = json.loads(INBOUND)[2]
    changed = SERVER.replace(" ip access-group SERVER-OUT out", replacement)
    for config in (
        changed,
        changed.replace(" ip nat outside", " ip nat outside\n ip access-group SERVER-OUT out"),
    ):
        row = single(config, case)
        assert row["egress-acl"] == {"action": "unbound"}
        assert "egress-acl.name" in row["different"]


def test_filter_identity_and_first_matching_rule_are_independent():
    case = json.loads(INBOUND)[0]
    renamed = SERVER.replace("SERVER-OUT", "SERVER-OTHER")
    assert single(renamed, case)["different"] == ["egress-acl.name"]
    shadowed = SERVER.replace(" 10 permit", " 5 permit ip any any\n 10 permit")
    assert single(shadowed, case)["different"] == ["egress-acl.sequence"]
    del case["egress-acl"]["sequence"]
    assert single(shadowed, case)["matched"]


def test_implicit_deny_requires_a_defined_filter_with_rules():
    case = json.loads(INBOUND)[2]
    without_deny = SERVER.replace(" 30 deny ip any any\n", "")
    implicit = single(without_deny, case)
    assert implicit["egress-acl"] == {"action": "deny", "sequence": None, "implicit": True}
    assert implicit["different"] == ["egress-acl.sequence"]
    del case["egress-acl"]["sequence"]
    assert single(without_deny, case)["matched"]
    for header in ("", "ip access-list extended SERVER-OUT\n 10 remark policy pending\n"):
        raw = header + SERVER[SERVER.index("interface GigabitEthernet0/0") :]
        result = single(raw, case)
        assert result["egress-acl"] == {"action": "undefined"}
        assert result["different"] == ["egress-acl.action"]


@pytest.mark.parametrize(
    "invalid",
    [
        None,
        [],
        {},
        {"name": "WAN"},
        {"action": "permit"},
        {"name": "a b", "action": "deny"},
        {"name": "a", "action": "allow"},
        *({"name": "a", "action": "deny", "sequence": s} for s in (False, 0, "1", 2**32)),
        {"name": "a", "action": "permit", "log": True},
    ],
)
def test_malformed_expectations_fail_closed(invalid):
    case = json.loads(INBOUND)[0]
    case["egress-acl"] = invalid
    with pytest.raises(ConfigError):
        single(SERVER, case)


def test_inbound_without_mapping_has_no_known_post_translation_header():
    case = json.loads(INBOUND)[0]
    case["destination-port"] = 8444
    case["expected"] = {"kind": "no-match"}
    with pytest.raises(ConfigError):
        single(SERVER, case)


def test_wan_filter_checks_public_addresses_and_untranslated_boundary_hosts():
    report = check_nat_flows("iosxe", WAN, OUTBOUND)
    assert report["passed_known_checks"]
    assert report == check_nat_flows("iosxe", translate("iosxe", parse("iosxe", WAN)), OUTBOUND)
    filtered = [r for r in report["results"] if "egress-acl" in r]
    assert len(filtered) == 6
    assert [r["egress-acl"]["action"] for r in filtered].count("deny") == 2
    for row in filtered:
        if row["actual"] == "no-match":
            assert row["egress-acl"]["sequence"] == 10 and "denies" in row["review"]
        else:
            assert row["egress-acl"]["sequence"] == 20
    # An ACL that permits everything still selects the same NAT rules.
    changed = WAN.replace("10 deny", "10 permit")
    results = check_nat_flows("iosxe", changed, OUTBOUND)["results"]
    assert [r["different"] for r in results if not r["matched"]] == [["egress-acl.action"]] * 2


def test_cli_reports_filter_loss_without_names_or_addresses(monkeypatch, capsys):
    argv = [
        "rosetta",
        "check-nat",
        "iosxe",
        str(LAB / "vrf-mixed.cfg"),
        "--flows",
        str(EXAMPLES / "iosxe-nat-vrf-filter-flows.json"),
    ]
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 1
    output = capsys.readouterr().out
    assert all(
        word not in output
        for word in ("WAN-EGRESS", "BLUE", "192.0.2.", "198.51.100.", "GigabitEthernet")
    )
    rows = json.loads(output)["results"]
    assert sum(not r["matched"] for r in rows) == 6
    assert all(r["egress-acl"]["action"] == "unbound" for r in rows if not r["matched"])


@pytest.mark.parametrize(
    "platform, config, sample",
    [("ios", SERVER, INBOUND), ("iosxe", SERVER, INBOUND), ("iosxe", WAN, OUTBOUND)],
)
def test_nat_match_warns_when_a_bound_output_filter_was_left_unchecked(platform, config, sample):
    case = next(
        row for row in json.loads(sample) if row.get("egress-acl", {}).get("action") == "deny"
    )
    requirement = case.pop("egress-acl")
    report = check_nat_flows(platform, config, json.dumps([case]))
    assert report["passed_known_checks"]
    row = report["results"][0]
    assert "egress-acl" not in row and "bound but unchecked" in row["review"]
    assert requirement["name"] not in row["review"]
    assert case["source"] not in row["review"]
    if case["expected"]["kind"] == "no-match":
        assert "without translation" in row["review"]
    case["egress-acl"] = requirement
    verified = check_nat_flows(platform, config, json.dumps([case]))["results"][0]
    assert verified["egress-acl"]["action"] == "deny"
    assert "unchecked" not in verified.get("review", "")


def test_unbound_output_does_not_trigger_a_filter_warning():
    flow = json.loads(INBOUND)[0]
    del flow["egress-acl"]
    row = single(SERVER.replace(" ip access-group SERVER-OUT out", ""), flow)
    assert row["matched"] and "review" not in row
