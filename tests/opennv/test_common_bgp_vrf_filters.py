"""BGP route probes stay inside the requested network instance."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse
from opennv_rosetta.bgp_filter_check import check_filters
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[2]
NATIVE = (BASE / "examples/nxos-bgp-vrf.cfg").read_text()
RED_IMPORT, BLUE_IMPORT, RED_EXPORT, BLUE_EXPORT = json.loads(
    (BASE / "examples/nxos-bgp-vrf-routes.json").read_text()
)


def named_vrf_model():
    model = parse("nxos", NATIVE)
    data = to_openconfig(model, platform="nxos")
    imported = from_openconfig(data, platform="nxos")
    assert imported == model
    return imported


def test_same_peer_and_prefix_use_vrf_specific_import_and_export_policy():
    result = check_filters(
        "nxos", named_vrf_model(), [RED_IMPORT, BLUE_IMPORT, RED_EXPORT, BLUE_EXPORT]
    )
    assert result["passed"]
    assert [row["actual"] for row in result["routes"]] == [
        "permit",
        "deny",
        "permit",
        "deny",
    ]
    assert [row["vrf"] for row in result["routes"]] == ["RED", "BLUE", "RED", "BLUE"]


def test_omitted_vrf_selects_default_and_unknown_vrf_does_not_fall_back():
    model = named_vrf_model()
    default_case = {key: value for key, value in RED_IMPORT.items() if key != "vrf"}
    with pytest.raises(ConfigError, match="Missing filters"):
        check_filters("nxos", model, [default_case])
    with pytest.raises(ConfigError, match="Missing filters"):
        check_filters("nxos", model, [{**RED_IMPORT, "vrf": "GREEN"}])


def test_valid_wrong_vrf_returns_its_own_opposite_policy_result():
    result = check_filters("nxos", named_vrf_model(), [{**RED_IMPORT, "vrf": "BLUE"}])
    assert not result["passed"]
    assert result["routes"][0]["actual"] == "deny"
    assert result["routes"][0]["vrf"] == "BLUE"


def test_duplicate_is_scoped_to_vrf_but_same_prefix_in_another_vrf_is_valid():
    model = named_vrf_model()
    result = check_filters("nxos", model, [RED_IMPORT, BLUE_IMPORT])
    assert result["passed"]
    with pytest.raises(ConfigError, match="unique canonical"):
        check_filters("nxos", model, [RED_IMPORT, RED_IMPORT])


@pytest.mark.parametrize("value", [None, "", " RED", "RED ", 12])
def test_vrf_probe_must_be_a_nonempty_exact_string(value):
    with pytest.raises(ConfigError, match="VRF name"):
        check_filters("nxos", named_vrf_model(), [{**RED_IMPORT, "vrf": value}])


def test_vrf_networks_are_reported_separately_without_modifying_the_input():
    native = NATIVE.replace(
        "  address-family ipv4 unicast\n  neighbor",
        "  address-family ipv4 unicast\n   network 203.0.113.0/24\n  neighbor",
    )
    model = parse("nxos", native)
    original = deepcopy(model)
    result = check_filters("nxos", model, [RED_IMPORT, BLUE_IMPORT])
    assert result["passed"] and result["network-statements-not-evaluated"] == 2
    assert original == model
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="nxos")
