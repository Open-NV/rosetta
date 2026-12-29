import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import translate


def round_trip(native):
    candidate = parse("nxos", native)
    rendered = translate("nxos", candidate)
    assert parse("nxos", rendered) == candidate
    return candidate, rendered


def test_nxos_fcoe_vlan_to_vsan_mapping_round_trips_without_enablement():
    candidate, rendered = round_trip("vlan 1020\n fcoe vsan 20\n")
    vlan = candidate["opennv-rosetta:device"]["vlans"]["vlan"][0]
    assert vlan["config"]["nxos-fcoe-vsan"] == 20
    assert "vlan 1020\n fcoe vsan 20\n!" in rendered
    assert "feature fcoe" not in rendered


def test_nxos_fcoe_rejects_duplicate_mapping_and_shared_vsan():
    with pytest.raises(ConfigError):
        parse("nxos", "vlan 1020\n fcoe vsan 20\n fcoe vsan 20\n")
    with pytest.raises(ConfigError, match="cannot map to multiple VLANs"):
        parse("nxos", "vlan 1020\n fcoe vsan 20\nvlan 1021\n fcoe vsan 20\n")


@pytest.mark.parametrize(
    "native",
    [
        "vlan 1\n fcoe vsan 20\n",
        "vlan 1020\n fcoe vsan 0\n",
        "vlan 1020\n fcoe vsan 4094\n",
        "vlan 1020\n fcoe vsan 4095\n",
    ],
)
def test_nxos_fcoe_rejects_reserved_vlan_and_out_of_range_vsan(native):
    with pytest.raises(ConfigError):
        parse("nxos", native)


def test_nxos_fcoe_rejects_private_vlan_membership():
    candidate = parse("nxos", "vlan 1020\n fcoe vsan 20\n")
    device = candidate["opennv-rosetta:device"]
    device["private-vlan"] = {
        "profile": "nxos",
        "pvlan-domain": [
            {"primary-vlan": 100, "pvlan-secondary": [{"vlan-id": 1020, "kind": "isolated"}]}
        ],
    }
    with pytest.raises(ConfigError, match="cannot participate in a private VLAN"):
        translate("nxos", candidate)


def test_nxos_fabricpath_mode_round_trips_on_one_interface():
    native = (
        "interface Ethernet2/10\n switchport mode fabricpath\n"
        "interface Ethernet2/11\n switchport mode trunk\n"
    )
    candidate, rendered = round_trip(native)
    interfaces = {
        row["name"]: row["config"]
        for row in candidate["opennv-rosetta:device"]["interfaces"]["interface"]
    }
    assert interfaces["Ethernet2/10"]["nxos-fabricpath"] is True
    assert "nxos-fabricpath" not in interfaces["Ethernet2/11"]
    assert "interface Ethernet2/10\n switchport mode fabricpath\n!" in rendered
    assert "feature-set fabricpath" not in rendered


def test_nxos_fabricpath_rejects_routed_and_ordinary_switchport_conflicts():
    for native in (
        "interface Ethernet2/10\n no switchport\n switchport mode fabricpath\n",
        "interface Ethernet2/10\n switchport mode trunk\n switchport mode fabricpath\n",
        "interface Ethernet2/10\n switchport mode fabricpath\n switchport access vlan 120\n",
    ):
        with pytest.raises(ConfigError, match="conflicts"):
            parse("nxos", native)


def test_nxos_legacy_switching_extensions_cannot_translate_to_other_profiles():
    fcoe = parse("nxos", "vlan 1020\n fcoe vsan 20\n")
    fabricpath = parse("nxos", "interface Ethernet2/10\n switchport mode fabricpath\n")
    for candidate in (fcoe, fabricpath):
        with pytest.raises(ConfigError, match="require the NX-OS profile"):
            translate("iosxe", candidate)
