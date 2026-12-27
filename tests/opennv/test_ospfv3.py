"""IPv6 OSPF dialect, hierarchy, alias and reference tests."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import (
    ROOT,
    ConfigError,
    merge,
    parse,
    parse_cli_addon,
    render_cli_addon,
    translate,
    validate,
)
from opennv_rosetta.render import normalized
from opennv_rosetta.vyos_paths import require_valid

EXAMPLES = [
    pytest.param(p.stem, c["native"], id=c["id"])
    for p in sorted((Path(__file__).parents[2] / "fixtures/research").glob("*.json"))
    for c in json.loads(p.read_text())
    if "ospfv3" in c["id"]
]
EDGE = "iosxe_sdwan"
ESP = " ospfv3 encryption ipsec spi 256 esp key-chain LAB-ENC authentication key-chain LAB-AUTH"
MODERN = """interface GigabitEthernet3
 vrf forwarding 25
 ipv6 address 2001:db8:25::1/64
 ospfv3 25 ipv6 area 0
!
router ospfv3 25
 router-id 192.0.2.9
"""
EOS = """ipv6 router ospf 10
 router-id 192.0.2.45
 area 45 stub
 passive-interface vlan 173
 area 45 range 2001:db8:45::/48
interface vlan 173
 ipv6 ospf 10 area 0.0.0.45
 ospfv3 cost 450
"""
NX = """feature ospfv3
router ospfv3 TEST
 router-id 198.51.100.7
 address-family ipv6 unicast
  area 0.0.0.25 stub
  area 0.0.0.25 range 2001:db8:25::/48 advertise
  redistribute static route-map LAB-OUT
interface ethernet 1/22
 no switchport
 ipv6 router ospfv3 TEST area 25
 ospfv3 cost 25
"""
XR = """router ospfv3 CORE
 router-id 192.0.2.12
 area 0.0.0.0
  interface TenGigE0/0/0/3
   cost 120
  !
 !
 area 1
  interface Bundle-Ether40
