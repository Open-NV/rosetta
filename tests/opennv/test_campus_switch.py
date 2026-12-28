import pytest

from opennv_rosetta import ConfigError, parse, translate


@pytest.mark.parametrize("profile", ["ios", "iosxe", "nxos"])
def test_vtp_mst_region_round_trip(profile):
    native = (
        ("feature vtp\n" if profile == "nxos" else "")
        + "vtp mode transparent\nvtp domain CAMPUS\n"
        + ("vtp version 3\n" if profile != "nxos" else "")
        + "spanning-tree mode mst\nspanning-tree mst configuration\n"
        " name EDGE-A\n revision 21\n instance 1 vlan 10-19,30\n exit\n"
        "spanning-tree mst 1 priority 8192\n"
    )
    candidate = parse(profile, native)
    result = translate(profile, candidate)
    assert parse(profile, result) == candidate
    data = candidate["opennv-rosetta:device"]["system"]["config"]["campus-switching"]
    assert data["mst-revision"] == 21
    assert data["mst-vlan-map"] == [{"instance": 1, "vlans": list(range(10, 20)) + [30]}]


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_fixed_and_dynamic_dtps_round_trip(profile):
    native = (
        "interface GigabitEthernet1/0/1\n switchport mode dynamic auto\n"
        "interface GigabitEthernet1/0/2\n switchport mode trunk\n switchport nonegotiate\n"
    )
    candidate = parse(profile, native)
    assert parse(profile, translate(profile, candidate)) == candidate


@pytest.mark.parametrize(
    "source",
    [
        "vtp version 2\n",
        "spanning-tree mst configuration\n",
        "spanning-tree mst configuration\n instance 1 vlan 10-11\n instance 2 vlan 11-12\n exit\n",
        "spanning-tree mst configuration\n name LAB\n revision 65536\n exit\n",
        "interface GigabitEthernet1/0/1\n switchport nonegotiate\n",
        "interface GigabitEthernet1/0/1\n switchport mode dynamic auto\n switchport nonegotiate\n",
    ],
)
def test_rejects_incomplete_overlapping_or_conflicting_settings(source):
    with pytest.raises(ConfigError):
        parse("ios", source)


def test_nxos_rejects_ios_dtp_and_vtp_version_spellings():
    for source in (
        "feature vtp\nvtp mode transparent\nvtp version 3\n",
        "interface Ethernet1/1\n switchport mode dynamic auto\n",
        "interface Ethernet1/1\n switchport mode trunk\n switchport nonegotiate\n",
    ):
        with pytest.raises(ConfigError):
            parse("nxos", source)


@pytest.mark.parametrize("profile", ["ios", "iosxe", "nxos"])
def test_region_alone_does_not_enable_stp_or_change_existing_schema(profile):
    mode = "spanning-tree mode mst\n"
    assert parse(profile, mode)["opennv-rosetta:device"]["system"]["config"] == {
        "spanning-tree-mode": "mst"
    }
    model = parse(
        profile, "spanning-tree mst configuration\n name CAMPUS\n instance 1 vlan 100,200\n exit\n"
    )
    assert mode not in translate(profile, model)


@pytest.mark.parametrize(
    "native",
    [
        "interface GigabitEthernet1/0/1\n vtp mode transparent",
        "interface Vlan10\n switchport mode dynamic auto",
        "interface GigabitEthernet1/0/1\n no switchport\n switchport mode dynamic auto",
        "spanning-tree mst configuration\n name CAMPUS\n exit\nrevision 10",
        "spanning-tree mst configuration\n name CAMPUS\n instance 1 vlan 2-10\n instance 1 vlan 11",
        "spanning-tree mst configuration\n name CAMPUS\n instance 1 vlan 2-10\n instance 2 vlan 10",
        "spanning-tree mst configuration\n name CAMPUS\n instance 1 vlan 2-10\n instance 1 vlan 2-10",
        "spanning-tree mst 1 priority 4097",
        "spanning-tree mst 1 priority 4096\nspanning-tree mst 1 priority 4096",
    ],
)
def test_campus_settings_reject_ambiguous_parents_and_maps(native):
    with pytest.raises(ConfigError):
        parse("iosxe", native)
