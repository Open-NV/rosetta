"""Strict offline IOS and autonomous IOS XE DHCP IPoE subscriber support."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate

ROOT = Path(__file__).parents[2]
CASES = (
    ("ios", "ios-ipoe-dhcp-isg-subscriber"),
    ("iosxe", "iosxe-ipoe-dhcp-isg-subscriber"),
)


@pytest.mark.parametrize(("profile", "case_id"), CASES)
def test_research_fixture_round_trips(profile, case_id):
    rows = json.loads((ROOT / f"fixtures/research/{profile}.json").read_text())
    native = next(row["native"] for row in rows if row["id"] == case_id)
    candidate = parse(profile, native)
    rendered = translate(profile, candidate)
    assert parse(profile, rendered) == candidate
    assert "ip subscriber l2-connected" in rendered
    assert "initiator dhcp" in rendered
    assert rendered.rstrip().endswith(
        "no shutdown\n ip subscriber l2-connected\n  initiator dhcp\n!"
    )


@pytest.mark.parametrize("profile", ["nxos", "iosxe_sdwan", "eos", "vyos"])
def test_subscriber_mode_does_not_leak_to_other_profiles(profile):
    native = (
        "interface GigabitEthernet1/0/0.401\n"
        " encapsulation dot1Q 401\n"
        " ip address 192.0.2.1 255.255.255.0\n"
        " ip subscriber l2-connected\n  initiator dhcp\n"
    )
    with pytest.raises(ConfigError):
        parse(profile, native)


@pytest.mark.parametrize(
    "subscriber_lines",
    [
        "ip subscriber routed\n initiator dhcp",
        "ip subscriber l2-connected\n initiator dhcp class-aware",
        "ip subscriber l2-connected\n initiator radius-proxy",
        "ip subscriber l2-connected\n initiator unclassified mac-address",
        "ip subscriber l2-connected\n arp ignore local",
    ],
)
def test_unsupported_subscriber_modes_and_initiators_fail_closed(subscriber_lines):
    native = (
        "interface GigabitEthernet1/0/0.401\n"
        " encapsulation dot1Q 401\n"
        " ip address 192.0.2.1 255.255.255.0\n " + subscriber_lines.replace("\n ", "\n  ") + "\n"
    )
    with pytest.raises(ConfigError):
        parse("iosxe", native)


@pytest.mark.parametrize(
    "subscriber_lines",
    [
        "ip subscriber l2-connected\n ip subscriber l2-connected\n  initiator dhcp",
        "ip subscriber l2-connected\n  initiator dhcp\n  initiator dhcp",
    ],
)
def test_duplicate_subscriber_settings_fail_closed(subscriber_lines):
    native = (
        "interface GigabitEthernet1/0/0.401\n"
        " encapsulation dot1Q 401\n"
        " ip address 192.0.2.1 255.255.255.0\n " + subscriber_lines.replace("\n ", "\n  ") + "\n"
    )
    with pytest.raises(ConfigError):
        parse("ios", native)


def test_subscriber_requires_vlan_subinterface_encapsulation():
    native = (
        "interface GigabitEthernet1/0/0\n"
        " ip address 192.0.2.1 255.255.255.0\n"
        " ip subscriber l2-connected\n  initiator dhcp\n"
    )
    with pytest.raises(ConfigError):
        parse("ios", native)


def test_subscriber_profile_cannot_translate_between_ios_dialects():
    native = (
        "interface GigabitEthernet0/1/0.401\n"
        " encapsulation dot1Q 401\n"
        " ip address 192.0.2.1 255.255.255.0\n"
        " ip subscriber l2-connected\n  initiator dhcp\n"
    )
    with pytest.raises(ConfigError):
        translate("iosxe", parse("ios", native))


@pytest.mark.parametrize(
    "interface_name",
    [
        "GigabitEthernet0/1/0",
        "Vlan401.401",
        "Tunnel0.401",
        "Port-channel1.401",
        "Bundle-Ether1.401",
    ],
)
def test_ip_subscriber_requires_numbered_ethernet_subinterface(interface_name):
    native = (
        f"interface {interface_name}\n"
        " encapsulation dot1Q 401\n"
        " ip address 192.0.2.1 255.255.255.0\n"
        " ip subscriber l2-connected\n  initiator dhcp\n"
    )
    with pytest.raises(ConfigError):
        parse("iosxe", native)


@pytest.mark.parametrize(
    ("profile", "encapsulation"),
    [
        ("ios", "encapsulation dot1Q 401 native"),
        ("iosxe", "encapsulation dot1Q 401 native"),
        ("iosxe", "encapsulation dot1Q 401 second-dot1Q 22"),
    ],
)
def test_ip_subscriber_requires_one_non_native_8021q_tag(profile, encapsulation):
    native = (
        "interface GigabitEthernet0/1/0.401\n "
        + encapsulation
        + "\n ip address 192.0.2.1 255.255.255.0\n"
        " ip subscriber l2-connected\n  initiator dhcp\n"
    )
    with pytest.raises(ConfigError):
        parse(profile, native)


def test_ip_subscriber_rejects_switched_access_subinterface():
    native = (
        "interface GigabitEthernet0/1/0.401\n"
        " encapsulation dot1Q 401\n"
        " switchport mode access\n"
        " ip subscriber l2-connected\n  initiator dhcp\n"
    )
    with pytest.raises(ConfigError):
        parse("ios", native)
