"""IOS XR DCI keeps regular and stitching route targets separate."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.render import normalized

FIXTURES = Path(__file__).parents[2] / "fixtures"


def fixture():
    rows = json.loads((FIXTURES / "research/iosxr.json").read_text())
    return next(row["native"] for row in rows if row["id"] == "iosxr-dci-evpn-stitching-rt")


def test_dci_stitching_route_targets_round_trip_fixture():
    source = fixture()
    data = parse("iosxr", source)
    config = data[ROOT]["network-instances"]["network-instance"][0]["config"]
    assert config["vpn-targets"]["target-set"] == [
        {"family": "ipv4", "direction": "import", "value": ["64512:170"]},
        {"family": "ipv4", "direction": "export", "value": ["64512:170"]},
    ]
    assert config["vpn-targets"]["stitching-target-set"] == [
        {"family": "ipv4", "direction": "import", "value": ["64512:171"]},
        {"family": "ipv4", "direction": "export", "value": ["64512:171"]},
    ]
    rendered = translate("iosxr", data)
    assert normalized(parse("iosxr", rendered)) == normalized(data)
    assert "64512:170\n   64512:171 stitching" in rendered


def test_independent_direction_and_address_family_stitching_scopes():
    source = """vrf DCI
 address-family ipv4 unicast
  import route-target
   64512:170
   64512:171 stitching
  !
  export route-target
   64512:170
  !
 !
 address-family ipv6 unicast
  import route-target
   64512:270
  !
  export route-target
   64512:271 stitching
  !
 !
!
"""
    data = parse("iosxr", source)
    rendered = translate("iosxr", data)
    assert normalized(parse("iosxr", rendered)) == normalized(data)
    assert "  export route-target\n   64512:271 stitching" in rendered


@pytest.mark.parametrize(
    "profile,source",
    [
        (
            "iosxr",
            "vrf X\n address-family ipv4 unicast\n  import route-target\n   64512:1 stitching\n   64512:1\n",
        ),
        (
            "iosxr",
            "vrf X\n address-family ipv4 unicast\n  import route-target\n   64512:1 stitching\n   64512:1 stitching\n",
        ),
        (
            "iosxr",
            "vrf X\n address-family ipv4 unicast\n  import route-target\n   64512:1\n   64512:1 stitching\n",
        ),
        (
            "iosxr",
            "vrf X\n address-family ipv4 unicast\n  import route-target\n   auto stitching\n",
        ),
        (
            "ios",
            "ip vrf X\n rd 64512:1\n route-target import 64512:2 stitching\n",
        ),
    ],
)
def test_stitching_is_rejected_when_ambiguous_invalid_or_out_of_profile(profile, source):
    with pytest.raises(ConfigError):
        parse(profile, source)


def test_xr_stitching_cannot_translate_to_another_profile():
    data = parse("iosxr", fixture())
    with pytest.raises(ConfigError):
        translate("nxos", data)


@pytest.mark.parametrize(
    "extra",
    [
        "   64512:2 unsupported\n",
        "   64512:2 stitching extra\n",
        "  import route-target\n   64512:3\n",
        "  export route-target\n",
    ],
)
@pytest.mark.parametrize("first", ["64512:1", "64512:2 stitching"])
def test_xr_never_drops_unrecognized_values_or_duplicate_empty_headers(first, extra):
    raw = "vrf DCI\n address-family ipv4 unicast\n  import route-target\n   " + first + "\n" + extra
    with pytest.raises(ConfigError):
        parse("iosxr", raw)


def test_stitched_only_and_pair_checker_boundaries():
    from opennv_rosetta.vpn_pair import check_vpn_pair

    text = "vrf DCI\n address-family ipv4 unicast\n  import route-target\n   64512:2 stitching\n"
    device = parse("iosxr", text)
    assert (
        "target-set"
        not in device[ROOT]["network-instances"]["network-instance"][0]["config"]["vpn-targets"]
    )
    assert parse("iosxr", translate("iosxr", device)) == device
    assert not check_vpn_pair(
        "iosxr", fixture(), "LAB-DCI", "iosxr", fixture(), "LAB-DCI"
    ).passed_pair_checks


@pytest.mark.parametrize("family", ["ipv4", "ipv6"])
@pytest.mark.parametrize(
    "values",
    [
        ("64512:1", "64512:2"),
        ("64512:1 stitching", "64512:2 stitching"),
        ("64512:1 stitching", "64512:2\n   64512:3 stitching"),
        ("64512:1\n   64512:4 stitching", "64512:2"),
    ],
)
def test_export_first_preserves_target_groups(family, values):
    native = (
        f"vrf EXTRANET\n address-family {family} unicast\n"
        f"  export route-target\n   {values[0]}\n"
        f"  import route-target\n   {values[1]}\n"
    )
    model = parse("iosxr", native)
    output = translate("iosxr", model)
    assert output.index("export route-target") < output.index("import route-target")
    assert parse("iosxr", output) == model
