from ipaddress import IPv4Network

import pytest

from opennv_rosetta import ROOT, ConfigError, parse


@pytest.mark.parametrize("length", range(33))
def test_dotted_netmask_not_wildcard(length):
    network = IPv4Network((0, length))
    prefix = f"192.0.2.1/{length}"
    fmt = "interface Ethernet1\n ip address 192.0.2.1 {}"
    data = parse("iosxe", fmt.format(network.netmask))
    assert data[ROOT]["interfaces"]["interface"][0]["config"]["address"] == [prefix]
    if length not in {0, 32}:
        with pytest.raises(ConfigError):
            parse("iosxe", fmt.format(network.hostmask))


@pytest.mark.parametrize(
    ("platform", "text"),
    [
        ("ios", "ip route 10.0.0.0 0.255.255.255 192.0.2.1"),
        ("iosxe", "ip route vrf LAB 10.0.0.0 0.255.255.255 Null0"),
        ("ios", "router bgp 64512\n network 10.0.0.0 mask 0.255.255.255"),
        ("ios", "router bgp 64512\n network 10.0.0.0 mask 8"),
        ("ios", "ip route 10.0.0.0 8 192.0.2.1"),
        ("ios", "interface range\n shutdown"),
        (
            "iosxe",
            "router bgp 64512\n address-family ipv4\n exit-address-family\n exit-address-family",
        ),
        (
            "iosxe",
            "vrf definition RED\n address-family ipv4\n exit-address-family\n exit-address-family",
        ),
        (
            "iosxe",
            "vrf definition RED\n address-family ipv4\nvrf definition BLUE\n exit-address-family",
        ),
        (
            "iosxe",
            "router bgp 64512\n address-family ipv4\n bgp log-neighbor-changes\n exit-address-family",
        ),
        ("sonic", '{"STATIC_ROUTE":{"192.0.2.1":{"nexthop":"203.0.113.2"}}}'),
        ("vyos", "set protocols static route 192.0.2.1 next-hop 203.0.113.1"),
    ],
)
def test_ambiguous_masks_scopes_and_missing_network_lengths(platform, text):
    with pytest.raises(ConfigError):
        parse(platform, text)
