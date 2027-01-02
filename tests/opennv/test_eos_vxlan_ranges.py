"""EOS compact VLAN lists for static per-VLAN VXLAN flood lists."""

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.render import normalized

HEADER = "interface Vxlan1\n vxlan source-interface Loopback0\n"


def test_compact_flood_vlan_list_expands_and_round_trips_through_public_api():
    source = (
        HEADER
        + " vxlan vlan 120 vni 10120\n"
        + " vxlan vlan 121 vni 10121\n"
        + " vxlan vlan 130 vni 10130\n"
        + " vxlan vlan 120-121,130 flood vtep 192.0.2.23 192.0.2.24\n"
    )
    model = parse("eos", source)
    vxlan = model[ROOT]["eos-vxlan"]["vxlan-interface"][0]
    assert vxlan["vlan-flood"] == [
        {"vlan": 120, "vtep": ["192.0.2.23", "192.0.2.24"]},
        {"vlan": 121, "vtep": ["192.0.2.23", "192.0.2.24"]},
        {"vlan": 130, "vtep": ["192.0.2.23", "192.0.2.24"]},
    ]
    rendered = translate("eos", model)
    assert "vxlan vlan 120 flood vtep 192.0.2.23 192.0.2.24" in rendered
    assert "vxlan vlan 121 flood vtep 192.0.2.23 192.0.2.24" in rendered
    assert "vxlan vlan 130 flood vtep 192.0.2.23 192.0.2.24" in rendered
    assert normalized(parse("eos", rendered)) == normalized(model)


@pytest.mark.parametrize(
    "statement",
    [
        "vxlan vlan 120,120 flood vtep 192.0.2.23",
        "vxlan vlan 120-121,121 flood vtep 192.0.2.23",
        "vxlan vlan 121-120 flood vtep 192.0.2.23",
        "vxlan vlan 0-2 flood vtep 192.0.2.23",
        "vxlan vlan 4094-4095 flood vtep 192.0.2.23",
        "vxlan vlan 120,,121 flood vtep 192.0.2.23",
        "vxlan vlan 120- flood vtep 192.0.2.23",
    ],
)
def test_invalid_vlan_lists_are_rejected(statement):
    with pytest.raises(ConfigError):
        parse("eos", HEADER + f" {statement}\n")


def test_vlan_to_vni_range_is_not_treated_as_documented_eos_syntax():
    with pytest.raises(ConfigError):
        parse("eos", HEADER + " vxlan vlan 120-121 vni 10120\n")
