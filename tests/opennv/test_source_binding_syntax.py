"""Focused, offline grammar and conflict checks for static IPv4 bindings."""

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.source_binding import parse_line, render, validate


@pytest.mark.parametrize(
    "profile,line,expected",
    [
        (
            "ios",
            "ip source binding 0001.1234.1234 vlan 1 172.20.50.5 interface gigabitethernet1/0/1",
            [
                {
                    "mac": "0001.1234.1234",
                    "ipv4": "172.20.50.5",
                    "vlan": 1,
                    "interface": "GigabitEthernet1/0/1",
                }
            ],
        ),
        (
            "iosxe",
            "ip source binding 0200.0230.0002 vlan 11 10.0.0.4 interface GigabitEthernet1/0/1",
            [
                {
                    "mac": "0200.0230.0002",
                    "ipv4": "10.0.0.4",
                    "vlan": 11,
                    "interface": "GigabitEthernet1/0/1",
                }
            ],
        ),
        (
            "nxos",
            "ip source binding 192.0.2.10 001f.28bd.0013 vlan 100 interface ethernet 2/3",
            [
                {
                    "mac": "001f.28bd.0013",
                    "ipv4": "192.0.2.10",
                    "vlan": 100,
                    "interface": "Ethernet2/3",
                }
            ],
        ),
        (
            "nxos",
            "ip source binding 192.0.2.11 001f.28bd.0014 vlan 101 interface Ethernet2/4",
            [
                {
                    "mac": "001f.28bd.0014",
                    "ipv4": "192.0.2.11",
                    "vlan": 101,
                    "interface": "Ethernet2/4",
                }
            ],
        ),
        (
            "eos",
            "ip source binding 192.0.2.20 0001.0001.0001 vlan 1 interface Ethernet1",
            [{"mac": "0001.0001.0001", "ipv4": "192.0.2.20", "vlan": 1, "interface": "Ethernet1"}],
        ),
        (
            "eos",
            "ip source binding 192.0.2.21 0001.0001.0002 vlan 10-12,20 interface ethernet 4/1",
            [
                {
                    "mac": "0001.0001.0002",
                    "ipv4": "192.0.2.21",
                    "vlan": vlan,
                    "interface": "Ethernet4/1",
                }
                for vlan in (10, 11, 12, 20)
            ],
        ),
    ],
)
def test_documented_vendor_grammar_and_canonical_render(profile, line, expected):
    assert parse_line(profile, line) == expected
    assert parse_line(profile, "description unrelated") == []
    rendered = render(profile, expected)
    reparsed = [row for command in rendered for row in parse_line(profile, command)]
    assert reparsed == expected


