"""SONiC L3 and L3V6 ACL fields added to the native filter profile."""

import json

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.filter_native import validate_filters


@pytest.mark.parametrize(
    ("acl_type", "protocol", "field", "value", "kind"),
    [
        ("L3", "1", "ICMP_CODE", "7", "icmp-code"),
        ("L3V6", "58", "ICMPV6_CODE", "3", "icmpv6-code"),
        ("L3", "6", "VLAN_ID", "4094", "outer-vlan-id"),
    ],
)
def test_sonic_acl_fields_parse_and_render(acl_type, protocol, field, value, kind):
    native = {
        "ACL_TABLE": {
            "FIELD_TEST": {
                "type": acl_type,
                "stage": "INGRESS",
                "ports": ["Ethernet0"],
            }
        },
        "ACL_RULE": {
            "FIELD_TEST|RULE_10": {
                "priority": "10",
                "PACKET_ACTION": "FORWARD",
                "IP_PROTOCOL": protocol,
                field: value,
            }
        },
    }
    candidate = parse("sonic", json.dumps(native))
    acl = candidate["opennv-rosetta:device"]["packet-filters"]["access-list"][0]
    assert {"kind": kind, "value": value} in acl["rule"][0]["match"]
    assert json.loads(translate("sonic", candidate)) == native


@pytest.mark.parametrize(
    ("family", "kind", "value", "protocol"),
    [
        ("ipv4", "icmp-code", "00", "icmp"),
        ("ipv4", "icmp-code", "256", "icmp"),
        ("ipv4", "icmp-code", "1", "tcp"),
        ("ipv6", "icmp-code", "1", "icmp"),
        ("ipv6", "icmpv6-code", "1", "tcp"),
        ("ipv6", "icmpv6-code", "256", "icmpv6"),
        ("ipv4", "outer-vlan-id", "0", "tcp"),
        ("ipv4", "outer-vlan-id", "4095", "tcp"),
    ],
)
def test_sonic_acl_fields_reject_invalid_values_and_guards(family, kind, value, protocol):
    native_protocol = {"icmp": "1" if family == "ipv4" else "58", "icmpv6": "58", "tcp": "6"}[
        protocol
    ]
    field = {
        "icmp-code": "ICMP_CODE",
        "icmpv6-code": "ICMPV6_CODE",
        "outer-vlan-id": "VLAN_ID",
    }[kind]
    acl_type = "L3" if family == "ipv4" else "L3V6"
    native = {
        "ACL_TABLE": {
            "FIELD_TEST": {
                "type": acl_type,
                "stage": "INGRESS",
                "ports": ["Ethernet0"],
            }
        },
        "ACL_RULE": {
            "FIELD_TEST|RULE_10": {
                "priority": "10",
                "PACKET_ACTION": "FORWARD",
                "IP_PROTOCOL": native_protocol,
                field: value,
            }
        },
    }
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(native))


def test_new_fields_are_not_available_to_vyos():
    with pytest.raises(ConfigError):
        validate_filters(
            {
                "access-list": [
                    {
                        "name": "VYOS_TEST",
                        "native-platform": "vyos",
                        "family": "ipv4",
                        "style": "extended",
                        "rule": [
                            {
                                "sequence": 1,
                                "action": "accept",
                                "match": [{"kind": "outer-vlan-id", "value": "5"}],
                            }
                        ],
                    }
                ]
            }
        )
