"""Focused coverage for standalone SONiC FRR unicast address families."""

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta import sonic_frr_bgp as bgp

ROOT = "opennv-sonic-frr-bgp:bgp-config"


@pytest.mark.parametrize(
    ("family", "peer", "prefix"),
    [
        ("ipv4 unicast", "192.0.2.2", "198.51.100.0/24"),
        ("ipv6 unicast", "2001:db8::2", "2001:db8:100::/48"),
    ],
)
def test_unicast_family_round_trips_activation_and_network(family, peer, prefix):
    source = (
        "router bgp 64512\n"
        f" neighbor {peer} remote-as 64513\n"
        f" address-family {family}\n"
        f"  neighbor {peer} activate\n"
        f"  network {prefix}\n"
        " exit-address-family\n"
        "exit\n"
    )

    candidate = bgp.parse(source)
    expected_name = family.replace(" ", "-")
    assert candidate[ROOT]["afi-safi"] == [
        {"name": expected_name, "activate": [peer], "network": [prefix]}
    ]
    assert bgp.parse(bgp.render(candidate)) == candidate


@pytest.mark.parametrize(
    ("family", "peer", "prefix"),
    [
        ("ipv4 unicast", "192.0.2.2", "198.51.100.0/24"),
        ("ipv6 unicast", "2001:db8::2", "2001:db8:100::/48"),
    ],
)
def test_unicast_network_only_is_allowed(family, peer, prefix):
    source = (
        "router bgp 64512\n"
        f" neighbor {peer} remote-as 64513\n"
        f" address-family {family}\n"
        f"  network {prefix}\n"
        " exit-address-family\n"
        "exit\n"
    )
    assert bgp.parse(bgp.render(bgp.parse(source))) == bgp.parse(source)


@pytest.mark.parametrize(
    "source",
    [
        "router bgp 64512\n neighbor 192.0.2.2 remote-as 64513\n address-family ipv4 unicast\n  network 198.51.100.1/24\n exit-address-family\nexit\n",
        "router bgp 64512\n neighbor 192.0.2.2 remote-as 64513\n address-family ipv4 unicast\n  network 2001:db8::/32\n exit-address-family\nexit\n",
        "router bgp 64512\n neighbor 192.0.2.2 remote-as 64513\n address-family ipv4 unicast\n  network bad\n exit-address-family\nexit\n",
        "router bgp 64512\n neighbor 192.0.2.2 remote-as 64513\n address-family ipv4 unicast\n  neighbor 2001:db8::2 activate\n exit-address-family\nexit\n",
        "router bgp 64512\n neighbor 192.0.2.2 remote-as 64513\n address-family ipv4 unicast\n exit-address-family\nexit\n",
    ],
)
def test_unicast_rejects_invalid_prefix_family_activation_or_empty_family(source):
    with pytest.raises(ConfigError):
        bgp.parse(source)


def test_unicast_rejects_duplicate_or_invalid_mutated_networks():
    candidate = bgp.parse(
        "router bgp 64512\n"
        " neighbor 192.0.2.2 remote-as 64513\n"
        " address-family ipv4 unicast\n"
        "  network 198.51.100.0/24\n"
        " exit-address-family\n"
        "exit\n"
    )
    candidate[ROOT]["afi-safi"][0]["network"].append("198.51.100.0/24")
    with pytest.raises(ConfigError):
        bgp.validate(candidate)
    candidate[ROOT]["afi-safi"][0]["network"] = ["198.51.100.0/024"]
    with pytest.raises(ConfigError):
        bgp.validate(candidate)


@pytest.mark.parametrize(
    "command",
    ["  local-install Ethernet0", "  distribute bgp-fabric-link-state"],
)
def test_unicast_rejects_flow_or_fabric_controls(command):
    source = (
        "router bgp 64512\n"
        " neighbor 192.0.2.2 remote-as 64513\n"
        " address-family ipv4 unicast\n"
        f"{command}\n"
        " exit-address-family\n"
        "exit\n"
    )
    with pytest.raises(ConfigError):
        bgp.parse(source)


def test_transport_address_does_not_determine_the_announced_address_family():
    config = (
        "router bgp 64512\n"
        " no bgp default ipv4-unicast\n"
        " neighbor 192.0.2.2 remote-as 64513\n"
        " address-family ipv6 unicast\n"
        "  neighbor 192.0.2.2 activate\n"
        "  network 2001:db8:100::/48\n"
        " exit-address-family\n"
        "exit\n"
    )
    assert bgp.render(bgp.parse(config)) == config
    with pytest.raises(ConfigError):
        bgp.parse(config.replace("2001:db8:100::/48", "fe80::%eth0/64"))
