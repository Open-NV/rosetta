"""IOS XE Add-Path best-N selection is address-family scoped, including IPv6."""

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.model import ROOT
from opennv_rosetta.references import check_references

BASE = """ip prefix-list LAB-IN seq 10 permit 198.51.100.0/24
route-map LAB-IN permit 10
 match ip address prefix-list LAB-IN
router ospf 120
 router-id 192.0.2.120
router bgp 64512
 bgp router-id 192.0.2.1
 neighbor 192.0.2.2 remote-as 64512
 neighbor 2001:db8:100::2 remote-as 64512
 address-family ipv4 unicast
  neighbor 192.0.2.2 activate
  neighbor 192.0.2.2 route-reflector-client
  bgp additional-paths select best 2
  redistribute ospf 120 route-map LAB-IN
 exit-address-family
 address-family ipv6 unicast
  neighbor 2001:db8:100::2 activate
  neighbor 2001:db8:100::2 route-reflector-client
{ipv6-paths} exit-address-family
"""


def candidate(ipv6_paths="  bgp additional-paths select best 3\n"):
    return BASE.replace("{ipv6-paths}", ipv6_paths)


def af(model, name):
    return next(row for row in model[ROOT]["routing"]["bgp"]["afi-safi"] if row["name"] == name)


def test_iosxe_ipv6_addpath_best_three_is_typed_and_roundtrips():
    native = candidate()
    model = parse("iosxe", native)
    assert af(model, "ipv6-unicast")["path-selection"] == {
        "profile": "iosxe",
        "select-best": 3,
    }
    rendered = translate("iosxe", model)
    assert " address-family ipv6\n  bgp additional-paths select best 3\n" in rendered
    assert parse("iosxe", rendered) == model


def test_combined_ipv4_export_and_ipv6_addpath_are_independent_controls():
    model = parse("iosxe", candidate())
    model[ROOT]["routing"]["bgp"]
    ipv4 = af(model, "ipv4-unicast")
    ipv6 = af(model, "ipv6-unicast")
    assert ipv4["path-selection"] == {"profile": "iosxe", "select-best": 2}
    assert ipv4["redistribute-ospf"] == [{"process-id": 120, "route-map": "LAB-IN"}]
    assert ipv6["path-selection"] == {"profile": "iosxe", "select-best": 3}
    assert not check_references(model)
    assert parse("iosxe", translate("iosxe", model)) == model

    without_export = parse(
        "iosxe", candidate().replace("  redistribute ospf 120 route-map LAB-IN\n", "")
    )
    assert "redistribute-ospf" not in af(without_export, "ipv4-unicast")
    assert af(without_export, "ipv4-unicast")["path-selection"] == {
        "profile": "iosxe",
        "select-best": 2,
    }
    assert af(without_export, "ipv6-unicast")["path-selection"] == {
        "profile": "iosxe",
        "select-best": 3,
    }
    assert parse("iosxe", translate("iosxe", without_export)) == without_export


def test_ipv6_addpath_absence_does_not_remove_ospf_export():
    model = parse("iosxe", candidate(ipv6_paths=""))
    assert af(model, "ipv6-unicast").get("path-selection") is None
    assert af(model, "ipv4-unicast")["redistribute-ospf"] == [
        {"process-id": 120, "route-map": "LAB-IN"}
    ]
    assert parse("iosxe", translate("iosxe", model)) == model


@pytest.mark.parametrize(
    "line",
    [
        "  bgp additional-paths select best 1\n",
        "  bgp additional-paths select best 4\n",
        "  bgp additional-paths select best 2\n  bgp additional-paths select best 3\n",
    ],
)
def test_ipv6_addpath_rejects_out_of_range_or_duplicate_selection(line):
    with pytest.raises(ConfigError):
        parse("iosxe", candidate(ipv6_paths=line))


def test_ipv6_addpath_selection_remains_rejected_at_process_scope():
    with pytest.raises(ConfigError):
        parse("iosxe", "router bgp 64512\n bgp additional-paths select best 3\n")
