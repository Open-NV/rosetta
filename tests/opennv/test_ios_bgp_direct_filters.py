import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse
from opennv_rosetta.bgp_filter_check import check_filters

ROOT = Path(__file__).resolve().parents[2]
BASE = (ROOT / "lab/c8000v/bgp-direct-filters.cfg").read_text()


def test_iosxe_direct_lists_keep_independent_vrf_and_direction_scope():
    text = BASE.replace(
        "router bgp 64512\n",
        "vrf definition GREEN\n rd 64512:20\n address-family ipv4\n exit-address-family\n!\nrouter bgp 64512\n",
    )
    text = text.rsplit("!\n", 1)[0] + (
        " address-family ipv4 vrf GREEN\n"
        "  neighbor 192.0.2.22 remote-as 64515\n"
        "  neighbor 192.0.2.22 activate\n"
        "  neighbor 192.0.2.22 prefix-list DIRECT-GLOBAL-IN in\n"
        "  neighbor 192.0.2.22 prefix-list DIRECT-GLOBAL-OUT out\n"
        " exit-address-family\n!\n"
    )
    model = parse("iosxe", text)
    before = json.dumps(model, sort_keys=True)
    cases = [
        {
            "neighbor": "192.0.2.2",
            "direction": "import",
            "prefix": "203.0.113.0/24",
            "expect": "permit",
        },
        {
            "neighbor": "192.0.2.2",
            "direction": "export",
            "prefix": "198.51.100.0/24",
            "expect": "permit",
        },
        {
            "vrf": "BLUE",
            "neighbor": "2001:db8:ffff::2",
            "direction": "import",
            "prefix": "2001:db8:100::/48",
            "expect": "permit",
        },
        {
            "vrf": "BLUE",
            "neighbor": "2001:db8:ffff::2",
            "direction": "export",
            "prefix": "2001:db8:200::/48",
            "expect": "permit",
        },
        {
            "vrf": "GREEN",
            "neighbor": "192.0.2.22",
            "direction": "import",
            "prefix": "203.0.113.0/24",
            "expect": "permit",
        },
        {
            "vrf": "GREEN",
            "neighbor": "192.0.2.22",
            "direction": "export",
            "prefix": "198.51.100.0/24",
            "expect": "permit",
        },
    ]
    result = check_filters("iosxe", model, cases)
    assert result["passed"]
    assert json.dumps(model, sort_keys=True) == before


def test_ios_direct_list_implicit_deny_and_route_map_combination_fail_safely():
    model = parse("iosxe", BASE)
    device = model["opennv-rosetta:device"]
    peer = device["routing"]["bgp"]["afi-safi"][0]["peer"][0]
    cases = [
        {"neighbor": "192.0.2.2", "direction": "import", "prefix": "192.0.2.0/24", "expect": "deny"}
    ]
    assert check_filters("iosxe", model, cases)["routes"][0]["statement"] is None
    peer["config"]["route-map-in"] = "UNRELATED"
    with pytest.raises(ConfigError):
        check_filters("iosxe", model, cases)


def test_ios_direct_list_missing_name_fails_instead_of_skipping_policy():
    model = parse("iosxe", BASE)
    device = model["opennv-rosetta:device"]
    device["routing"]["bgp"]["afi-safi"][0]["peer"][0]["config"]["peer-controls"][
        "prefix-list-in"
    ] = "MISSING"
    case = {
        "neighbor": "192.0.2.2",
        "direction": "import",
        "prefix": "203.0.113.0/24",
        "expect": "permit",
    }
    with pytest.raises(ConfigError):
        check_filters("iosxe", model, [case])
