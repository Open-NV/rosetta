"""Check first-match ICMPv6 ACL decisions, including wildcard and zero codes."""

import json

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.acl_flow_check import check_acl_flows

CONFIG = """ip access-list extended WEB4
 90 deny ip any any
!
ipv6 access-list WEB6
 permit icmp any any 2 sequence 20
 permit icmp any any nd-ns sequence 30
 permit icmp any any 136 0 sequence 40
 deny ipv6 any any sequence 90
!
interface GigabitEthernet1
 description ICMPV6-FLOW-CHECK
 ipv6 traffic-filter WEB6 out
!
"""


def flow(icmp_type, icmp_code, expected):
    return {
        "acl": "WEB6",
        "direction": "egress",
        "protocol": "icmpv6",
        "source": "2001:db8:1::10",
        "destination": "2001:db8:2::20",
        "icmp-type": icmp_type,
        "icmp-code": icmp_code,
        "expected": expected,
    }


def check(flows):
    return check_acl_flows("iosxe", CONFIG, json.dumps(flows), interface="GigabitEthernet1")


def test_icmpv6_wildcard_code_and_explicit_zero_obey_first_match_and_final_deny():
    cases = [
        flow(2, 0, "permit"),
        flow(2, 255, "permit"),
        flow(135, 0, "permit"),
        flow(135, 255, "permit"),
        flow(136, 0, "permit"),
        flow(136, 1, "deny"),
        flow(134, 0, "deny"),
    ]
    report = check(cases)
    assert report["passed_known_checks"] is True
    assert report["binding_checked"] is True
    assert report["forwarding_verified"] is False
    assert [item["sequence"] for item in report["results"]] == [20, 20, 30, 30, 40, 90, 90]
    assert all(item["matched"] for item in report["results"])


@pytest.mark.parametrize(
    "change",
    [
        {"icmp-type": -1},
        {"icmp-type": 256},
        {"icmp-type": True},
        {"icmp-code": -1},
        {"icmp-code": 256},
        {"icmp-code": False},
        {"icmp-code": None},
        {"source-port": 1000},
        {"destination-port": 80},
        {"protocol": "icmp"},
        {"source": "192.0.2.1"},
        {"destination": "192.0.2.2"},
        {"unexpected": 1},
    ],
    ids=(
        "type-low",
        "type-high",
        "type-bool",
        "code-low",
        "code-high",
        "code-bool",
        "code-required",
        "source-port-not-allowed",
        "destination-port-not-allowed",
        "wrong-protocol",
        "ipv4-source",
        "ipv4-destination",
        "extra-field",
    ),
)
def test_icmpv6_flow_requires_explicit_bounded_type_and_code_and_no_ports(change):
    case = flow(135, 0, "permit")
    case.update(change)
    with pytest.raises(ConfigError):
        check([case])


def test_icmpv6_values_must_be_integers_not_numeric_strings_or_floats():
    for key, value in (("icmp-type", "135"), ("icmp-code", "0"), ("icmp-code", 0.0)):
        case = flow(135, 0, "permit")
        case[key] = value
        with pytest.raises(ConfigError):
            check([case])
