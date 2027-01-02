"""Keep direct IOS prefix filters separate from route maps and prefix limits."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate, validate
from opennv_rosetta.bgp_filter_check import check_filters
from opennv_rosetta.openconfig import to_openconfig
from opennv_rosetta.references import check_references

BASE = Path(__file__).resolve().parents[2]
EXAMPLES = BASE / "examples"
BASIC = (EXAMPLES / "ios-bgp-direct.cfg").read_text()
XE = (BASE / "lab/c8000v/bgp-direct-filters.cfg").read_text()
MANAGED = (EXAMPLES / "managed-bgp-service-filters.cfg").read_text()


def controls(model):
    return model[ROOT]["routing"]["bgp"]["neighbor"][0]["config"]["peer-controls"]


@pytest.mark.parametrize("profile", ("ios", "iosxe"))
def test_global_policy_merge_only_changes_one_direction(profile):
    before = parse(profile, BASIC)
    after = parse(
        profile,
        "router bgp 64512\n neighbor 192.0.2.1 remote-as 64513\n neighbor 192.0.2.1 prefix-list NEW in\n",
    )
    result = merge(after, before)
    assert controls(result) == {
        "profile": profile,
        "prefix-list-in": "NEW",
        "prefix-list-out": "PARTNER-OUT",
    }
    assert controls(before)["prefix-list-in"] == "PARTNER-IN"
    assert [i.code for i in check_references(result)] == ["bgp-prefix-list-in"]
    assert parse(profile, translate(profile, result)) == result


@pytest.mark.parametrize("profile", ("ios", "iosxe"))
def test_preserve_both_direct_rules_and_route_maps_without_inventing_precedence(profile):
    cfg = (
        BASIC
        + "router bgp 64512\n neighbor 192.0.2.1 route-map DEFENSE in\n neighbor 192.0.2.1 maximum-prefix 400 80 restart 5\n"
    )
    model = parse(profile, cfg)
    assert controls(model)["maximum-prefix"] == 400
    assert controls(model)["route-map-in"] == "DEFENSE"
    assert controls(model)["prefix-list-in"] == "PARTNER-IN"
    assert parse(profile, translate(profile, model)) == model
    with pytest.raises(ConfigError):
        to_openconfig(model, platform=profile)
    with pytest.raises(ConfigError):
        check_filters(
            profile, model, json.loads((EXAMPLES / "ios-bgp-direct-routes.json").read_text())
        )


def test_address_family_controls_require_matching_definitions_and_stay_profile_bound():
    model = parse("iosxe", XE)
    assert not check_references(model)
    with pytest.raises(ConfigError):
        translate("ios", model)
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", model)
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="iosxe")
    incorrect = XE.replace("prefix-list DIRECT-VRF-OUT out", "prefix-list DIRECT-GLOBAL-OUT out")
    assert [i.code for i in check_references(parse("iosxe", incorrect))] == ["bgp-prefix-list-out"]


@pytest.mark.parametrize(
    "bad",
    [
        BASIC.replace("PARTNER-IN in", "PARTNER-IN sideways"),
        BASIC.replace("PARTNER-IN in", "PARTNER-IN in\n neighbor 192.0.2.1 prefix-list OTHER in"),
        BASIC.replace("192.0.2.1", "2001:db8::1"),
        BASIC
        + "router bgp 64512\n address-family ipv4\n  neighbor 192.0.2.1 prefix-list SECOND in\n exit-address-family\n",
        "router bgp 64512\n neighbor 192.0.2.1 remote-as 64513\n address-family vpnv4\n  neighbor 192.0.2.1 prefix-list EDGE in\n exit-address-family\n",
    ],
)
def test_reject_wrong_or_ambiguous_scope(bad):
    with pytest.raises(ConfigError):
        parse("iosxe", bad)


def test_native_only_managed_command_and_unsafe_injection_are_rejected():
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", BASIC)
    model = parse("iosxe", BASIC)
    controls(model)["prefix-list-in"] = "UNSAFE\nend"
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize(
    ("platform", "config", "probes"),
    [
        ("ios", BASIC, "ios-bgp-direct-routes.json"),
        ("iosxe", XE, "iosxe-bgp-direct-routes.json"),
        ("iosxe_sdwan", MANAGED, "managed-bgp-service-routes.json"),
    ],
)
def test_saved_route_cases_survive_a_full_native_round_trip(platform, config, probes):
    cases = json.loads((EXAMPLES / probes).read_text())
    model = parse(platform, config)
    before = deepcopy(model)
    assert not check_references(model)
    rebuilt = parse(platform, translate(platform, model))
    assert model == rebuilt
    result = check_filters(platform, model, cases)
    assert result["passed"] and len(result["routes"]) == len(cases)
    assert model == before
    assert result == check_filters(platform, rebuilt, cases)
    wrong = deepcopy(cases)
    wrong[0]["expect"] = "deny"
    if cases[0]["expect"] == "deny":
        wrong[0]["expect"] = "permit"
    assert not check_filters(platform, model, wrong)["passed"]
    wrong[0]["vrf"] = "WRONG"
    with pytest.raises(ConfigError):
        check_filters(platform, model, wrong)


@pytest.mark.parametrize("platform", ("ios", "iosxe"))
def test_implicit_prefix_positions_never_report_a_device_sequence(platform):
    ipv6 = "ipv6 prefix-list DIRECT-VRF-IN "
    deny = ipv6 + "deny 2001:db8:100:1::/64"
    permit = ipv6 + "permit 2001:db8:100::/48 le 64"
    configs = XE.replace(" seq 10 ", " ").replace(permit, deny + "\n" + permit)
    cases = json.loads((EXAMPLES / "iosxe-bgp-direct-routes.json").read_text())
    cases[6]["expect"] = "deny"
    model = parse(platform, configs)
    assert " seq " not in translate(platform, model)
    assert model == parse(platform, translate(platform, model))
    result = check_filters(platform, model, cases)
    assert result["passed"]
    assert [r["statement"] for r in result["routes"][5:8]] == ["position-2", "position-1", None]
    reordered = configs.replace(deny + "\n" + permit, permit + "\n" + deny)
    assert not check_filters(platform, parse(platform, reordered), cases)["passed"]
    for invalid in (permit, permit.replace("permit ", "seq 10 permit ")):
        with pytest.raises(ConfigError):
            parse(platform, configs.replace(deny, invalid))
    with pytest.raises(ConfigError):
        merge(parse(platform, deny), model)


def test_managed_peer_is_scoped_to_the_service_vpn_even_with_a_reused_address():
    platform = "iosxe_sdwan"
    first = MANAGED[MANAGED.index(" address-family ipv4 unicast vrf") :]
    mirrored = (
        first.replace("vrf 10", "vrf 20")
        .replace("BRANCH-IN in", "BRANCH-OUT in")
        .replace("BRANCH-OUT out", "BRANCH-IN out")
    )
    second_vrf = MANAGED.split("interface ")[0].replace(" 10\n", " 20\n").replace(":10", ":20")
    model = parse(platform, second_vrf + MANAGED + mirrored)
    assert not check_references(model)
    cases = json.loads((EXAMPLES / "managed-bgp-service-routes.json").read_text())
    opposite = [dict(c, vrf="20", expect="deny") for c in (cases[0], cases[3])]
    result = check_filters(platform, model, cases + opposite)
    assert result["passed"] and result["prefix-limits-not-evaluated"] == 2
    assert not check_filters(platform, model, [dict(cases[0], vrf="20")])["passed"]
    rendered = translate(platform, model)
    assert (
        rendered.count("no snmp trap link-status")
        == rendered.count("no logging event link-status")
        == 1
    )
    assert model == parse(platform, rendered)
