"""Autonomous IOS XE provider sessions must retain their own address families."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate

BASE = "router bgp 64512\n neighbor 192.0.2.2 remote-as 64512\n"
VPN4 = """ address-family vpnv4 unicast
  neighbor 192.0.2.2 activate
  neighbor 192.0.2.2 send-community extended
 exit-address-family
"""
VPN6 = """ address-family vpnv6
  neighbor 192.0.2.2 activate
  neighbor 192.0.2.2 send-community both
 exit-address-family
"""
NATIVE = BASE + VPN4 + VPN6


def test_provider_session_precedes_families_and_preserves_selectors():
    source = NATIVE + " address-family ipv4\n  neighbor 192.0.2.2 activate\n exit-address-family\n"
    model = parse("iosxe", source)
    bgp = model[ROOT]["routing"]["bgp"]
    assert len(bgp["neighbor"]) == 1
    af = {a["name"]: a for a in bgp["afi-safi"]}
    assert af["vpnv4-unicast"]["iosxe-explicit-unicast"] is True
    assert "iosxe-explicit-unicast" not in af["vpnv6-unicast"]
    for name, selector in [("vpnv4-unicast", "extended"), ("vpnv6-unicast", "both")]:
        assert af[name]["peer"] == [
            {"address": "192.0.2.2", "config": {"activate": True, "send-community": selector}}
        ]
    assert "send-community" not in af["ipv4-unicast"]["peer"][0]["config"]
    text = translate("iosxe", model)
    assert text.index(" remote-as ") < text.index(" address-family ")
    assert VPN4 in text and VPN6 in text
    assert parse("iosxe", text) == model


@pytest.mark.parametrize("target", ["ios", "iosxr", "iosxe_sdwan", "nxos", "eos", "vyos", "sonic"])
def test_platform_isolation(target):
    with pytest.raises(ConfigError):
        translate(target, parse("iosxe", NATIVE))
    with pytest.raises(ConfigError):
        parse(target, NATIVE)


@pytest.mark.parametrize("selector", ["", " standard", " both", " extended"])
def test_route_target_review(selector):
    source = BASE + VPN4.replace(" extended", selector)
    issues = check_device("iosxe", source).candidate.issues
    assert "iosxe-vpn-provider-peering-and-label-review-required" in issues
    assert ("iosxe-vpn-provider-route-target-export-unconfirmed" in issues) == (
        selector in {"", " standard"}
    )
    assert "iosxr-vpn-provider-peering-and-label-review-required" not in issues
    assert "send-community" + selector + "\n" in translate("iosxe", parse("iosxe", source))


def test_community_setting_does_not_activate_a_peer():
    source = BASE + VPN4.replace("  neighbor 192.0.2.2 activate\n", "")
    assert (
        "iosxe-vpn-provider-active-peer-unconfirmed"
        in check_device("iosxe", source).candidate.issues
    )
    assert " activate" not in translate("iosxe", parse("iosxe", source))


@pytest.mark.parametrize(
    "source",
    [
        "router bgp 64512\n" + VPN4,
        BASE + VPN4.replace("192.0.2.2", "192.0.2.3"),
        NATIVE + VPN4.replace(" unicast", ""),
        NATIVE.replace(" activate", " activate\n  neighbor 192.0.2.2 activate"),
        NATIVE.replace(" extended", " extended\n  neighbor 192.0.2.2 send-community both"),
        NATIVE.replace("send-community extended", "send-community large"),
        NATIVE.replace("send-community extended", "route-map TEST in"),
        NATIVE.replace("  neighbor 192.0.2.2 activate", "  network 2001:db8::/64"),
    ],
)
def test_incomplete_or_misplaced_native_settings(source):
    with pytest.raises(ConfigError):
        parse("iosxe", source)


@pytest.mark.parametrize("edit", ["network", "peer", "disabled", "profile", "unicast"])
def test_invalid_model_edits_cannot_be_silently_omitted(edit):
    model = parse("iosxe", NATIVE)
    family = next(
        a for a in model[ROOT]["routing"]["bgp"]["afi-safi"] if a["name"] == "vpnv4-unicast"
    )
    if edit == "network":
        family["network"] = ["192.0.2.0/24"]
    elif edit == "peer":
        family["peer"][0]["config"]["route-map-in"] = "TEST"
    elif edit == "disabled":
        family["peer"][0]["config"]["activate"] = False
    elif edit == "profile":
        family["profile"] = "iosxr"
    elif edit == "unicast":
        family["iosxe-explicit-unicast"] = False
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize("family", ["ipv4", "ipv6"])
def test_vrf_unicast_is_scoped_to_autonomous_xe(family):
    header = "vrf definition PARTNER\n"
    af = f" address-family {family} unicast\n"
    targets = (
        "  route-target import 64512:41\n  route-target export 64512:42\n exit-address-family\n"
    )
    short = af.replace(" unicast", "")
    assert parse("iosxe", header + af + targets) == parse("iosxe", header + short + targets)
    with pytest.raises(ConfigError):
        parse("iosxe", header + af + targets + short + targets)
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", header + af + targets)
