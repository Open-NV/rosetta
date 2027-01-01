"""Keep NX-OS DHCPv6 source selection independent of destination and egress."""

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate, validate
from opennv_rosetta.references import check_references

GLOBAL = "ipv6 dhcp relay source-interface loopback 2\n"
PORT = "interface Ethernet2/3\n"
OVERRIDE = " ipv6 dhcp relay source-interface Loopback3\n"
SERVER = " ipv6 dhcp relay address 2001:db8::53 interface Ethernet 2/4\n"


def test_unattached_default_preserves_missing_prerequisites():
    tree = parse("nxos", GLOBAL)
    assert tree[ROOT] == {"dhcpv6": {"nxos-source-interface": "Loopback2"}}
    assert translate("nxos", tree) == GLOBAL
    assert {issue.code for issue in check_references(tree)} == {
        "dhcpv6-global-source-interface",
        "dhcpv6-source-feature",
    }
    with pytest.raises(ConfigError):
        translate("iosxe", tree)


@pytest.mark.parametrize("commands", [OVERRIDE + SERVER, SERVER + OVERRIDE])
def test_local_source_overrides_default_without_changing_egress(commands):
    tree = parse(
        "nxos",
        "feature dhcp\n" + GLOBAL + "interface loopback2\n ipv6 address 2001:db8:2::1/128\n"
        "interface Loopback3\n ipv6 address 2001:db8:3::1/128\n"
        "interface Ethernet2/4\n no switchport\n"
        + PORT
        + commands
        + "interface Ethernet2/5\n ipv6 dhcp relay address 2001:db8::54\n",
    )
    config = tree[ROOT]["dhcpv6"]
    assert config["nxos-source-interface"] == "Loopback2"
    assert config["relay"][0]["source-interface"] == "Loopback3"
    assert config["relay"][0]["outgoing-interface"] == "Ethernet2/4"
    assert "source-interface" not in config["relay"][1]
    assert not check_references(tree)
    rendered = translate("nxos", tree)
    assert (
        rendered.index("feature dhcp")
        < rendered.index(GLOBAL)
        < rendered.index("interface loopback")
    )
    assert parse("nxos", rendered) == tree
    tree[ROOT]["system"]["config"]["nxos-feature"] = []
    with pytest.raises(ConfigError):
        validate(tree)


@pytest.mark.parametrize(
    "name,expected",
    [
        ("Ethernet 1/2", "Ethernet1/2"),
        ("loopback 0", "Loopback0"),
        ("LOOPBACK1023", "Loopback1023"),
        ("port-channel 20", "port-channel20"),
        ("Vlan 120", "Vlan120"),
    ],
)
def test_independent_override_needs_source_reference(name, expected):
    tree = parse(
        "nxos",
        "feature dhcp\n"
        + PORT
        + OVERRIDE.replace("Loopback3", name)
        + " ipv6 dhcp relay address 2001:db8::53\n",
    )
    assert {issue.code for issue in check_references(tree)} == {"dhcpv6-source-interface"}
    assert tree[ROOT]["dhcpv6"]["relay"][0]["source-interface"] == expected
    assert parse("nxos", translate("nxos", tree)) == tree


@pytest.mark.parametrize(
    "native",
    [
        GLOBAL + GLOBAL,
        GLOBAL.replace("loopback 2", "loopback 1024"),
        GLOBAL.replace("loopback 2", "vlan 4095"),
        GLOBAL.replace("loopback 2", "loopback 1/2"),
        GLOBAL.replace("loopback 2", "ethernet 1/0"),
        "feature dhcp\n" + PORT + OVERRIDE,
        "feature dhcp\n" + PORT + OVERRIDE + OVERRIDE + SERVER,
        GLOBAL + PORT + SERVER,
        "feature dhcp\n" + PORT + OVERRIDE + SERVER.replace("relay address", "relay destination"),
    ],
)
def test_reject_invalid_sources_and_incomplete_active_relay(native):
    with pytest.raises(ConfigError):
        parse("nxos", native)


def test_no_foreign_or_injected_source_interface():
    tree = parse("ios", "interface GigabitEthernet1\n ipv6 dhcp relay destination 2001:db8::1\n")
    tree[ROOT]["dhcpv6"]["relay"][0]["source-interface"] = "Loopback2"
    with pytest.raises(ConfigError):
        validate(tree)
    tree = parse("nxos", GLOBAL)
    for invalid in (None, [], "Loopback2\nfeature ospf", "loopback2", 2):
        tree[ROOT]["dhcpv6"]["nxos-source-interface"] = invalid
        with pytest.raises(ConfigError):
            translate("nxos", tree)
