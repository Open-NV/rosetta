"""Standalone IOS XE address-only static NAT mappings scoped by inside VRF."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.references import check_references

NATIVE = """vrf definition BLUE
 rd 64512:1
!
vrf definition GREEN
 rd 64512:2
!
vrf definition RED
 rd 64512:3
!
ip nat inside source static 192.0.2.21 198.51.100.21 vrf BLUE
ip nat inside source static 192.0.2.21 198.51.100.22 vrf GREEN
"""


def test_address_only_static_nat_vrf_roundtrip_and_local_reuse():
    model = parse("iosxe", NATIVE)
    mappings = model[ROOT]["nat44"]["static-mapping"]
    assert [(row["local-address"], row["global-address"], row["vrf"]) for row in mappings] == [
        ("192.0.2.21", "198.51.100.21", "BLUE"),
        ("192.0.2.21", "198.51.100.22", "GREEN"),
    ]
    assert not check_references(model)
    rendered = translate("iosxe", model)
    assert parse("iosxe", rendered) == model
    assert check_device("iosxe", NATIVE, readback=rendered).comparison == "identical"


def test_structured_vrf_edit_and_drift_are_preserved():
    model = parse("iosxe", NATIVE)
    model[ROOT]["nat44"]["static-mapping"][0]["vrf"] = "RED"
    model[ROOT]["nat44"]["static-mapping"][0]["global-address"] = "198.51.100.23"
    rendered = translate("iosxe", model)
    assert "ip nat inside source static 192.0.2.21 198.51.100.23 vrf RED" in rendered
    assert parse("iosxe", rendered) == model
    assert check_device("iosxe", NATIVE, readback=rendered).comparison == "different"


def test_missing_static_mapping_vrf_is_reported_like_dynamic_nat():
    model = parse("iosxe", NATIVE.replace("vrf BLUE", "vrf MISSING", 1))
    assert {issue.code for issue in check_references(model)} == {"nat-vrf"}


def test_global_addresses_remain_unique_across_vrfs():
    with pytest.raises(ConfigError):
        parse("iosxe", NATIVE.replace("198.51.100.22", "198.51.100.21"))


@pytest.mark.parametrize(
    "profile,command",
    [
        ("ios", "ip nat inside source static 192.0.2.1 198.51.100.1 vrf BLUE"),
        ("iosxe_sdwan", "ip nat inside source static 192.0.2.1 198.51.100.1 vrf BLUE"),
        ("nxos", "ip nat inside source static 192.0.2.1 198.51.100.1 vrf BLUE"),
        ("iosxe", "ip nat inside source static tcp 192.0.2.1 80 198.51.100.1 80 vrf BLUE"),
        ("iosxe", "ip nat inside source static 192.0.2.1 198.51.100.1 vrf BLUE overload"),
        ("iosxe", "ip nat inside source static 192.0.2.1 198.51.100.1 vrf BLUE match-in-vrf"),
        ("iosxe", "ip nat inside source static 192.0.2.1 198.51.100.1 vrf BLUE vrf GREEN"),
    ],
)
def test_vrf_qualifier_is_rejected_outside_supported_form(profile, command):
    with pytest.raises(ConfigError):
        parse(profile, command)
