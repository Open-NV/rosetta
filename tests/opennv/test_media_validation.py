"""Ethernet-only data-media boundaries, separate from virtual and console ports."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import parse, translate
from opennv_rosetta.model import ROOT, ConfigError, validate


def candidate_with_interfaces(*names):
    return {
        ROOT: {
            "interfaces": {
                "interface": [{"name": name, "config": {"name": name}} for name in names]
            }
        }
    }


@pytest.mark.parametrize(
    "name",
    [
        "Serial0/0/0",
        "Async1/0",
        "BRI0/0/0",
        "ATM0/1/0",
        "POS0/0/0",
        "SONET0/0/0",
        "HSSI0/0/0",
        "Dialer10",
        "Dot11Radio0",
        "wlan0",
        "wwan0",
        "T1/0",
        "HDLC0",
        "Multilink10",
        "Cellular0/1/0",
        "DSL0",
        "ADSL0",
        "VDSL0",
        "PPP0",
        "PPPoE0",
        "T10/0/0",
        "E10/0/0",
        "ATM0/0/0.100",
        "FrameRelay0",
        "Frame-Relay0/1",
        "frame_relay0.3",
        "PPPoe1",
        "Serial0/0/0.100",
    ],
)
def test_model_rejects_known_non_ethernet_data_interfaces(name):
    with pytest.raises(ConfigError, match="non-Ethernet"):
        validate(candidate_with_interfaces(name))


@pytest.mark.parametrize(
    "name",
    [
        "Ethernet1/1",
        "GigabitEthernet0/0/0",
        "Port-channel12",
        "Loopback10",
        "Vlan120",
        "Tunnel12",
        "Virtual-Template10",
        "Virtual-Access10",
        "tunnel-ip12",
        "Management0",
        "lo",
        "eth0",
        "br0",
        "tun10",
    ],
)
def test_model_preserves_ethernet_virtual_and_management_interfaces(name):
    assert (
        validate(candidate_with_interfaces(name))[ROOT]["interfaces"]["interface"][0]["name"]
        == name
    )


def test_parser_rejects_legacy_media_and_pppoe_or_pagp_commands():
    for text in (
        "interface Serial0/0/0\n description LAB-SERIAL\n",
        "interface GigabitEthernet0/0/1\n pppoe enable group LAB\n",
        "interface GigabitEthernet0/0/1\n pppoe-client dial-pool-number 10\n",
        "interface GigabitEthernet0/0/1\n channel-protocol pagp\n",
        "interface GigabitEthernet0/0/1\n channel-group 10 mode desirable\n",
        "interface GigabitEthernet0/0/1\n channel-group 10 mode auto\n",
        "interface GigabitEthernet0/0/1\n encapsulation frame-relay\n",
        "interface GigabitEthernet0/0/1\n encapsulation ppp\n",
        "interface ATM0/0/0.100\n ip address 192.0.2.1 255.255.255.252\n",
        "interface Serial0/0/0.100\n encapsulation frame-relay\n",
    ):
        with pytest.raises(ConfigError):
            parse("iosxe", text)


def test_lacp_and_virtual_routing_interfaces_remain_valid():
    parse(
        "iosxe",
        "interface GigabitEthernet0/0/1\n channel-group 10 mode active\n"
        "interface Port-channel10\n no shutdown\n"
        "interface Loopback10\n ip address 192.0.2.10 255.255.255.255\n",
    )
    parse(
        "iosxe",
        "router rip\n version 2\n network 192.0.2.0\n"
        "ipv6 router rip LAB-V6\n"
        "interface Loopback10\n ipv6 rip LAB-V6 enable\n",
    )
    # Media terms in labels are ordinary text, not interface types.
    parse("iosxe", "interface GigabitEthernet0/0/1\n description Serial PPPoE lab endpoint\n")


def test_ethernet_ripv2_and_virtual_loopback_remain_valid_together():
    model = parse(
        "iosxe",
        "interface GigabitEthernet0/0/1\n"
        " ip address 192.0.2.1 255.255.255.252\n"
        " ip rip send version 2\n"
        " ip rip receive version 2\n"
        "interface Loopback10\n ip address 198.51.100.1 255.255.255.0\n"
        "router rip\n version 2\n no auto-summary\n"
        " passive-interface default\n no passive-interface GigabitEthernet0/0/1\n"
        " network 192.0.2.0\n network 198.51.100.0\n",
    )
    assert parse("iosxe", translate("iosxe", model)) == model


def test_rip_reference_cannot_bypass_media_validation_without_interface_block():
    with pytest.raises(ConfigError, match="non-Ethernet"):
        parse("iosxe", "router rip\n version 2\ninterface Serial0/0/0\n ip rip send version 2\n")


def test_nested_route_interface_reference_uses_the_same_media_boundary():
    candidate = {
        ROOT: {
            "routing": {
                "static-route": [
                    {
                        "prefix": "192.0.2.0/24",
                        "next-hop": "198.51.100.1",
                        "outgoing-interface": "Serial0/0/0",
                    }
                ]
            }
        }
    }
    with pytest.raises(ConfigError, match="non-Ethernet"):
        validate(candidate)


def test_typed_rip_interface_reference_cannot_bypass_media_boundary():
    candidate = parse(
        "iosxe",
        "interface GigabitEthernet0/0/1\n ip rip send version 2\n"
        "router rip\n version 2\n network 192.0.2.0\n",
    )
    device = candidate[ROOT]
    device["interfaces"]["interface"][0]["name"] = "ATM0/0/0.100"
    device["interfaces"]["interface"][0]["config"]["name"] = "ATM0/0/0.100"
    device["rip"]["rip-process"][0]["rip-interface"][0]["name"] = "ATM0/0/0.100"
    with pytest.raises(ConfigError, match="non-Ethernet"):
        validate(candidate)


def test_gre_tunnel_source_rejects_non_ethernet_data_interface():
    with pytest.raises(ConfigError, match="tunnel source"):
        parse(
            "iosxe",
            "interface Tunnel10\n tunnel source Serial0/0/0\n"
            " tunnel destination 192.0.2.2\n tunnel mode gre ip\n",
        )


def test_serial_console_management_names_are_not_data_interfaces():
    path = Path(__file__).parents[2] / "fixtures/research/vyos.json"
    case = next(
        row for row in json.loads(path.read_text()) if row["id"] == "vyos-more-console-serial"
    )
    parse("vyos", case["native"])


@pytest.mark.parametrize(
    "text",
    [
        "logging source-interface Serial0/1\n",
        "router ospf 10\n passive-interface Serial0/1\n",
    ],
)
def test_source_and_routing_references_cannot_reintroduce_a_non_ethernet_link(text):
    with pytest.raises(ConfigError, match="non-Ethernet"):
        parse("ios", text)


def test_interface_leaf_lists_follow_the_same_media_rule():
    with pytest.raises(ConfigError, match="non-Ethernet"):
        validate({ROOT: {"system": {"config": {"lldp-interface": ["eth0", "Serial0/1"]}}}})
