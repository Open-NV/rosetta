import pytest

from opennv_rosetta.model import ROOT, ConfigError
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import translate


def native(platform, port):
    return (
        "vlan 100\n"
        + f"interface {port}\n switchport\n switchport mode access\n switchport access vlan 100\n!\n"
        + f"mac address-table static 0200.0000.0010 vlan 100 interface {port}\n"
    )


@pytest.mark.parametrize(
    "platform,port",
    [
        ("ios", "GigabitEthernet0/1"),
        ("iosxe", "GigabitEthernet1/0/1"),
        ("nxos", "Ethernet1/14"),
        ("eos", "Ethernet3"),
    ],
)
def test_static_unicast_fdb_roundtrip(platform, port):
    candidate = parse(platform, native(platform, port))
    entry = candidate[ROOT]["static-fdb"]["entry"][0]
    assert entry == {"vlan": 100, "mac-address": "0200.0000.0010", "interface": port}
    assert parse(platform, translate(platform, candidate)) == candidate


def test_eos_interface_spelling_normalizes_without_losing_native_target():
    text = native("eos", "Ethernet3").replace(
        "mac address-table static 0200.0000.0010 vlan 100 interface Ethernet3",
        "mac address-table static 0200.0000.0010 vlan 100 interface ethernet 3",
    )
    candidate = parse("eos", text)
    assert candidate[ROOT]["static-fdb"]["entry"][0]["interface"] == "Ethernet3"
    assert parse("eos", translate("eos", candidate)) == candidate


def test_trunk_entry_requires_explicit_vlan_membership():
    text = """vlan 100
interface Ethernet1
 switchport
 switchport mode trunk
 switchport trunk allowed vlan 100,110
!
mac address-table static 0200.0000.0010 vlan 100 interface Ethernet1
"""
    candidate = parse("iosxe", text)
    assert candidate[ROOT]["static-fdb"]["entry"][0]["vlan"] == 100


def test_missing_or_conflicting_dependencies_rejected():
    valid = native("iosxe", "GigabitEthernet1/0/1")
    for text in (
        "mac address-table static 0200.0000.0010 vlan 100 interface GigabitEthernet1/0/1\n",
        valid.replace("vlan 100\n", "", 1),
        valid.replace(" switchport access vlan 100\n", " switchport access vlan 101\n"),
        valid.replace(" switchport mode access\n", " switchport mode trunk\n"),
        valid.replace(" switchport mode access\n", "").replace(
            " switchport access vlan 100\n",
            " switchport access vlan 100\n switchport trunk allowed vlan 100\n",
        ),
        valid.replace(" switchport\n", " no switchport\n"),
        valid.replace(
            "switchport access vlan 100",
            "switchport access vlan 100\n ip address 192.0.2.1 255.255.255.0",
        ),
    ):
        with pytest.raises(ConfigError):
            parse("iosxe", text)


def test_multicast_broadcast_duplicate_and_mixed_destinations_rejected():
    for command in (
        "mac address-table static 0100.5e00.0001 vlan 100 interface GigabitEthernet1/0/1",
        "mac address-table static ffff.ffff.ffff vlan 100 interface GigabitEthernet1/0/1",
        "mac address-table static 0000.0000.0000 vlan 100 interface GigabitEthernet1/0/1",
        "mac address-table static 0200.0000.0010 vlan 100 drop interface GigabitEthernet1/0/1",
    ):
        text = (
            native("iosxe", "GigabitEthernet1/0/1").split("mac address-table static", 1)[0]
            + command
            + "\n"
        )
        with pytest.raises(ConfigError):
            parse("iosxe", text)
    duplicate = (
        native("ios", "GigabitEthernet0/1")
        + "mac address-table static 0200.0000.0010 vlan 100 interface GigabitEthernet0/1\n"
    )
    with pytest.raises(ConfigError):
        parse("ios", duplicate)


def test_cross_profile_translation_rejected():
    candidate = parse("ios", native("ios", "GigabitEthernet0/1"))
    with pytest.raises(ConfigError):
        translate("nxos", candidate)


def test_nexus_aggregate_is_distinct_from_an_individual_port():
    text = native("nxos", "port-channel20").replace(
        "vlan 100 interface port-channel20", "vlan 100 port-channel 20"
    )
    assert "vlan 100 port-channel 20" in translate("nxos", parse("nxos", text))
    with pytest.raises(ConfigError):
        parse("nxos", native("nxos", "port-channel20"))


@pytest.mark.parametrize("port", ["Vlan100", "Tunnel1", "Loopback100", "Ethernet1.123", "mgmt0"])
def test_non_switchport_identifiers(port):
    with pytest.raises(ConfigError):
        parse("eos", native("eos", port))


def test_partial_merge_cannot_redirect_a_static_entry():
    from opennv_rosetta.model import merge

    with pytest.raises(ConfigError):
        merge(parse("ios", native("ios", "Gi1/2")), parse("ios", native("ios", "Gi1/1")))


def test_same_mac_reusable_in_different_vlans():
    text = native("eos", "Ethernet3") + native("eos", "Ethernet4").replace("100", "110")
    model = parse("eos", text)
    assert len(model[ROOT]["static-fdb"]["entry"]) == 2
    assert parse("eos", translate("eos", model)) == model


@pytest.mark.parametrize("platform", ["ios", "iosxe", "nxos"])
def test_omitted_layer_is_specific_to_eos(platform):
    with pytest.raises(ConfigError):
        parse(platform, native(platform, "Ethernet1/1").replace(" switchport\n", ""))


def test_omitted_mode_is_never_a_routed_or_mismatched_fdb_port():
    original = (
        native("eos", "Ethernet3")
        .replace(" switchport\n", "")
        .replace(" switchport mode access\n", "")
    )
    for mutation in [
        " no switchport",
        " ip address 192.0.2.1/24",
        " switchport mode trunk",
        " channel-group 1 mode active",
    ]:
        with pytest.raises(ConfigError):
            parse("eos", original.replace(" switchport access", mutation + "\n switchport access"))
    with pytest.raises(ConfigError):
        parse("eos", original.replace("access vlan 100", "access vlan 200"))
