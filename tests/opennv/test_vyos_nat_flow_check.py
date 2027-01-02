"""Offline flow checks for the captured VyOS NAT44 rules."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, check_nat_flows

ROOT = Path(__file__).resolve().parents[2]
CAPTURE = ROOT / "fixtures/captures/vyos/nat44"
NATIVE = (CAPTURE / "running-readback.set").read_text()
TRIAL = json.loads((CAPTURE / "trial-1.json").read_text())


def flow(kind, source, destination, dport, expected, **changes):
    row = {
        "direction": "inbound" if kind == "dnat" else "outbound",
        "inside": "eth0",
        "outside": "eth1",
        "source": source,
        "destination": destination,
        "protocol": "tcp",
        "source-port": 41000,
        "destination-port": dport,
        "expected": expected,
    }
    row.update(changes)
    return row


FLOWS = [
    flow(
        "snat",
        "192.0.2.2",
        "198.51.100.2",
        33001,
        {"kind": "interface-overload", "interface": "eth1", "address": "198.51.100.1"},
    ),
    flow("control", "192.0.2.3", "198.51.100.2", 33002, {"kind": "no-match"}),
    flow(
        "dnat",
        "198.51.100.2",
        "198.51.100.1",
        8443,
        {"kind": "static-port", "address": "192.0.2.2", "port": 2443},
    ),
]


def test_capture_evidence_selects_only_the_two_matching_rules():
    assert all(row["tcp_reply_verified"] for row in TRIAL["flows"])
    report = check_nat_flows("vyos", NATIVE, json.dumps(FLOWS))
    assert report["passed_known_checks"]
    assert [row.get("rule") for row in report["results"]] == [110, None, 210]


def test_wrong_interface_and_changed_translation_are_falsifiable():
    wrong = dict(FLOWS[0], outside="eth0")
    changed = dict(
        FLOWS[0],
        expected={"kind": "interface-overload", "interface": "eth1", "address": "198.51.100.9"},
    )
    with pytest.raises(ConfigError):
        check_nat_flows("vyos", NATIVE, json.dumps([wrong]))
    assert not check_nat_flows("vyos", NATIVE, json.dumps([changed]))["passed_known_checks"]


def test_specific_exclude_precedes_less_specific_source_rule():
    raw = (
        NATIVE
        + "\n"
        + "\n".join(
            (
                "set nat source rule 10 outbound-interface name 'eth1'",
                "set nat source rule 10 source address '192.0.2.3'",
                "set nat source rule 10 exclude",
                "set nat source rule 120 outbound-interface name 'eth1'",
                "set nat source rule 120 source address '192.0.2.0/24'",
                "set nat source rule 120 translation address 'masquerade'",
            )
        )
    )
    case = dict(FLOWS[1], expected={"kind": "excluded"})
    result = check_nat_flows("vyos", raw, json.dumps([case]))["results"][0]
    assert result["matched"] and result["actual"] == "excluded" and result.get("rule") == 10


@pytest.mark.parametrize(
    "replacement",
    [
        (
            "set nat source rule 110 outbound-interface name 'eth1'",
            "set nat source rule 110 outbound-interface name 'eth9'",
        ),
        (
            "set interfaces ethernet eth1 address '198.51.100.1/24'",
            "set interfaces ethernet eth1 address '198.51.100.9/24'\nset interfaces ethernet eth1 address '198.51.100.1/24'",
        ),
    ],
)
def test_masquerade_requires_known_unambiguous_egress_address(replacement):
    old, new = replacement
    raw = NATIVE.replace(old, new)
    assert raw != NATIVE
    with pytest.raises(ConfigError):
        check_nat_flows("vyos", raw, json.dumps([FLOWS[0]]))


@pytest.mark.parametrize("port,matched", [(8443, True), (8444, False)])
def test_dnat_destination_port_boundary(port, matched):
    case = dict(FLOWS[2], **{"destination-port": port})
    assert check_nat_flows("vyos", NATIVE, json.dumps([case]))["results"][0]["matched"] is matched


MULTI = (ROOT / "examples/vyos-partner-nat.set").read_text()
PARTNER_CASES = (ROOT / "examples/vyos-partner-nat-flows.json").read_text()
EXEMPT = (ROOT / "lab/vyos/nat44_exempt/candidate.set").read_text()
EXEMPT_FLOWS = (ROOT / "examples/vyos-nat-exempt-flows.json").read_text()


@pytest.mark.parametrize(("config", "flows"), [(MULTI, PARTNER_CASES), (EXEMPT, EXEMPT_FLOWS)])
def test_saved_nat_checks_follow_numeric_order_and_survive_regeneration(config, flows):
    from opennv_rosetta import parse, translate
    from opennv_rosetta.references import require_resolved
    from opennv_rosetta.vyos_paths import require_valid

    require_valid(config)
    model = require_resolved(parse("vyos", config))
    regenerated = translate("vyos", model)
    require_valid(regenerated)
    assert parse("vyos", regenerated) == model
    checked = check_nat_flows("vyos", config, flows)
    assert checked["passed_known_checks"]
    assert checked == check_nat_flows("vyos", regenerated, flows)
    assert [row["rule"] for row in checked["results"]] == [
        flow["expected"].get("rule") for flow in json.loads(flows)
    ]
    assert "192.0.2." not in json.dumps(checked)


@pytest.mark.parametrize(
    ("before", "after", "changed"),
    [
        ("rule 10 ", "rule 120 ", [2, 3, 4, 6]),
        ("rule 10 exclude", "rule 10 exclude\nset nat source rule 10 disable", [2, 3, 4, 6]),
        ("protocol tcp_udp", "protocol tcp", [3, 4]),
        ("40000-40002,40500", "40000-40001,40500", [4]),
        ("443,8443", "443,8444", [3, 6, 7]),
        ("set nat destination rule 90 disable\n", "", [10]),
        ("rule 210 ", "rule 211 ", [10]),
    ],
)
def test_drift_changes_only_the_selected_packets(before, after, changed):
    result = check_nat_flows("vyos", MULTI.replace(before, after), PARTNER_CASES)
    assert not result["passed_known_checks"]
    assert [r["row"] for r in result["results"] if not r["matched"]] == changed


@pytest.mark.parametrize(
    "ports",
    [
        "80-79",
        "0,80",
        "443-443",
        "443,443",
        "80-100,95",
        "80,,443",
        "-443",
        "0-65535",
        "65536",
        "80,080",
        "80-90-100",
        "443,any",
    ],
)
def test_invalid_port_set_is_never_silently_narrowed(ports):
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        parse("vyos", MULTI.replace("443,8443", ports))


@pytest.mark.parametrize(
    "extra",
    [
        "set nat source rule 10 translation address masquerade",
        "set nat source rule 10 translation port 443",
        "set nat source rule 10 exclude",
        "set nat source rule 10 exclude false",
        "set nat source rule 10 disable yes",
        "set nat source rule 10 source port 80",
        "set nat destination rule 210 exclude",
    ],
)
def test_contradictory_actions_and_repeated_matches_fail(extra):
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        parse("vyos", MULTI + extra + "\n")


@pytest.mark.parametrize(
    "key,value",
    [
        ("ingress-acl", {"name": "WAN", "action": "permit"}),
        ("egress-acl", {"name": "WAN", "action": "deny"}),
        ("expected", {"kind": "excluded", "rule": True}),
        ("expected", {"kind": "no-match", "rule": 10}),
        ("expected", {"kind": "excluded", "vrf": "BLUE"}),
    ],
)
def test_unsupported_flow_assertions_are_rejected(key, value):
    with pytest.raises(ConfigError):
        check_nat_flows("vyos", EXEMPT, json.dumps([{**FLOWS[1], key: value}]))


def test_shared_cli_never_treats_an_exclusion_as_a_firewall_denial():
    case = dict(FLOWS[1], expected={"kind": "no-match"})
    row = check_nat_flows("vyos", EXEMPT, json.dumps([case]))["results"][0]
    assert row["actual"] == "excluded" and row["different"] == ["kind"]
    assert "firewall" in row["review"]


def test_second_rewrite_is_not_reported_as_a_single_translation():
    more = (
        NATIVE
        + "\nset nat source rule 10 outbound-interface name eth0\nset nat source rule 10 destination address 192.0.2.2\nset nat source rule 10 translation address masquerade\n"
    )
    with pytest.raises(ConfigError):
        check_nat_flows("vyos", more, json.dumps([FLOWS[2]]))


def test_cli_nonzero_on_rule_change_and_malformed_flows(monkeypatch, capsys, tmp_path):
    import sys

    from opennv_rosetta.cli import main

    cfg = tmp_path / "config.set"
    flows = tmp_path / "flows.json"
    flows.write_text(EXEMPT_FLOWS)
    monkeypatch.setattr(
        sys, "argv", ["rosetta", "check-nat", "vyos", str(cfg), "--flows", str(flows)]
    )
    cfg.write_text(EXEMPT)
    main()
    assert json.loads(capsys.readouterr().out)["passed_known_checks"]
    cfg.write_text(EXEMPT.replace("rule 10 ", "rule 210 "))
    with pytest.raises(SystemExit) as err:
        main()
    assert err.value.code == 1
    assert json.loads(capsys.readouterr().out)["results"][1]["actual"] == "interface-overload"
    flows.write_text('[{"bad":"192.0.2.9"}]')
    with pytest.raises(SystemExit) as err:
        main()
    assert err.value.code == 2
    assert "192.0.2.9" not in capsys.readouterr().err


@pytest.mark.parametrize(
    ("replacement", "expected"),
    [
        ("198.51.100.7", {"kind": "static", "address": "198.51.100.7"}),
        (
            "198.51.100.7-198.51.100.12",
            {"kind": "address-range", "first": "198.51.100.7", "last": "198.51.100.12"},
        ),
    ],
)
def test_check_fixed_source_and_pool_boundaries(replacement, expected):
    raw = NATIVE.replace("masquerade", replacement)
    case = dict(FLOWS[0], expected=expected)
    assert check_nat_flows("vyos", raw, json.dumps([case]))["passed_known_checks"]
    key = "last" if "last" in expected else "address"
    changed = dict(case, expected={**expected, key: "198.51.100.13"})
    assert check_nat_flows("vyos", raw, json.dumps([changed]))["results"][0]["different"] == [key]


@pytest.mark.parametrize(
    "statement",
    [
        "set interfaces ethernet eth1 disable",
        "set interfaces ethernet eth0 disable",
        "set interfaces ethernet eth1 vrf BLUE",
    ],
)
def test_refuse_inactive_or_non_default_vrf_path(statement):
    with pytest.raises(ConfigError):
        check_nat_flows("vyos", EXEMPT + statement + "\n", EXEMPT_FLOWS)


def test_interface_identity_and_vlan_on_two_ethernet_handoffs():
    tagged = (
        EXEMPT.replace("ethernet eth0 address", "ethernet eth0 vif 110 address")
        .replace("ethernet eth1 address", "ethernet eth1 vif 210 address")
        .replace("name eth1", "name eth1.210")
    )
    flows = [
        dict(f, inside="eth0.110", outside="eth1.210", **{"inside-vlan": 110, "outside-vlan": 210})
        for f in json.loads(EXEMPT_FLOWS)
    ]
    flows[0]["expected"]["interface"] = "eth1.210"
    assert check_nat_flows("vyos", tagged, json.dumps(flows))["passed_known_checks"]
    flows[1]["outside-vlan"] = 211
    result = check_nat_flows("vyos", tagged, json.dumps(flows))
    assert result["results"][1]["different"] == ["outside-vlan"]
    with pytest.raises(ConfigError):
        check_nat_flows(
            "vyos", tagged + "set interfaces ethernet eth1 disable\n", json.dumps(flows)
        )


def test_exclude_inbound_source_before_an_otherwise_matching_forward():
    raw = (
        EXEMPT
        + """set nat destination rule 15 inbound-interface name eth1
