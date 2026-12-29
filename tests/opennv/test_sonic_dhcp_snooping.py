import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.sonic_dhcp_snooping import ROOT, parse, render, validate


def test_micas_dual_stack_trust_binding_round_trip():
    text = """ip dhcp snooping
no ip dhcp snooping verify mac-address
ip dhcp snooping vlan 100,200
ip source binding 192.0.2.17 02:00:00:00:00:17 vlan 100 interface Ethernet0
ipv6 dhcp snooping
ipv6 dhcp snooping vlan 100
interface Ethernet1
 ip dhcp snooping trust
 ipv6 dhcp snooping trust
"""
    got = parse(text, "micas-4.4.0")
    families = got[ROOT]["family"]
    assert families[0]["vlan"] == [100, 200]
    assert families[0]["verify-mac-address"] is False
    assert families[0]["binding"] == [
        {"address": "192.0.2.17", "mac": "02:00:00:00:00:17", "vlan": 100, "interface": "Ethernet0"}
    ]
    assert families[0]["trusted-interface"] == ["Ethernet1"]
    assert families[1]["trusted-interface"] == ["Ethernet1"]
    assert parse(render(got), "micas-4.4.0") == got


def test_dell_only_fixture_backed_subset():
    text = """ip dhcp snooping
ip dhcp snooping vlan 100
ipv6 dhcp snooping
ipv6 dhcp snooping vlan 100
interface Eth 1/1
 ip dhcp snooping trust
 ipv6 dhcp snooping trust
"""
    got = parse(text, "dell-enterprise")
    assert [r["name"] for r in got[ROOT]["family"]] == ["ip", "ipv6"]
    assert parse(render(got), "dell-enterprise") == got


@pytest.mark.parametrize(
    "text,profile",
    [
        ("ip dhcp snooping vlan 100\n", "micas-4.4.0"),
        ("ip dhcp snooping\nip dhcp snooping vlan 0\n", "micas-4.4.0"),
        (
            "ip dhcp snooping\nip dhcp snooping vlan 100\nip source binding 192.0.2.1 02:00:00:00:00:01 vlan 200 interface Ethernet0\n",
            "micas-4.4.0",
        ),
        ("ip dhcp snooping\nip dhcp snooping vlan 100,200\n", "dell-enterprise"),
        (
            "ip dhcp snooping\nip dhcp snooping vlan 100\ninterface Ethernet1\n ip dhcp snooping trust\n",
            "dell-enterprise",
        ),
        ("ip dhcp snooping\nip dhcp snooping vlan 100\n", "community-sonic"),
    ],
)
def test_rejects_unsupported_or_invalid_cli(text, profile):
    with pytest.raises(ConfigError):
        parse(text, profile)


def test_validate_rejects_noncanonical_binding_mac():
    candidate = {
        ROOT: {
            "profile": "micas-4.4.0",
            "family": [
                {
                    "name": "ipv6",
                    "enabled": True,
                    "vlan": [100],
                    "binding": [
                        {
                            "address": "2001:db8::1",
                            "mac": "02:00:00:00:00:FF",
                            "vlan": 100,
                            "interface": "Ethernet1",
                        }
                    ],
                }
            ],
        }
    }
    with pytest.raises(ConfigError):
        validate(candidate)


@pytest.mark.parametrize(
    "candidate",
    [
        {
            ROOT: {
                "profile": "micas-4.4.0",
                "family": [
                    {"name": "ip", "enabled": True, "vlan": [100], "trusted-interface": ["Eth 1/1"]}
                ],
            }
        },
        {
            ROOT: {
                "profile": "micas-4.4.0",
                "family": [{"name": "ip", "enabled": True, "vlan": [100], "trusted-interface": []}],
            }
        },
        {
            ROOT: {
                "profile": "micas-4.4.0",
                "family": [
                    {"name": "ip", "enabled": True, "vlan": [100], "verify-mac-address": True}
                ],
            }
        },
    ],
)
def test_validate_rejects_lossy_or_wrong_profile_shapes(candidate):
    with pytest.raises(ConfigError):
        validate(candidate)


@pytest.mark.parametrize(
    "text",
    [
        "ip dhcp snooping\nip dhcp snooping vlan 100\ninterface Ethernet1\n",
        "ip dhcp snooping\nip dhcp snooping vlan 100\ninterface Ethernet01\n ip dhcp snooping trust\n",
        "ip dhcp snooping\nip dhcp snooping vlan 100\ninterface Eth 1/1\n ip dhcp snooping trust\n",
    ],
)
def test_parser_rejects_empty_or_noncanonical_interface_contexts(text):
    with pytest.raises(ConfigError):
        parse(text, "micas-4.4.0")
