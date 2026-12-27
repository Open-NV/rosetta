"""Respect ordered-by user in both overlay and round-trip comparisons."""

import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate
from opennv_rosetta.model import ordered_lists
from opennv_rosetta.render import normalized


def vrfs(names):
    source = "router bgp 64512\n"
    for name in names:
        source += (
            f" address-family ipv4 vrf {name}\n"
            "  network 192.0.2.0 mask 255.255.255.0\n"
            " exit-address-family\n"
        )
    return parse("ios", source)


@pytest.mark.parametrize("attempt", ["BA", "CB", "CAB", "ACB"])
def test_merge_rejects_reorder_or_implicit_insertion(attempt):
    with pytest.raises(ConfigError, match="reorder"):
        merge(vrfs(attempt), vrfs("AB"))


@pytest.mark.parametrize("attempt", ["C", "AC", "ABC", "BC"])
def test_merge_retains_omitted_keys_and_appends_in_order(attempt):
    result = merge(vrfs(attempt), vrfs("AB"))
    assert result == vrfs("ABC")
    assert parse("ios", translate("ios", result)) == result


def test_round_trip_comparison_honors_schema_order():
    assert normalized(vrfs("AB")) != normalized(vrfs("BA"))
    assert {"vrf-afi-safi", "match", "rule", "prefix-entry"} <= ordered_lists()
    assert "neighbor" not in ordered_lists()
    for member, field in [("match", "kind"), ("rule", "sequence"), ("prefix-entry", "position")]:
        items = [{field: 1}, {field: 2}]
        assert normalized({member: items}) != normalized({member: items[::-1]})
    rows = [{"address": "192.0.2.1"}, {"address": "192.0.2.2"}]
    assert normalized({ROOT: {"neighbor": rows}}) == normalized({ROOT: {"neighbor": rows[::-1]}})


def test_member_leaf_list_keeps_its_order_without_becoming_vlan_members():
    members = ["64512:1", "64512:2"]
    assert normalized({"member": members}) == {"member": members}
    assert normalized({"member": members}) != normalized({"member": members[::-1]})
    vlans = [{"vlan-id": 10, "interface": "Ethernet4"}, {"vlan-id": 20, "interface": "Ethernet8"}]
    assert normalized({"member": vlans}) == normalized({"member": vlans[::-1]})
