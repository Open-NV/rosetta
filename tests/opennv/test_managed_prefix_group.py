"""Managed cEdge named peer-group prefix limits stay scoped and replace atomically."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.references import check_references

BASE = "router bgp 64512\n"
GROUP = "LAB-TRANSIT"


def native(setting, group=GROUP):
    return (
        BASE + " address-family ipv4 unicast\n"
        f"  neighbor {group} maximum-prefix {setting}\n exit-address-family\n"
    )


def limit_row(candidate, name=GROUP):
    bgp = candidate[ROOT]["routing"]["bgp"]
    af = next(row for row in bgp["afi-safi"] if row["name"] == "ipv4-unicast")
    assert af["profile"] == "iosxe_sdwan"
    return next(row for row in af["peer-group-limit"] if row["name"] == name)


@pytest.mark.parametrize(
    ("setting", "expected"),
    [
        ("500", {"maximum-prefix": 500}),
        ("500 80", {"maximum-prefix": 500, "threshold-percent": 80}),
        (
            "500 80 restart 10",
            {"maximum-prefix": 500, "threshold-percent": 80, "restart-minutes": 10},
        ),
        (
            "500 restart 10",
            {"maximum-prefix": 500, "restart-minutes": 10},
        ),
    ],
)
def test_managed_named_group_prefix_limit_forms_round_trip(setting, expected):
    candidate = parse("iosxe_sdwan", native(setting))
    assert limit_row(candidate) == {"name": GROUP, **expected}
    assert parse("iosxe_sdwan", translate("iosxe_sdwan", candidate)) == candidate


def test_replacement_updates_only_the_named_group_and_drops_old_modifiers():
    running = parse(
        "iosxe_sdwan",
        BASE
        + " address-family ipv4 unicast\n"
        + f"  neighbor {GROUP} maximum-prefix 500 80 restart 10\n"
        + "  neighbor LAB-CACHE maximum-prefix 1000 90\n exit-address-family\n",
    )
    update = parse("iosxe_sdwan", native("300"))
    result = merge(update, running)
    assert limit_row(result) == {"name": GROUP, "maximum-prefix": 300}
    assert limit_row(result, "LAB-CACHE") == {
        "name": "LAB-CACHE",
        "maximum-prefix": 1000,
        "threshold-percent": 90,
    }


@pytest.mark.parametrize("setting", ["500", "600 75 restart 20"])
def test_duplicate_group_limit_is_rejected(setting):
    with pytest.raises(ConfigError):
        parse(
            "iosxe_sdwan",
            native(setting).replace(
                " exit-address-family",
                f"  neighbor {GROUP} maximum-prefix 700\n exit-address-family",
            ),
        )


@pytest.mark.parametrize(
    "name",
    ["192.0.2.999", "all", "ALL", "1TRANSIT", "LAB;shutdown", "LAB:peer", "LAB." + "T" * 128],
)
def test_invalid_or_reserved_peer_group_names_are_rejected(name):
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native("500", group=name))


@pytest.mark.parametrize(
    "setting",
    [
        "0",
        "4294967296",
        "500 0",
        "500 101",
        "500 restart 0",
        "500 restart 65536",
        "500 80 warning-only",
        "500 warning-only",
        "500 80 warning-only restart 10",
    ],
)
def test_invalid_bounds_and_unqualified_warning_only_are_rejected(setting):
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native(setting))


def test_group_limit_is_ipv4_only_and_managed_profile_scoped():
    with pytest.raises(ConfigError):
        parse(
            "iosxe_sdwan",
            BASE + " address-family ipv6 unicast\n  neighbor LAB-TRANSIT maximum-prefix 500",
        )
    with pytest.raises(ConfigError):
        parse("iosxe", native("500"))

    candidate = parse("iosxe_sdwan", native("500"))
    for target in ("ios", "iosxe", "nxos", "iosxr", "eos", "vyos"):
        with pytest.raises(ConfigError):
            translate(target, candidate)


def test_incomplete_group_limit_identity_is_rejected():
    candidate = parse("iosxe_sdwan", native("500"))
    af = next(
        row
        for row in candidate[ROOT]["routing"]["bgp"]["afi-safi"]
        if row["name"] == "ipv4-unicast"
    )
    del af["peer-group-limit"][0]["name"]
    with pytest.raises(ConfigError):
        validate(candidate)


@pytest.mark.parametrize("scope", ["", " address-family ipv4 unicast vrf 20\n"])
def test_global_or_service_vpn_group_limit_is_not_qualified(scope):
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", BASE + scope + " neighbor LAB-TRANSIT maximum-prefix 500\n")


def test_group_membership_stays_unresolved_even_when_preview_matches():
    text = native("500 80 restart 10")
    candidate = parse("iosxe_sdwan", text)
    assert [i.code for i in check_references(candidate)] == ["bgp-external-peer-group"]
    outcome = check_device("iosxe_sdwan", text, readback=text)
    assert outcome.comparison == "identical"
    assert "bgp-peer-group-membership-and-prefix-limit-review-required" in outcome.readback.issues
    assert not outcome.passed_offline_checks


def test_group_reference_can_coexist_with_direct_ipv4_peer():
    text = (
        native("500 80 restart 10")
        .replace(BASE, BASE + " neighbor 192.0.2.1 remote-as 64513\n")
        .replace(
            " exit-address-family", "  neighbor 192.0.2.1 maximum-prefix 250\n exit-address-family"
        )
    )
    candidate = parse("iosxe_sdwan", text)
    assert limit_row(candidate)["maximum-prefix"] == 500
    af = candidate[ROOT]["routing"]["bgp"]["afi-safi"][0]
    assert af["peer"][0]["config"]["peer-controls"]["maximum-prefix"] == 250
    assert parse("iosxe_sdwan", translate("iosxe_sdwan", candidate)) == candidate


@pytest.mark.parametrize("profile", ["iosxe_sdwan", "iosxe", "ios"])
def test_replacing_direct_peer_limit_clears_old_command_modifiers_only(profile):
    def direct(setting):
        return parse(
            profile,
            BASE + " neighbor 192.0.2.1 remote-as 64513\n"
            " address-family ipv4 unicast\n  neighbor 192.0.2.1 activate\n"
            + f"  neighbor 192.0.2.1 maximum-prefix {setting}\n exit-address-family\n",
        )

    replacement = direct("300")
    assert merge(replacement, direct("500 80 restart 10")) == replacement


def test_replacing_eos_maximum_routes_preserves_unrelated_session_policy():
    def policy(setting):
        return parse(
            "eos",
            BASE
            + " neighbor 192.0.2.1 remote-as 64513\n"
            + f" neighbor 192.0.2.1 maximum-routes {setting}\n",
        )

    old = parse(
        "eos",
        BASE + " neighbor 192.0.2.1 remote-as 64513\n"
        " neighbor 192.0.2.1 maximum-routes 500 warning-only\n"
        " neighbor 192.0.2.1 ttl maximum-hops 0\n",
    )
    updated = translate("eos", merge(policy("300 warning-limit 200"), old))
    assert "maximum-routes 300 warning-limit 200\n" in updated
    assert "warning-only" not in updated
    assert "ttl maximum-hops 0\n" in updated
