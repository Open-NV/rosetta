"""Cross-feature checks for persistent translation intent and lab inputs."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.references import check_references

BASE = Path(__file__).resolve().parents[2]
PLAN = (BASE / "lab/c8000v/nat64.cfg").read_text()
POOL = "nat64 v4 pool OUT 198.51.100.20 198.51.100.30\n"
DYNAMIC = POOL + "nat64 v6v4 list MATCH pool OUT overload\n"
PORT = "interface GigabitEthernet1\n nat64 enable\n"
MANAGED = "interface GigabitEthernet5.104\n vrf forwarding 34\n nat64 enable\n"


def fixture(platform, name):
    cases = json.loads((BASE / f"fixtures/research/{platform}.json").read_text())
    return next(row["native"] for row in cases if row["id"] == name)


def codes(candidate, *implicit):
    return [r.code for r in check_references(candidate, implicit_vrfs=implicit)]


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_exact_plan_round_trip_and_explicit_profile(platform):
    assert fixture(platform, platform + "-nat64-ethernet-translation") == PLAN
    model = parse(platform, PLAN)
    assert not check_references(model)
    assert parse(platform, PLAN.replace(" exit", "!")) == model
    assert merge(model, model) == model
    native = translate(platform, model)
    assert native.count(" nat64 enable\n") == 2
    assert native.index(" ipv6 address") < native.index(" nat64 enable")
    assert parse(platform, native) == model
    result = check_device(platform, PLAN, readback=native)
    assert result.candidate.round_trip and not result.passed_offline_checks
    assert result.candidate.issues == (
        "ios-nat64-routing-translation-and-forwarding-review-required",
    )
    for other in {"ios", "iosxe", "iosxe_sdwan", "iosxr", "nxos", "eos", "sonic", "vyos"} - {
        platform
    }:
        for fragment in (model, parse(platform, PORT), parse(platform, POOL)):
            with pytest.raises(ConfigError):
                translate(other, fragment)


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "setting",
    ["ip nat inside", "ip nat outside", "switchport", "switchport mode trunk", "nat64 enable"],
)
def test_routed_port_conflicts_in_both_orders(platform, setting):
    for first, second in (("nat64 enable", setting), (setting, "nat64 enable")):
        with pytest.raises(ConfigError):
            parse(platform, f"interface GigabitEthernet2\n {first}\n {second}\n")


@pytest.mark.parametrize(
    "native",
    [
        PORT.replace("GigabitEthernet1", "Loopback1"),
        PORT.replace("GigabitEthernet1", "Tunnel1"),
        PORT.replace("GigabitEthernet1", "Serial1"),
        PORT + " vrf forwarding TENANT\n",
        "nat64 enable\n",
        "nat64 prefix stateful FE80::%unknown/96\n",
        "nat64 prefix stateful 2001:DB8::3/96\n",
        "nat64 prefix stateful 2001:db8::/96\nnat64 v6v4 static 2001:db8::1 198.51.100.2\n",
    ],
)
def test_unsupported_classic_scopes(native):
    with pytest.raises(ConfigError):
        parse("ios", native)


def test_legacy_suffix_preserved_as_untrusted_hypothesis():
    with pytest.raises(ConfigError):
        parse("iosxe", fixture("iosxe", "iosxe-nat64-prefix"))
    with pytest.raises(ConfigError):
        parse("iosxe", (BASE / "lab/c8000v/nat64-pool-variant.cfg").read_text())


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_dependency_checks_require_ipv6_acl_for_same_profile(platform):
    assert codes(parse(platform, DYNAMIC)) == ["ios-nat64-ipv6-list"]
    wrong = "ip access-list extended MATCH\n 10 permit ip any any\n!\n"
    assert codes(parse(platform, wrong + DYNAMIC)) == ["ios-nat64-ipv6-list"]
    right = "ipv6 access-list MATCH\n permit ipv6 2001:db8:1::/64 any\n!\n"
    model = parse(platform, right + DYNAMIC)
    assert codes(model) == []
    model[ROOT]["access-lists"]["cli-acl"][0]["platform"] = "iosxe" if platform == "ios" else "ios"
    assert codes(model) == ["ios-nat64-ipv6-list"]


def test_qualified_vrf_aware_candidate_keeps_platform_review():
    incomplete = parse("iosxe", fixture("iosxe", "iosxe-17-nat64-vrf-aware-pat"))
    assert codes(incomplete) == [
        "ios-nat64-ipv6-list",
        "ios-nat64-mapping-vrf",
        "ios-nat64-prefix-vrf",
    ]
    assert codes(incomplete, "77") == ["ios-nat64-ipv6-list"]
    native = fixture("iosxe", "iosxe-nat64-ethernet-vrf-tagged")
    checked = check_device("iosxe", native).candidate
    assert checked.round_trip and not checked.unresolved
    assert "iosxe-nat64-vrf-release-and-platform-review-required" in checked.issues
    assert "ios-nat64-interface-vrf-review-required" not in checked.issues
    changed = native.replace("vrf forwarding 77", "vrf forwarding 78", 1)
    assert (
        "ios-nat64-interface-vrf-review-required" in check_device("iosxe", changed).candidate.issues
    )
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native)


def test_fragments_do_not_synthesize_defaults_or_mask_dependencies():
    issues = check_device("iosxe", PORT).candidate.issues
    assert {
        "ios-nat64-mapping-unverified",
        "ios-nat64-default-prefix-review-required",
        "ios-nat64-ipv6-routing-unverified",
        "ios-nat64-interface-addressing-unverified",
    } <= set(issues)
    assert translate("iosxe", parse("iosxe", PORT)) == PORT + "!\n"
    second = "nat64 v4 pool INSIDE 198.51.100.30 198.51.100.31\n"
    assert (
        "ios-nat64-overlapping-addresses-review-required"
        in check_device("iosxe", POOL + second).candidate.issues
    )


@pytest.mark.parametrize("low,high", [(1, 20), (30, 31), (25, 26), (10, 40)])
def test_ipv4_address_overlap_including_boundaries(low, high):
    nat44 = f"ip nat pool V4 198.51.100.{low} 198.51.100.{high} prefix-length 24\n"
    for plan in (nat44 + POOL, POOL + nat44):
        with pytest.raises(ConfigError):
            parse("iosxe", plan)
    with pytest.raises(ConfigError):
        merge(parse("iosxe", nat44), parse("iosxe", POOL))
    native = "ip nat pool V4 198.51.100.31 198.51.100.40 prefix-length 24\n" + POOL
    model = parse("iosxe", native)
    assert parse("iosxe", translate("iosxe", model)) == model


def test_direct_candidate_and_merge_reject_profile_or_scope_changes():
    ios = parse("ios", PLAN)
    ios[ROOT]["interfaces"]["interface"][1]["config"]["ios-nat64-interface"]["profile"] = "iosxe"
    with pytest.raises(ConfigError):
        validate(ios)
    with pytest.raises(ConfigError):
        merge(parse("iosxe", PORT), parse("ios", POOL))
    with pytest.raises(ConfigError):
        merge(parse("iosxe", POOL), parse("iosxe", POOL.replace(".30", ".31")))
    with pytest.raises(ConfigError):
        merge(parse("iosxe_sdwan", MANAGED), parse("iosxe", POOL))


def test_managed_vpn_must_have_matching_mapping_even_if_vrf_is_implicit():
    assert codes(parse("iosxe_sdwan", MANAGED), "34") == ["managed-nat64-interface-mapping"]
    plan = fixture("iosxe_sdwan", "iosxe-sdwan-nat64-vpn-4")
    assert codes(parse("iosxe_sdwan", plan), "4") == []
    assert codes(parse("iosxe_sdwan", plan + MANAGED), "4", "34") == [
        "managed-nat64-interface-mapping"
    ]


@pytest.mark.parametrize("alias", ["pool1", "1-34", "1-55"])
def test_managed_pool_numbers_unique_independently_of_spelling(alias):
    template = "nat64 v4 pool {} 198.51.100.10 198.51.100.19\n"
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", template.format(1) + template.format(alias))
    with pytest.raises(ConfigError):
        parse(
            "iosxe_sdwan",
            template.format(1)
            + "nat64 v6v4 list A pool 1 vrf 4 overload\nnat64 v6v4 list B pool 1 vrf 55 overload\n",
        )


def test_xr_serviceapp_refs_require_matching_address_family():
    native = fixture("iosxr", "iosxr-nat64-stateful-pools")
    assert codes(parse("iosxr", native)) == ["xr-nat64-serviceapp-ipv4", "xr-nat64-serviceapp-ipv6"]
    full = fixture("iosxr", "iosxr-nat64-stateful-serviceapps")
    model = parse("iosxr", full)
    assert codes(model, "LAB-IN", "LAB-OUT") == []
    assert parse("iosxr", translate("iosxr", model)) == model
    assert (
        "xr-nat64-vsm-serviceapp-routing-and-forwarding-review-required"
        in check_device("iosxr", full).candidate.issues
    )
    wrong = full.replace("ipv6 address 2001:db8:6100::1/96", "ipv4 address 192.0.2.5 255.255.255.0")
    assert codes(parse("iosxr", wrong), "LAB-IN", "LAB-OUT") == ["xr-nat64-serviceapp-address-ipv6"]
    model[ROOT]["xr-nat64"]["cgn-service"][0]["nat64-stateful"][0]["ipv6-prefix"] = (
        "2001:DB8:64::/96"
    )
    with pytest.raises(ConfigError):
        validate(model)


def test_xr_same_service_cannot_be_silently_split_by_two_projections():
    left = fixture("iosxr", "iosxr-nat44-cgn-pool-map")
    right = fixture("iosxr", "iosxr-nat64-stateful-pools")
    for plan in (left + right, right + left):
        m = parse("iosxr", plan)
        assert {"nat44", "xr-nat64"} <= m[ROOT].keys()
        assert parse("iosxr", translate("iosxr", m)) == m
        with pytest.raises(ConfigError):
            parse("iosxr", plan.replace("LAB-CGN64", "LAB-CGN"))
    with pytest.raises(ConfigError):
        merge(parse("iosxr", left), parse("iosxr", right.replace("LAB-CGN64", "LAB-CGN")))


@pytest.mark.parametrize(
    "source", ["host 2001:db8:64::5", "any", "2001:db8:64::/96", "2001:db8::/32"]
)
def test_dynamic_permits_covering_synthesis_prefix_require_review(source):
    text = PLAN.replace("permit ipv6 2001:DB8:6100::/64 any", f"permit ipv6 {source} any")
    warning = "ios-nat64-acl-source-and-synthesis-prefix-overlap-review-required"
    assert warning in check_device("iosxe", text).candidate.issues
    assert (
        warning
        not in check_device("iosxe", text.replace("permit ipv6", "deny ipv6")).candidate.issues
    )