"""
VY = """set protocols ospfv3 interface eth3 cost 30
set protocols ospfv3 parameters router-id 192.0.2.193
set protocols ospfv3 interface eth3 area 0
set protocols ospfv3 area 0.0.0.15 range 2001:db8:15::/48 not-advertise
"""


def process(model):
    return model[ROOT]["routing"]["ospfv3-process"][0]


def link(model):
    return model[ROOT]["interfaces"]["interface"][0]["config"]["ospfv3"]


@pytest.mark.parametrize("profile,text", EXAMPLES)
def test_ospfv3_reference_examples(profile, text):
    data = parse(profile, text)
    native = translate(profile, data)
    assert normalized(parse(profile, native)) == normalized(data)
    if profile == "vyos":
        require_valid(native)
    if profile == EDGE:
        assert parse_cli_addon(render_cli_addon(data)) == data


@pytest.mark.parametrize(
    "profile,text",
    [
        (EDGE, MODERN),
        ("iosxe", MODERN),
        ("eos", EOS),
        ("nxos", NX + ESP + "\n"),
        ("iosxr", XR),
        ("vyos", VY),
    ],
)
def test_full_profiles_retain_scope_and_reject_dialect_changes(profile, text):
    data = parse(profile, text)
    assert process(data)["profile"] == profile
    assert parse(profile, translate(profile, data)) == data
    if profile == "vyos":
        require_valid(text)
        require_valid(translate(profile, data))
    if profile == EDGE:
        addon = render_cli_addon(data)
        assert addon.splitlines().count("exit") == 2
        assert parse_cli_addon(addon) == data
    with pytest.raises(ConfigError):
        translate("ios", data)


def test_process_and_link_are_not_interchangeable():
    model = parse("nxos", NX + ESP)
    assert process(model)["ipv6-unicast"] is True
    assert process(model)["static-route-map"] == "LAB-OUT"
    assert process(model)["ospfv3-range"] == [
        {"area": 25, "prefix": "2001:db8:25::/48", "advertise": True}
    ]
    assert link(model) == {
        "profile": "nxos",
        "area": 25,
        "process": "TEST",
        "cost": 25,
        "ipsec-esp": {
            "spi": 256,
            "encryption-chain": "LAB-ENC",
            "authentication-chain": "LAB-AUTH",
        },
    }
    assert model[ROOT]["interfaces"]["interface"][0]["name"] == "Ethernet1/22"
    assert model[ROOT]["system"]["config"]["nxos-feature"] == ["ospfv3"]
    del process(model)["ipv6-unicast"]
    with pytest.raises(ConfigError):
        validate(model)


def test_legacy_and_explicit_ipv6_dialects_are_distinct():
    for profile in ("ios", "iosxe"):
        classic = parse(
            profile,
            "ipv6 router ospf 25\n router-id 192.0.2.9\ninterface GigabitEthernet3\n ipv6 ospf 25 area 0\n",
        )
        assert process(classic)["syntax"] == "ipv6-router"
        assert "explicit-ipv6" not in link(classic)
    modern = parse("iosxe", MODERN)
    assert process(modern)["syntax"] == "router-ospfv3"
    assert link(modern)["explicit-ipv6"] is True
    with pytest.raises(ConfigError):
        merge(modern, classic)


def test_keyed_updates_preserve_other_area_and_address_family_data():
    data = parse("iosxr", XR)
    edit = parse("iosxr", "router ospfv3 CORE\n area 0\n  interface TenGigE0/0/0/3\n   cost 32768")
    updated = merge(edit, data)
    assert process(updated)["area"] == [
        {"id": 0, "area-interface": [{"name": "TenGigE0/0/0/3", "cost": 32768}]},
        {"id": 1, "area-interface": [{"name": "Bundle-Ether40"}]},
    ]
    assert parse("iosxr", translate("iosxr", updated)) == updated
    assert process(data)["area"][0]["area-interface"][0]["cost"] == 120
    eos = parse("eos", EOS)
    assert process(eos)["passive-interface"] == [{"name": "Vlan173", "passive": True}]
    assert link(eos)["area"] == 45
    assert link(eos)["process"] == "10"


@pytest.mark.parametrize(
    "profile,text",
    [
        ("ios", "ipv6 router ospf 0"),
        ("ios", "ipv6 router ospf 65536"),
        ("ios", "ipv6 router ospf 9\n router-id 2001:db8::1"),
        ("ios", "ipv6 router ospf 9\n router-id 192.0.2.1\n router-id 192.0.2.2"),
        ("ios", "interface Ethernet0\n ipv6 ospf 2 area 4294967296"),
        ("ios", "interface Ethernet0\n ipv6 ospf 2 area 0.0.0.256"),
        ("ios", "interface Ethernet0\n ipv6 ospf 2 area 0\n ipv6 ospf 2 area 1"),
        ("iosxe", MODERN.replace("router ospfv3", "ipv6 router ospf")),
        (EDGE, "ipv6 router ospf 1"),
        (EDGE, MODERN.replace("25 ipv6 area", "25 ipv4 area")),
        (EDGE, MODERN.replace("ospfv3 25 ipv6 area", "ipv6 ospf 25 area")),
        ("nxos", "router ospfv3 A\n area 1 stub"),
        ("nxos", NX.replace("unicast", "multicast")),
        ("nxos", NX.replace("2001:db8:25::/48", "2001:db8:25::1/48")),
        ("nxos", NX.replace("2001:db8:25::/48", "192.0.2.0/24")),
        ("nxos", NX.replace("cost 25", "cost 65536")),
        ("nxos", NX + ESP.replace("256", "255")),
        ("nxos", NX + ESP.replace("256", "4294967296")),
        ("nxos", NX + ESP.replace("key-chain LAB-ENC", "aes 128 0 INVALID")),
        ("nxos", NX + ESP.replace(" authentication key-chain LAB-AUTH", "")),
        ("nxos", "interface ethernet 1/1\n switchport mode trunk\n ipv6 router ospfv3 A area 1"),
        ("eos", EOS.replace("45 stub", "0 stub")),
        ("eos", EOS.replace("vlan 173", "vlan 4095")),
        ("eos", EOS + " ospfv3 cost 8"),
        ("eos", EOS + ESP),
        ("iosxr", XR.replace("Bundle-Ether40", "TenGigE0/0/0/3")),
        ("iosxr", "router ospfv3 LAB\n interface TenGigE0/1/0/0"),
        ("iosxr", "router ospfv3 LAB\n area 0\n  interface Bundle-Ether22\n   cost 0"),
        ("vyos", VY.replace("cost 30", "ipv6 cost 30")),
        ("vyos", VY.replace("cost 30", "cost 999999")),
        ("vyos", VY.replace("2001:db8:15::/48", "203.0.113.0/24")),
        ("vyos", VY + "set protocols ospfv3 interface eth3 area 7"),
    ],
)
def test_invalid_modes_and_missing_dependencies_are_rejected(profile, text):
    with pytest.raises(ConfigError):
        parse(profile, text)
