"""Managed IOS XE SD-WAN route-targets stay scoped to the qualified VRF form."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate

ROOT_PATH = Path(__file__).resolve().parents[2]
CASES = ROOT_PATH / "fixtures/research/iosxe_sdwan.json"


def source_case():
    rows = json.loads(CASES.read_text())
    return next(row for row in rows if row["id"] == "iosxe-sdwan-l3vpn-vrf-route-targets")


def test_managed_l3vpn_vrf_targets_parse_render_and_review():
    source = source_case()["native"]
    model = parse("iosxe_sdwan", source)
    config = model[ROOT]["network-instances"]["network-instance"][0]["config"]
    assert config["route-distinguisher"] == "64512:71"
    assert config["address-family"] == ["ipv4"]
    assert config["vpn-targets"] == {
        "profile": "iosxe_sdwan",
        "target-set": [
            {"family": "ipv4", "direction": "export", "value": ["64512:71"]},
            {"family": "ipv4", "direction": "import", "value": ["64512:72"]},
        ],
    }
    rendered = translate("iosxe_sdwan", model)
    assert parse("iosxe_sdwan", rendered) == model
    checked = check_device("iosxe_sdwan", source, readback=rendered)
    assert checked.candidate.round_trip and not checked.passed_offline_checks
    assert (
        "sdwan-l3vpn-manager-preview-and-route-exchange-review-required" in checked.candidate.issues
    )


@pytest.mark.parametrize(
    "source",
    [
        "vrf definition 71\n rd 1:1\n route-target import 1:2\n",
        "vrf definition 71\n rd 1:1\n address-family ipv6\n  route-target import 1:2\n exit-address-family\n",
        "vrf definition 71\n rd 1:1\n address-family ipv4\n  route-target both 1:2\n exit-address-family\n",
        "vrf definition 71\n rd 1:1\n address-family ipv4\n  route-target import 1:2\n  route-target import 1:2\n exit-address-family\n",
    ],
)
def test_unsupported_or_ambiguous_managed_route_target_shapes_fail_closed(source):
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", source)


def test_managed_vrf_targets_cannot_render_as_another_profile():
    model = parse("iosxe_sdwan", source_case()["native"])
    with pytest.raises(ConfigError):
        translate("iosxe", model)


def test_managed_rd_only_vrf_roundtrips_and_keeps_profile_identity():
    source = "vrf definition 62\n rd 64512:62\n address-family ipv4\n exit-address-family\n"
    model = parse("iosxe_sdwan", source)
    cfg = model[ROOT]["network-instances"]["network-instance"][0]["config"]
    assert cfg["iosxe-sdwan-vrf"] is True
    assert cfg["route-distinguisher"] == "64512:62"
    assert cfg["address-family"] == ["ipv4"]
    assert "vpn-targets" not in cfg
    assert parse("iosxe_sdwan", translate("iosxe_sdwan", model)) == model
    with pytest.raises(ConfigError):
        translate("iosxe", model)


def test_ipv4_and_ipv6_route_target_rows_cannot_be_mixed_in_managed_profile():
    model = parse("iosxe_sdwan", source_case()["native"])
    targets = model[ROOT]["network-instances"]["network-instance"][0]["config"]["vpn-targets"]
    targets["target-set"].append({"family": "ipv6", "direction": "import", "value": ["1:3"]})
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", model)


@pytest.mark.parametrize("vrf", ["0", "512", "65531", "012", "PARTNER"])
def test_managed_rd_and_rt_require_service_vpn_id(vrf):
    for body in (
        " rd 64512:71",
        " address-family ipv4\n  route-target import 64512:72\n exit-address-family",
    ):
        with pytest.raises(ConfigError):
            parse("iosxe_sdwan", f"vrf definition {vrf}\n{body}\n")


def test_managed_profile_tag_cannot_be_removed_or_fabricated():
    model = parse("iosxe_sdwan", source_case()["native"])
    cfg = model[ROOT]["network-instances"]["network-instance"][0]["config"]
    del cfg["iosxe-sdwan-vrf"]
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", model)
    del cfg["vpn-targets"]
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", model)
    cfg["iosxe-sdwan-vrf"] = True
    del cfg["route-distinguisher"]
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", model)
