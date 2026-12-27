import json
from pathlib import Path

import pytest

from opennv_rosetta.filter_native import FilterNative, render, validate_filters
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import decode_json, inspect

ROOT = Path(__file__).parents[2]


def fixture(platform, case_id):
    rows = json.loads((ROOT / f"fixtures/research/{platform}.json").read_text())
    return next(row for row in rows if row["id"] == case_id)


def test_sonic_acl_rows_preserve_native_key_priority_and_match_order():
    case = fixture("sonic", "sonic-acl-extended-tcp-destination-port")
    rows = decode_json(case["native"])
    parser = FilterNative()
    table_name, table_fields = next(iter(rows["ACL_TABLE"].items()))
    assert parser.sonic("ACL_TABLE", table_name, table_fields)
    row_key, fields = next(iter(rows["ACL_RULE"].items()))
    assert parser.sonic("ACL_RULE", row_key, fields)
    acl = parser.data()["access-list"][0]
    assert acl["style"] == "extended"
    rule = acl["rule"][0]
    assert rule["native-key"] == row_key
    assert rule["priority"] == 100
    assert [item["kind"] for item in rule["match"]] == [
        "source-prefix",
        "destination-prefix",
        "protocol",
        "destination-port",
    ]


def test_sonic_render_emits_config_db_rows_and_rejects_conflicts():
    case = fixture("sonic", "sonic-acl-extended-udp-range-drop")
    parser = FilterNative()
    rows = decode_json(case["native"])
    for table, table_rows in rows.items():
        for key, fields in table_rows.items():
            assert parser.sonic(table, key, fields)
    db = {}
    assert render("sonic", parser.data(), db) == []
    assert db["ACL_TABLE"]["LAB_EXT_UDP"]["type"] == "L3"
    assert db["ACL_RULE"]["LAB_EXT_UDP|RULE_20"]["L4_DST_PORT_RANGE"] == "10000-10010"
    with pytest.raises(ConfigError, match="Conflicting SONiC ACL"):
        render("sonic", parser.data(), {"ACL_TABLE": {"LAB_EXT_UDP": {}}})


def test_sonic_rules_can_precede_their_table_in_sorted_json():
    parser = FilterNative()
    rule = {
        "priority": "100",
        "PACKET_ACTION": "DROP",
        "SRC_IPV6": "2001:db8:bad::/48",
    }
    assert parser.sonic("ACL_RULE", "LAB_V6|RULE_10", rule)
    assert parser.sonic(
        "ACL_TABLE", "LAB_V6", {"type": "L3V6", "ports": ["Ethernet8"], "stage": "INGRESS"}
    )
    assert parser.data()["access-list"][0]["rule"][0]["native-key"] == "LAB_V6|RULE_10"
    orphan = FilterNative()
    assert orphan.sonic("ACL_RULE", "LAB_V6|RULE_10", rule)
    with pytest.raises(ConfigError, match="missing table"):
        orphan.data()


@pytest.mark.parametrize(
    ("table", "key", "fields"),
    [
        ("ACL_TABLE", "BAD", {"type": "MIRROR", "ports": ["Ethernet8"], "stage": "INGRESS"}),
        (
            "ACL_TABLE",
            "BAD",
            {"type": "L3", "ports": ["Ethernet8"], "stage": "INGRESS", "unexpected": "x"},
        ),
    ],
)
def test_sonic_rejects_unknown_acl_table_shapes(table, key, fields):
    assert not FilterNative().sonic(table, key, fields)


def test_sonic_rejects_unknown_actions_and_invalid_ranges():
    parser = FilterNative()
    assert parser.sonic(
        "ACL_TABLE", "LAB", {"type": "L3", "ports": ["Ethernet8"], "stage": "INGRESS"}
    )
    assert not parser.sonic(
        "ACL_RULE",
        "LAB|RULE_10",
        {"priority": "10", "PACKET_ACTION": "MIRROR", "SRC_IP": "192.0.2.0/24"},
    )
    assert not parser.sonic(
        "ACL_RULE",
        "LAB|RULE_10",
        {"priority": "10", "PACKET_ACTION": "DROP", "L4_DST_PORT_RANGE": "443-80"},
    )


def test_vyos_fixtures_parse_and_render_without_losing_match_order():
    case = fixture("vyos", "vyos-acl-extended-tcp-https")
    parser = FilterNative()
    for statement in inspect("vyos", case["native"]).statements:
        assert parser.vyos(statement.fields)
    data = parser.data()
    acl = data["access-list"][0]
    assert acl["style"] == "extended"
    assert [m["kind"] for m in acl["rule"][0]["match"]] == [
        "source-prefix",
        "destination-prefix",
        "protocol",
        "destination-port",
    ]
    rendered = render("vyos", data)
    rendered_text = "\n".join(rendered)
    assert rendered_text.index("source address") < rendered_text.index("destination address")
    assert rendered_text.index("protocol tcp") < rendered_text.index("destination port 443")


def test_vyos_valid_port_range_and_rejects_invalid_actions_and_ranges():
    parser = FilterNative()
    assert parser.vyos("set firewall ipv4 name LAB default-action drop")
    assert parser.vyos("set firewall ipv4 name LAB rule 10 protocol tcp")
    assert parser.vyos("set firewall ipv4 name LAB rule 10 destination port 8000-8010")
    assert parser.vyos("set firewall ipv4 name LAB rule 10 action accept")
    assert any("destination port 8000-8010" in line for line in render("vyos", parser.data()))
    bad = FilterNative()
    assert not bad.vyos("set firewall ipv4 name LAB rule 10 action mirror")
    assert not bad.vyos("set firewall ipv4 name LAB rule 10 destination port 8010-8000")