set nat destination rule 15 source address 198.51.100.2
set nat destination rule 15 exclude
"""
    )
    cases = [
        dict(FLOWS[2], expected={"kind": "excluded", "rule": 15}),
        dict(FLOWS[2], source="198.51.100.3"),
    ]
    assert check_nat_flows("vyos", raw, json.dumps(cases))["passed_known_checks"]


def test_ios_never_inherits_vyos_specific_case_fields():
    raw = (ROOT / "lab/c8000v/edge.cfg").read_text()
    outbound = json.loads((ROOT / "examples/iosxe-nat-edge-flows.json").read_text())[0]
    for expected in ({"kind": "excluded"}, {**outbound["expected"], "rule": 10}):
        with pytest.raises(ConfigError):
            check_nat_flows("iosxe", raw, json.dumps([dict(outbound, expected=expected)]))


@pytest.mark.parametrize(
    "edit",
    [
        {"source-port-range": [{"first": 5, "last": 4}]},
        {"source-port-range": [{"first": 5}]},
        {"source-port-range": [{"first": 5, "last": 7}, {"first": 7}]},
        {"source-port": 80},
        {"disable": False},
        {"exclude": False},
        {"translation-address": "192.0.2.10"},
    ],
)
def test_edited_rules_cannot_bypass_native_constraints(edit):
    from opennv_rosetta import ROOT as DEVICE
    from opennv_rosetta import parse, validate

    model = parse("vyos", MULTI)
    model[DEVICE]["nat44"]["translation-rule"][1].update(edit)
    with pytest.raises(ConfigError):
        validate(model)


def test_disabled_and_excluded_are_distinct_from_no_match():
    exempt = json.loads(EXEMPT_FLOWS)[1]
    disabled = EXEMPT + "set nat source rule 10 disable\nset nat source rule 110 disable\n"
    result = check_nat_flows("vyos", disabled, json.dumps([exempt]))
    assert result["results"][0]["actual"] == "no-match"
    assert result["results"][0]["rule"] is None
    assert not result["passed_known_checks"]
