"""Native edit sequences must never imply an unknown starting membership."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.switching import SWITCHES, compact, expand


@pytest.mark.parametrize("platform", sorted(SWITCHES))
@pytest.mark.parametrize(
    "expression",
    [
        "add 2",
        "remove 10-11",
        "0",
        "4095",
        "2-1",
        "21,",
        "all,2",
        "1-20,18",
        "01",
        "all\n switchport trunk allowed vlan 120",
        "except all",
        "none\n switchport trunk allowed vlan add none",
    ],
)
def test_invalid_membership(platform, expression):
    with pytest.raises(ConfigError):
        parse(platform, "interface Ethernet1\n switchport trunk allowed vlan " + expression)


@pytest.mark.parametrize(
    "command",
    [
        "switchport mode access\n switchport trunk native vlan 120",
        "no switchport\n switchport trunk allowed vlan 10",
        "channel-group 0 mode active",
        "channel-group 1 mode auto",
        "switchport trunk native vlan 4095",
        "switchport access vlan 42\n switchport trunk allowed vlan 42",
    ],
)
def test_incompatible_switch_settings(command):
    with pytest.raises(ConfigError):
        parse("nxos", "interface Ethernet1/4\n " + command)


def test_platform_specific_activation():
    data = parse("nxos", "feature lacp\nfeature interface-vlan")
    assert data[ROOT]["system"]["config"]["nxos-feature"] == ["lacp", "interface-vlan"]
    with pytest.raises(ConfigError):
        parse("nxos", "feature mystery")
    with pytest.raises(ConfigError):
        translate("eos", data)


def test_long_vlan_list_splits_on_range_boundary():
    members = set(range(1, 4095, 2))
    original = parse(
        "iosxe", "interface Gi1/0/1\n switchport trunk allowed vlan " + compact(members)
    )
    for platform in SWITCHES:
        output = translate(platform, original)
        assert " allowed vlan add " in output
        assert all(len(line) <= 181 for line in output.splitlines())
        assert parse(platform, output) == original


@settings(max_examples=60, deadline=None)
@given(st.sets(st.integers(1, 4094), max_size=250))
def test_vlan_normalization(values):
    canonical = compact(values)
    assert expand(canonical) == values
    assert compact(expand(canonical)) == canonical