@pytest.mark.parametrize(
    "profile,line",
    [
        ("ios", "ip source binding 192.0.2.1 0001.0001.0001 vlan 1 interface GigabitEthernet1/0/1"),
        ("iosxe", "ip source binding 0001.0001.0001 vlan 1 192.0.2.1 interface Ethernet1/0/1"),
        ("nxos", "ip source binding 0001.0001.0001 192.0.2.1 vlan 1 interface Ethernet2/3"),
        ("eos", "ip source binding 0001.0001.0001 192.0.2.1 vlan 1 interface Ethernet1"),
        ("nxos", "ip source binding 192.0.2.1 0001.0001.0001 vlan 0 interface Ethernet2/3"),
        ("nxos", "ip source binding 192.0.2.1 0001.0001.0001 vlan 4095 interface Ethernet2/3"),
        ("nxos", "ip source binding 192.0.2.1 0001.0001.0001 vlan 1 interface Ethernet1/0"),
        ("eos", "ip source binding 192.0.2.1 0001.0001.0001 vlan 1 interface Ethernet1/0"),
        ("nxos", "ip source binding 192.0.2.1 0001.0001.0001 vlan 1 interface Ethernet999999/3"),
        ("eos", "ip source binding 192.0.2.1 0001.0001.0001 vlan 1 interface Ethernet1/999999"),
        ("nxos", "ip source binding 192.0.2.1 0001.0001.0001 vlan 1 interface Ethernet1/5000"),
        ("eos", "ip source binding 192.0.2.1 0001.0001.0001 vlan 1-3,3 interface Ethernet1"),
        ("ios", "ip source binding 0001.0001.0001 vlan 1 192.0.2.1 interface Gi1/0/1"),
        ("nxos", "ip source binding 192.0.2.1 0001.0001.0001 vlan 1 interface port-channel12"),
        ("eos", "ip source binding 192.0.2.1 0001.0001.0001 vlan 1 interface Vlan1"),
        ("nxos", "ip source binding 224.0.0.1 0001.0001.0001 vlan 1 interface Ethernet2/3"),
        ("nxos", "ip source binding 192.0.2.1 0100.0000.0001 vlan 1 interface Ethernet2/3"),
        (
            "iosxe",
            "ip source binding 0100.0230.0002 vlan 11 10.0.0.4 interface GigabitEthernet1/0/1",
        ),
        ("nxos", "ip source binding 192.0.2.1 ffff.ffff.ffff vlan 1 interface Ethernet2/3"),
        ("nxos", "ip source binding 0.0.0.0 0001.0001.0001 vlan 1 interface Ethernet2/3"),
        ("nxos", "no ip source binding 192.0.2.1 0001.0001.0001 vlan 1 interface Ethernet2/3"),
    ],
)
def test_wrong_order_or_unsafe_binding_is_rejected(profile, line):
    with pytest.raises(ConfigError):
        parse_line(profile, line)


def test_conflicts_are_scoped_by_vlan_and_binding_identity():
    base = {"mac": "0001.0001.0001", "ipv4": "192.0.2.1", "vlan": 10, "interface": "Ethernet2/3"}
    validate("nxos", [base, {**base, "vlan": 11}])
    with pytest.raises(ConfigError):
        validate("nxos", [base, {**base, "interface": "Ethernet2/4"}])
    with pytest.raises(ConfigError):
        validate("nxos", [base, {**base, "mac": "0001.0001.0002", "interface": "Ethernet2/4"}])
    with pytest.raises(ConfigError):
        validate("nxos", [base, {**base, "ipv4": "192.0.2.2", "interface": "Ethernet2/4"}])
    with pytest.raises(ConfigError):
        validate("nxos", [base, base.copy()])


@pytest.mark.parametrize(
    "profile,row",
    [
        (
            "ios",
            {
                "mac": "0001.0001.0001",
                "ipv4": "192.0.2.1",
                "vlan": True,
                "interface": "GigabitEthernet1/0/1",
            },
        ),
        (
            "iosxe",
            {
                "mac": "0001.0001.0001",
                "ipv4": "192.0.2.1/24",
                "vlan": 1,
                "interface": "GigabitEthernet1/0/1",
            },
        ),
        (
            "nxos",
            {"mac": "0001:0001:0001", "ipv4": "192.0.2.1", "vlan": 1, "interface": "Ethernet2/3"},
        ),
        (
            "eos",
            {"mac": "0001.0001.0001", "ipv4": "192.0.2.1", "vlan": 1, "interface": "ethernet1"},
        ),
    ],
)
def test_typed_rows_require_exact_canonical_representation(profile, row):
    with pytest.raises(ConfigError):
        validate(profile, [row])


def test_eos_range_expansion_conflicts_and_render_expanded_rows():
    rows = parse_line(
        "eos", "ip source binding 192.0.2.21 0001.0001.0002 vlan 10-12 interface Ethernet4/1"
    )
    commands = render("eos", rows)
    assert commands == [
        f"ip source binding 192.0.2.21 0001.0001.0002 vlan {vlan} interface Ethernet4/1"
        for vlan in (10, 11, 12)
    ]
    with pytest.raises(ConfigError):
        validate("eos", [*rows, {**rows[0], "ipv4": "192.0.2.99"}])
