"""Autonomous IOS XE ASR1000 EVPN DCI stitching route targets."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.vpn_pair import compare_vpn_target_sets

HEADER = "vrf definition evpn1\n rd 65535:1\n address-family ipv4\n"
TAIL = " exit-address-family\n"


def config(model):
    return model[ROOT]["network-instances"]["network-instance"][0]["config"]


def test_asr1000_stitching_and_ordinary_targets_roundtrip_in_either_input_order():
    variants = [
        "  route-target both 65535:1 stitching\n  route-target both 65535:1\n",
        "  route-target both 65535:1\n  route-target both 65535:1 stitching\n",
    ]
    models = [parse("iosxe", HEADER + body + TAIL) for body in variants]
    for model in models:
        cfg = config(model)
        targets = cfg["vpn-targets"]
        assert targets["profile"] == "iosxe"
        assert targets["iosxe-evpn-dci-stitching"] is True
        assert targets["target-set"] == [
            {"family": "ipv4", "direction": "both", "value": ["65535:1"]}
        ]
        assert targets["stitching-target-set"] == [
            {"family": "ipv4", "direction": "both", "value": ["65535:1"]}
        ]
        rendered = translate("iosxe", model)
        assert "route-target both 65535:1" in rendered
        assert "route-target both 65535:1 stitching" in rendered
        assert parse("iosxe", rendered) == model
        result = check_device("iosxe", rendered)
        assert (
            "iosxe-asr1000-evpn-dci-stitching-platform-and-route-exchange-review-required"
            in result.candidate.issues
        )
        assert (
            "iosxr-evpn-stitching-route-import-and-export-review-required"
            not in result.candidate.issues
        )


def test_multiple_import_export_stitched_targets_keep_direction_and_value():
    source = HEADER + (
        "  route-target export 65535:10 stitching\n"
        "  route-target import 65535:11 stitching\n"
        "  route-target import 65535:12\n" + TAIL
    )
    model = parse("iosxe", source)
    target = config(model)["vpn-targets"]
    assert target["stitching-target-set"] == [
        {"family": "ipv4", "direction": "export", "value": ["65535:10"]},
        {"family": "ipv4", "direction": "import", "value": ["65535:11"]},
    ]
    assert target["target-set"] == [
        {"family": "ipv4", "direction": "import", "value": ["65535:12"]}
    ]
    assert parse("iosxe", translate("iosxe", model)) == model


def test_plain_iosxe_targets_do_not_gain_dci_marker_or_review():
    model = parse("iosxe", HEADER + "  route-target import 65535:2\n" + TAIL)
    target = config(model)["vpn-targets"]
    assert "iosxe-evpn-dci-stitching" not in target
    assert "stitching-target-set" not in target
    result = check_device("iosxe", translate("iosxe", model))
    assert (
        "iosxe-asr1000-evpn-dci-stitching-platform-and-route-exchange-review-required"
        not in result.candidate.issues
    )


@pytest.mark.parametrize(
    "platform,source",
    [
        ("ios", "ip vrf evpn1\n rd 65535:1\n route-target both 65535:1 stitching\n"),
        ("iosxe_sdwan", HEADER + "  route-target both 65535:1 stitching\n" + TAIL),
        (
            "iosxr",
            "vrf evpn1\n address-family ipv4 unicast\n  route-target both 65535:1 stitching\n exit-address-family\n",
        ),
        (
            "nxos",
            "vrf context evpn1\n address-family ipv4 unicast\n  route-target both 65535:1 stitching\n exit-address-family\n",
        ),
    ],
)
def test_other_profiles_do_not_accept_iosxe_stitching_grammar(platform, source):
    with pytest.raises(ConfigError):
        parse(platform, source)


@pytest.mark.parametrize(
    "source",
    [
        HEADER + "  route-target both 65535:1 stitching extra\n" + TAIL,
        HEADER + "  route-target both 65535:1 stitch\n" + TAIL,
        HEADER
        + "  route-target import 65535:1 stitching\n  route-target import 65535:1 stitching\n"
        + TAIL,
        HEADER
        + "  route-target import 65535:1 stitching\n  route-target both 65535:1 stitching\n"
        + TAIL,
        HEADER
        + "  route-target both 65535:1 stitching\n  route-target import 65535:1 stitching\n"
        + TAIL,
        "vrf definition evpn1\n rd 65535:1\n rd 65535:2\n address-family ipv4\n  route-target both 65535:1 stitching\n exit-address-family\n",
        HEADER
        + "  route-target both 65535:1 stitching\n exit-address-family\n address-family ipv4\n exit-address-family\n",
        "vrf definition evpn1\n rd 65535:1\n address-family ipv6\n  route-target both 65535:1 stitching\n exit-address-family\n",
    ],
)
def test_malformed_duplicate_or_unsupported_dci_rows_fail_closed(source):
    with pytest.raises(ConfigError):
        parse("iosxe", source)


def test_typed_stitching_requires_true_iosxe_marker_and_ipv4_family():
    model = parse("iosxe", HEADER + "  route-target both 65535:1 stitching\n" + TAIL)
    target = config(model)["vpn-targets"]
    del target["iosxe-evpn-dci-stitching"]
    with pytest.raises(ConfigError):
        translate("iosxe", model)
    target["iosxe-evpn-dci-stitching"] = False
    with pytest.raises(ConfigError):
        translate("iosxe", model)
    target["iosxe-evpn-dci-stitching"] = True
    target["stitching-target-set"][0]["family"] = "ipv6"
    with pytest.raises(ConfigError):
        translate("iosxe", model)


def test_dci_marker_cannot_render_to_other_profile():
    model = parse("iosxe", HEADER + "  route-target both 65535:1 stitching\n" + TAIL)
    with pytest.raises(ConfigError):
        translate("iosxr", model)


def test_vpn_pair_keeps_rejecting_stitching_scope():
    model = parse("iosxe", HEADER + "  route-target both 65535:1 stitching\n" + TAIL)
    target = config(model)["vpn-targets"]
    result = compare_vpn_target_sets("iosxe", target, "iosxe", target)
    assert not result.passed_pair_checks
    assert "left-target-scope-invalid-or-absent" in result.issues
    assert "right-target-scope-invalid-or-absent" in result.issues