def test_vyos_ipv6_icmpv6_is_family_checked_and_platform_scoped():
    parser = FilterNative()
    assert parser.vyos("set firewall ipv6 name LAB rule 10 protocol icmpv6")
    assert parser.vyos("set firewall ipv6 name LAB rule 10 icmpv6 type-name nd-router-solicit")
    assert parser.vyos("set firewall ipv6 name LAB rule 10 action accept")
    data = parser.data()
    assert data["access-list"][0]["family"] == "ipv6"
    assert "icmpv6 type-name nd-router-solicit" in "\n".join(render("vyos", data))
    with pytest.raises(ConfigError, match="native platform mismatch"):
        render("sonic", data, {})


def test_filter_validation_is_fail_closed():
    with pytest.raises(ConfigError, match="Invalid packet-filter"):
        validate_filters({"access-list": [{"name": "LAB", "native-platform": "other"}]})
    with pytest.raises(ConfigError, match="Invalid ACL match"):
        validate_filters(
            {
                "access-list": [
                    {
                        "name": "LAB",
                        "native-platform": "vyos",
                        "family": "ipv4",
                        "style": "standard",
                        "rule": [
                            {
                                "sequence": 10,
                                "action": "accept",
                                "match": [{"kind": "mystery", "value": "x"}],
                            }
                        ],
                    }
                ]
            }
        )


def test_integrated_research_acl_cases_parse_and_roundtrip():
    from opennv_rosetta.parsers import parse
    from opennv_rosetta.render import translate

    for platform in ("sonic", "vyos"):
        rows = json.loads((ROOT / f"fixtures/research/{platform}.json").read_text())
        for row in rows:
            if not row["id"].startswith(platform + "-acl-"):
                continue
            candidate = parse(platform, row["native"])
            rendered = translate(platform, candidate)
            parse(platform, rendered)


def test_sonic_render_preserves_actual_config_db_tokens():
    from opennv_rosetta import parse, translate

    for row in json.loads((ROOT / "fixtures/research/sonic.json").read_text()):
        if not row["id"].startswith("sonic-acl-"):
            continue
        native = row["native"]
        assert json.loads(translate("sonic", parse("sonic", native))) == json.loads(native)
        for fields in json.loads(native)["ACL_RULE"].values():
            assert fields["PACKET_ACTION"] in {"DROP", "FORWARD"}
            if "IP_PROTOCOL" in fields:
                assert fields["IP_PROTOCOL"].isdigit()


def test_vyos_does_not_invent_default_deny():
    from opennv_rosetta import parse, translate

    native = "set firewall ipv4 name EXAMPLE rule 10 source address 192.0.2.0/24\nset firewall ipv4 name EXAMPLE rule 10 action accept"
    assert "default-action" not in translate("vyos", parse("vyos", native))


@pytest.mark.parametrize(
    "changes",
    [
        {"IP_PROTOCOL": "tcp"},
        {"PACKET_ACTION": "ACCEPT"},
        {"IP_PROTOCOL": "1"},
        {"IP_PROTOCOL": "58"},
        {"IP_PROTOCOL": []},
        {"SRC_IP": "192.0.2.1/24"},
        {"SRC_IP": "192.0.2.0/0.0.0.255"},
        {"L4_DST_PORT_RANGE": "442-448"},
        {"PRIORITY": "999"},
    ],
)
def test_sonic_acl_ambiguous_values_are_rejected(changes):
    from opennv_rosetta import parse

    rows = json.loads(fixture("sonic", "sonic-acl-extended-tcp-destination-port")["native"])
    next(iter(rows["ACL_RULE"].values())).update(changes)
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(rows))


def test_custom_acl_capabilities_resolve_before_rule_or_table():
    from opennv_rosetta import parse, translate

    original = decode_json(fixture("sonic", "sonic-acl-portchannel-binding")["native"])
    for keys in [list(original), list(reversed(original))]:
        source = json.dumps({k: original[k] for k in keys})
        model = parse("sonic", source)
        assert json.loads(translate("sonic", model)) == original
        filters = model["opennv-rosetta:device"]["packet-filters"]
        assert filters["sonic-table-type"] == [
            {
                "name": "LAB_PORTCHANNEL_L3",
                "matches": ["SRC_IP"],
                "actions": ["PACKET_ACTION"],
                "bind-points": ["PORTCHANNEL"],
            }
        ]
        assert filters["access-list"][0]["sonic-type"] == "LAB_PORTCHANNEL_L3"


@pytest.mark.parametrize(
    "key,value",
    [
        ("MATCHES", ["DST_IP"]),
        ("MATCHES", ["SRC_IP", "SRC_IPV6"]),
        ("MATCHES", ["SRC_IP", "SRC_IP"]),
        ("MATCHES", ["SRC_IP", []]),
        ("ACTIONS", ["MIRROR_INGRESS_ACTION"]),
        ("ACTIONS", "PACKET_ACTION"),
        ("BIND_POINTS", ["PORT"]),
        ("BIND_POINTS", []),
        ("EXTRA", ["unknown"]),
    ],
)
def test_custom_acl_rejects_conflicts_and_unsupported_types(key, value):
    from opennv_rosetta import parse

    db = decode_json(fixture("sonic", "sonic-acl-portchannel-binding")["native"])
    db["ACL_TABLE_TYPE"]["LAB_PORTCHANNEL_L3"][key] = value
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(db))


def test_custom_acl_requires_referenced_and_satisfied_type():
    from opennv_rosetta import parse

    db = decode_json(fixture("sonic", "sonic-acl-portchannel-binding")["native"])
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({"ACL_TABLE_TYPE": db["ACL_TABLE_TYPE"]}))
    db.pop("ACL_TABLE_TYPE")
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(db))
