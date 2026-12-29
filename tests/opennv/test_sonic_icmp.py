"""Keep community SONiC ICMP controls separate from adjacent CONFIG_DB features."""

import json

import pytest

from opennv_rosetta import ConfigError, parse, translate


@pytest.mark.parametrize(
    "native",
    [
        {"ICMP": {"GLOBAL": {"enabled": "false"}}},
        {"INTERFACE": {"Ethernet0": {"icmp_redirect": "disabled"}}},
        {"INTERFACE": {"Ethernet0": {"icmp_rate_limit": "100"}}},
        {"VLAN_INTERFACE": {"Vlan214": {"icmp_unreachable": "disabled"}}},
        {"VLAN_INTERFACE": {"Vlan214": {"path_mtu_discovery": "enabled"}}},
        {"INTERFACE": {"Ethernet0": {"ttl": "64"}}},
    ],
)
def test_unmodeled_icmp_lookalikes_and_ra_mtu_are_not_accepted(native):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(native))


@pytest.mark.parametrize("command", ["ping 192.0.2.1", "ping6 2001:db8::1", "traceroute 192.0.2.1"])
def test_operational_probes_are_not_config_db_documents(command):
    with pytest.raises(ConfigError):
        parse("sonic", command)


def test_linux_redirect_sysctl_is_not_sonic_config_db():
    with pytest.raises(ConfigError):
        parse("sonic", "net.ipv4.conf.all.send_redirects=0\n")


def test_icmp_session_config_is_counter_polling_only():
    native = {
        "FLEX_COUNTER_TABLE": {
            "ICMP_SESSION": {
                "FLEX_COUNTER_STATUS": "enable",
                "POLL_INTERVAL": "1000",
            }
        }
    }
    candidate = parse("sonic", json.dumps(native))
    device = candidate["opennv-rosetta:device"]
    assert device["sonic-flex-counters"] == {
        "profile": "sonic",
        "counter-group": [{"name": "ICMP_SESSION", "enabled": True, "poll-ms": 1000}],
    }
    assert "interfaces" not in device
    assert json.loads(translate("sonic", candidate)) == native


def test_icmpv6_acl_qualifier_is_packet_filtering_not_stack_control():
    native = {
        "ACL_TABLE": {
            "LAB_V6_ND": {
                "policy_desc": "synthetic ipv6 icmp filter",
                "type": "L3V6",
                "stage": "INGRESS",
                "ports": ["Ethernet8"],
            }
        },
        "ACL_RULE": {
            "LAB_V6_ND|RULE_20": {
                "priority": "200",
                "PACKET_ACTION": "FORWARD",
                "IP_TYPE": "IPV6ANY",
                "IP_PROTOCOL": "58",
                "ICMPV6_TYPE": "128",
            }
        },
    }
    candidate = parse("sonic", json.dumps(native))
    device = candidate["opennv-rosetta:device"]
    rule = device["packet-filters"]["access-list"][0]["rule"][0]
    assert {"kind": "protocol", "value": "icmpv6"} in rule["match"]
    assert {"kind": "icmpv6-type", "value": "128"} in rule["match"]
    assert "sonic-flex-counters" not in device
    assert "interfaces" not in device
    assert json.loads(translate("sonic", candidate)) == native
