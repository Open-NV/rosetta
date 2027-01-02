"""Tie NAT rule checks to the examples used by the live IOS XE experiments."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, check_nat_flows, parse, translate
from opennv_rosetta.cli import main

BASE = Path(__file__).resolve().parents[2]
LAB = BASE / "lab/c8000v"
EXAMPLES = BASE / "examples"
MIXED = (LAB / "vrf-mixed.cfg").read_text()
CASES = (EXAMPLES / "iosxe-nat-vrf-mixed-flows.json").read_text()
EDGE = (LAB / "edge.cfg").read_text()
EDGE_CASES = (EXAMPLES / "iosxe-nat-edge-flows.json").read_text()


def one(raw, case):
    return check_nat_flows("iosxe", raw, json.dumps([case]))["results"][0]


@pytest.mark.parametrize("name", ["edge", "dual-wan", "vrf-mixed"])
def test_examples_survive_native_round_trip(name):
    raw = (LAB / (name + ".cfg")).read_text()
    flows = (EXAMPLES / f"iosxe-nat-{name}-flows.json").read_text()
    rendered = translate("iosxe", parse("iosxe", raw))
    direct = check_nat_flows("iosxe", raw, flows)
    assert direct["passed_known_checks"]
    assert direct == check_nat_flows("iosxe", rendered, flows)
    assert len(direct["results"]) == len(json.loads(flows))


def test_tenant_swaps_and_inbound_public_address_ownership_are_visible():
    swapped = (
        MIXED.replace("forwarding BLUE", "forwarding TEMP")
        .replace("forwarding GREEN", "forwarding BLUE")
        .replace("forwarding TEMP", "forwarding GREEN")
    )
    report = check_nat_flows("iosxe", swapped, CASES)
    assert not report["passed_known_checks"]
    assert all("vrf" in r["different"] for r in report["results"])
    case = json.loads(CASES)[0]
    case["destination"] = "198.51.100.22"
    assert one(MIXED, case)["different"] == ["vrf"]


def test_dual_protocol_port_translation_and_unpublished_port():
    tcp, udp, other = json.loads(EDGE_CASES)
    assert one(EDGE, tcp)["actual"] == "static-port"
    assert one(EDGE, udp)["actual"] == "static-port"
    tcp["protocol"] = "udp"
    assert one(EDGE, tcp)["different"] == ["address"]
    udp["expected"]["port"] = 8443
    assert one(EDGE, udp)["different"] == ["port"]
    assert one(EDGE, other)["actual"] == "no-match"
    assert "active sessions" in one(EDGE, other)["review"]


def test_outbound_specific_port_without_an_overlapping_dynamic_match():
    raw = EDGE.replace("permit 192.0.2.0 0.0.0.255", "permit 192.0.2.128 0.0.0.127")
    case = json.loads(EDGE_CASES)[0]
    case.update(direction="outbound", source="192.0.2.10", destination="198.51.100.10")
    case["source-port"] = 443
    case["expected"] = {"kind": "static-port", "address": "198.51.100.1", "port": 8443}
    assert one(raw, case)["matched"]
    with pytest.raises(ConfigError):
        one(EDGE, case)


@pytest.mark.parametrize("before", [True, False])
def test_primary_ipv4_is_selected_regardless_of_secondary_line_position(before):
    primary = " ip address 198.51.100.1 255.255.255.0"
    secondary = " ip address 203.0.113.7 255.255.255.0 secondary"
    order = [secondary, primary] if before else [primary, secondary]
    raw = MIXED.replace(primary, "\n".join(order))
    assert one(raw, json.loads(CASES)[2])["matched"]


@pytest.mark.parametrize(
    "original,replacement",
    [
        ("ip nat outside", "ip nat inside"),
        ("ip nat inside\n", "ip nat outside\n"),
        ("ip nat outside\n no shutdown", "ip nat outside\n shutdown"),
        ("ip address 198.51.100.1 255.255.255.0", "ip address dhcp"),
        ("ip access-list standard OUTBOUND", "ip access-list standard WRONG"),
        ("vrf definition BLUE", "vrf definition UNKNOWN"),
    ],
)
def test_refuse_missing_bindings_or_runtime_addresses(original, replacement):
    assert original in MIXED
    with pytest.raises(ConfigError):
        one(MIXED.replace(original, replacement), json.loads(CASES)[2])


def test_permit_deny_and_implicit_deny_at_the_acl_boundary():
    client, excluded = json.loads(CASES)[2:4]
    original = " 10 permit 192.0.2.128 0.0.0.127"
    raw = MIXED.replace(original, " 5 remark exception\n 10 deny host 192.0.2.128\n 20 permit any")
    assert one(raw, client)["actual"] == "no-match"
    assert one(raw, excluded)["actual"] == "interface-overload"
    # A noncontiguous wildcard selects even addresses only.
    raw = MIXED.replace(original, " 10 permit 192.0.2.0 0.0.0.254")
    assert one(raw, client)["matched"] and one(raw, excluded)["matched"]


@pytest.mark.parametrize(
    "ports,selected",
    [
        ("eq 9500", True),
        ("neq 9500", False),
        ("gt 9500", False),
        ("lt 9501", True),
        ("range 9000 9500", True),
        ("range 9501 9600", False),
    ],
)
def test_extended_acl_checks_both_ports_and_protocol(ports, selected):
    client = json.loads(CASES)[2]
    raw = MIXED.replace("standard OUTBOUND", "extended OUTBOUND").replace(
        "permit 192.0.2.128 0.0.0.127", "permit udp any eq 45000 host 198.51.100.10 " + ports
    )
    assert one(raw, client)["matched"] is selected
    client["source-port"] += 1
    assert one(raw, client)["actual"] == "no-match"
    client.update(protocol="tcp")
    client["source-port"] -= 1
    assert one(raw, client)["actual"] == "no-match"


@pytest.mark.parametrize(
    "edit",
    [
        {"direction": "either"},
        {"source": 1},
        {"destination": "2001:db8::1"},
        {"protocol": "icmp"},
        {"source-port": True},
        {"destination-port": 65536},
        {"expected": {"kind": "interface-overload"}},
        {"expected": {"kind": "unknown"}},
        {"expected": {"kind": "static-port", "port": False, "address": "192.0.2.1"}},
        {"expected": {"kind": "static", "address": "192.0.2.1", "wrong": 2}},
        {"expected": {"kind": "pool", "first": "192.0.2.2", "last": "192.0.2.1", "pool": "X"}},
        {"unexpected": "field"},
    ],
)
def test_malformed_cases_fail_closed(edit):
    with pytest.raises(ConfigError):
        one(MIXED, {**json.loads(CASES)[2], **edit})


@pytest.mark.parametrize(
    "invalid",
    [
        "[]",
        "{}",
        "[null]",
        "[NaN]",
        CASES.replace('"vrf": "BLUE"', '"vrf": "BLUE", "vrf": "OTHER"', 1),
    ],
)
def test_invalid_documents(invalid):
    with pytest.raises(ConfigError):
        check_nat_flows("iosxe", MIXED, invalid)


def test_cli_exit_status_and_address_redaction(monkeypatch, tmp_path, capsys):
    source = tmp_path / "candidate.cfg"
    source.write_text(MIXED)
    flows = tmp_path / "flows.json"
    monkeypatch.setattr(
        sys, "argv", ["rosetta", "check-nat", "iosxe", str(source), "--flows", str(flows)]
    )
    flows.write_text(CASES)
    main()
    assert json.loads(capsys.readouterr().out)["passed_known_checks"]
    flows.write_text(CASES.replace("198.51.100.1", "203.0.113.1"))
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 1
    report = capsys.readouterr().out
    assert not json.loads(report)["passed_known_checks"]
    assert all(
        value not in report for value in ("203.0.113.", "192.0.2.", "BLUE", "GigabitEthernet")
    )
    flows.write_text("bad-input-should-not-leak")
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2
    assert "bad-input-should-not-leak" not in capsys.readouterr().err


def test_vlan_assignment_checked_independently_of_the_unit_name_and_vrf():
    swapped = MIXED.replace("dot1Q 10", "dot1Q 99").replace("dot1Q 20", "dot1Q 10")
    swapped = swapped.replace("dot1Q 99", "dot1Q 20")
    report = check_nat_flows("iosxe", swapped, CASES)
    assert not report["passed_known_checks"]
    assert all(r["different"] == ["inside-vlan"] for r in report["results"])


def test_tagged_wan_uses_its_configured_vlan_and_requires_an_enabled_parent():
    raw = MIXED.replace(
        "interface GigabitEthernet2\n",
        "interface GigabitEthernet2\n no shutdown\n!\ninterface GigabitEthernet2.99\n encapsulation dot1Q 77\n",
    ).replace("GigabitEthernet2 vrf", "GigabitEthernet2.99 vrf")
    case = json.loads(CASES)[2]
    case["outside"] = case["expected"]["interface"] = "GigabitEthernet2.99"
    case["outside-vlan"] = 77
    assert one(raw, case)["matched"]
    case["outside-vlan"] = 99
    assert one(raw, case)["different"] == ["outside-vlan"]
    with pytest.raises(ConfigError):
        one(raw.replace(" no shutdown", " shutdown"), case)


@pytest.mark.parametrize("tag", [True, None, "10", 0, 4095])
def test_vlan_is_a_valid_integer(tag):
    with pytest.raises(ConfigError):
        one(MIXED, {**json.loads(CASES)[0], "inside-vlan": tag})


def test_documented_client_case_matches_the_saved_example():
    doc = (BASE / "docs/nat44.md").read_text()
    section = doc.split("## Test which address a new connection would use\n", 1)[1]
    example = section.split("```json\n", 1)[1].split("\n```", 1)[0]
    assert json.loads(example) == [json.loads(CASES)[2]]
    assert check_nat_flows("iosxe", MIXED, example)["passed_known_checks"]
