"""VyOS bridge aging and VPP MAC capacity projection coverage."""

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.model import ROOT, validate
from opennv_rosetta.vyos_paths import require_valid

BRIDGE = "set interfaces bridge br50 aging 600"
VPP = "set vpp settings resource-allocation mac-limit 65536"


@pytest.mark.parametrize("value", ["0", "10", "300", "1000000"])
def test_bridge_aging_public_round_trip(value):
    native = f"set interfaces bridge br50 aging {value}"
    require_valid(native)
    candidate = parse("vyos", native)
    row = candidate[ROOT]["interfaces"]["interface"][0]
    assert row["name"] == "br50"
    assert row["config"]["vyos-bridge"]["aging"] == int(value)
    assert parse("vyos", translate("vyos", candidate)) == candidate


@pytest.mark.parametrize("value", ["1", "9", "1000001", "-1", "00", "10000000"])
def test_invalid_bridge_aging_is_rejected(value):
    with pytest.raises(ConfigError):
        parse("vyos", f"set interfaces bridge br50 aging {value}")


def test_bridge_aging_is_scoped_to_its_bridge_and_detects_drift():
    native = BRIDGE + "\n" + VPP
    candidate = parse("vyos", native)[ROOT]
    bridge = candidate["interfaces"]["interface"][0]["config"]["vyos-bridge"]
    assert bridge == {"aging": 600}
    assert candidate["vyos-vpp"] == {"profile": "vyos", "mac-limit": 65536}
    assert check_device("vyos", native, readback=native).comparison == "identical"
    changed = native.replace("aging 600", "aging 601")
    assert check_device("vyos", native, readback=changed).comparison == "different"


@pytest.mark.parametrize("value", ["1", "2", "65536", "4294967295"])
def test_vpp_mac_limit_public_round_trip(value):
    native = f"set vpp settings resource-allocation mac-limit {value}"
    require_valid(native)
    candidate = parse("vyos", native)
    assert candidate[ROOT]["vyos-vpp"] == {"profile": "vyos", "mac-limit": int(value)}
    rendered = translate("vyos", candidate)
    assert native in rendered.splitlines()
    assert parse("vyos", rendered) == candidate


@pytest.mark.parametrize("value", ["0", "4294967296", "-1", "00", "42949672950"])
def test_invalid_vpp_mac_limit_is_rejected(value):
    with pytest.raises(ConfigError):
        parse("vyos", f"set vpp settings resource-allocation mac-limit {value}")


def test_vpp_limit_is_global_vpp_capacity_and_detects_drift():
    native = VPP
    changed = native.replace("65536", "65537")
    assert check_device("vyos", native, readback=native).comparison == "identical"
    assert check_device("vyos", native, readback=changed).comparison == "different"
    with pytest.raises(ConfigError):
        translate("iosxe", parse("vyos", native))


@pytest.mark.parametrize(
    "candidate",
    [
        {"profile": "vyos", "mac-limit": True},
        {"profile": "vyos", "mac-limit": 0},
        {"profile": "vyos", "mac-limit": 4294967296},
        {"profile": "iosxe", "mac-limit": 1},
        {"profile": "vyos", "mac-limit": 1, "unexpected": True},
    ],
)
def test_invalid_vpp_candidate_data_is_rejected(candidate):
    with pytest.raises(ConfigError):
        validate({ROOT: {"vyos-vpp": candidate}})


def test_bridge_and_vpp_values_do_not_alias_each_other():
    native = BRIDGE + "\n" + VPP
    rendered = translate("vyos", parse("vyos", native))
    assert BRIDGE in rendered.splitlines()
    assert VPP in rendered.splitlines()
