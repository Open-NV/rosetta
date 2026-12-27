from ipaddress import IPv4Network

import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate


@pytest.mark.parametrize("prefixlen", range(33))
def test_ospf_wildcard_uses_inverse_convention(prefixlen):
    network = IPv4Network((0, prefixlen))
    native = f"router ospf 1\n network 0.0.0.0 {network.hostmask} area 0.0.0.255"
    doc = parse("ios", native)
    process = doc[ROOT]["routing"]["ospfv2-process"][0]
    assert process == {
        "id": "1",
        "network-match": [{"prefix": f"0.0.0.0/{prefixlen}", "area": 255}],
    }
    assert parse("iosxe", translate("iosxe", doc)) == doc


@pytest.mark.parametrize(
    ("platform", "native"),
    [
        ("ios", "router ospf 0"),
        ("iosxe", "router ospf 65536"),
        ("ios", "router ospf 1\n network 192.0.2.0 0.0.1.1 area 0"),
        ("iosxe", "router ospf 1\n network 192.0.2.1 0.0.0.255 area 0"),
        ("iosxe", "router ospf 1\n network 192.0.2.0 0.0.0.255 area 4294967296"),
        ("iosxe", "router ospf 1\nrouter ospf 1 vrf RED"),
        ("iosxe", "router ospf 1 vrf RED\nrouter ospf 1"),
        ("iosxe", "router ospf 1 vrf RED\nrouter ospf 1 vrf BLUE"),
        ("iosxr", "router ospf A\n area 1\n  interface GigabitEthernet0/0/0/0\n   cost 0"),
        ("iosxr", "router ospf A\n area 1\n  interface GigabitEthernet0/0/0/0\n   cost 65536"),
        ("iosxr", "router ospf A\n area 1\n  interface GigabitEthernet0/0/0/0\n   network unknown"),
        ("nxos", "router ospf BLUE\n router-id 2001:db8::1"),
        ("nxos", "interface Ethernet1/1\n switchport\n ip router ospf BLUE area 0"),
        ("vyos", "set protocols ospf area 0 network 2001:db8::/64"),
        ("vyos", "set protocols ospf parameters router-id 2001:db8::1"),
    ],
)
def test_no_invented_ospf_scope(platform, native):
    with pytest.raises(ConfigError):
        parse(platform, native)


def test_conflicting_participation_semantics():
    eos = parse("eos", "interface Ethernet1\n ip ospf area 0")
    with pytest.raises(ConfigError):
        translate("nxos", eos)
    nx = parse("nxos", "interface Ethernet1/1\n ip router ospf 1 area 0")
    with pytest.raises(ConfigError):
        translate("eos", nx)


def test_area_keyed_merge_updates_only_target_interface():
    base = "router ospf A\n area 0\n  interface Gi0\n   cost 10\n  interface Gi1\n   cost 100\n area 1\n  interface Gi2\n   cost 30"
    delta = "router ospf A\n area 0.0.0.0\n  interface Gi1\n   cost 5"
    merged = merge(parse("iosxr", delta), parse("iosxr", base))
    assert merged == parse("iosxr", base.replace("cost 100", "cost 5"))
    assert parse("iosxr", translate("iosxr", merged)) == merged
