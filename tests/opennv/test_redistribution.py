"""Preserve process scope, route policy and partner boundaries on export."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate
from opennv_rosetta.model import validate
from opennv_rosetta.references import check_references
from opennv_rosetta.vyos_paths import require_valid

FIXTURES = Path(__file__).parents[2] / "fixtures"
GATE = "redistribution-route-export-review-required"
PROFILES = ("ios", "iosxe", "iosxr", "nxos", "eos", "vyos")


def vector(profile, name):
    cases = json.loads((FIXTURES / "typed" / f"{profile}.json").read_text())
    return next(row["native"] for row in cases if row["id"] == "redistribute-" + name)


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("protocol", ["static", "connected"])
def test_explicit_route_selection_and_mandatory_review(profile, protocol):
    native = vector(profile, "igp-" + protocol)
    model = parse(profile, native)
    process = "isis-process" if profile == "eos" else "ospfv2-process"
    policy = "route-policy" if profile == "iosxr" else "route-map"
    assert [item.code for item in check_references(model)] == [f"{process}-{policy}"]
    rendered = translate(profile, model)
    if profile == "vyos":
        require_valid(rendered)
    assert GATE in check_device(profile, native, readback=rendered).candidate.issues
    assert parse(profile, rendered) == model
    changed = deepcopy(model)
    group = changed[ROOT]["routing"][process][0]["igp-redistribution"]
    group["source-protocol"][0][policy] = "LAB-ALTERNATE"
    with pytest.raises(ConfigError, match="Review changes to IGP"):
        merge(changed, model)
    group["source-protocol"][0]["subnets"] = False
    with pytest.raises(ConfigError):
        validate(changed)
    with pytest.raises(ConfigError):
        translate("iosxe" if profile == "ios" else "ios", model)


@pytest.mark.parametrize("profile", ["ios", "iosxe", "nxos", "iosxr", "vyos"])
def test_two_sources_retain_distinct_filters_and_cannot_be_redefined(profile):
    first = vector(profile, "igp-static")
    last = vector(profile, "igp-connected").splitlines()[-1].replace("LAB-REDIST", "EXTRANET")
    native = first + last + "\n"
    model = parse(profile, native)
    assert parse(profile, translate(profile, model)) == model
    with pytest.raises(ConfigError):
        parse(profile, native + last.replace("EXTRANET", "DIFFERENT") + "\n")


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_ios_subnet_keyword_positions_and_manager_boundary(profile):
    text = vector(profile, "igp-static")
    variant = text.replace("route-map LAB-REDIST subnets", "subnets route-map LAB-REDIST")
    assert parse(profile, variant) == parse(profile, text)
    for bad in (
        text.replace(" subnets", ""),
        variant.strip() + " subnets",
        text.replace(" route-map LAB-REDIST", " route-map"),
        text.replace("ospf 10", "ospf 10 vrf TENANT"),
    ):
        with pytest.raises(ConfigError):
            parse(profile, bad)
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", text)


@pytest.mark.parametrize("protocol", ["static", "connected"])
def test_autonomous_xe_unfiltered_exports_need_explicit_intent(protocol):
    selected = vector("iosxe", "igp-" + protocol)
    native = selected.replace(" route-map LAB-REDIST", "")
    with pytest.raises(ConfigError):
        parse("ios", native)
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native)
    with pytest.raises(ConfigError):
        parse("iosxe", native.replace(" subnets", ""))
    model = parse("iosxe", native)
    assert parse("iosxe", translate("iosxe", model)) == model
    check = check_device("iosxe", native, readback=native)
    assert check.comparison == "identical"
    assert not check.passed_offline_checks
    assert {GATE, "unfiltered-redistribution-review-required"} <= set(check.candidate.issues)
    assert not check_references(model)
    with pytest.raises(ConfigError, match="Review changes to IGP"):
        merge(parse("iosxe", selected), model)
    with pytest.raises(ConfigError):
        parse("iosxe", selected + native)
    with pytest.raises(ConfigError):
        translate("ios", model)
    for replacement in (
        {},
        {"iosxe-unfiltered": False},
        {"route-map": "LAB", "iosxe-unfiltered": True},
    ):
        changed = deepcopy(model)
        row = changed[ROOT]["routing"]["ospfv2-process"][0]["igp-redistribution"][
            "source-protocol"
        ][0]
        assert row.pop("iosxe-unfiltered") is True
        row.update(replacement)
        with pytest.raises(ConfigError):
            translate("iosxe", changed)


def test_isis_parent_and_real_prefix_list_dependency():
    case = next(
        row
        for row in json.loads((FIXTURES / "research/eos.json").read_text())
        if row["id"] == "eos-isis-redistribute-connected"
    )
    native = case["native"]
    assert not check_references(parse("eos", native))
    before = "   redistribute connected route-map LAB-REDIST\n"
    with pytest.raises(ConfigError):
        parse("eos", native.replace(before, "") + "   " + before)


def test_vyos_unfiltered_export_is_distinct_from_export_with_policy():
    native = "set protocols ospf redistribute static\n"
    report = check_device("vyos", native)
    assert {GATE, "unfiltered-redistribution-review-required"} <= set(report.candidate.issues)
    filtered = vector("vyos", "igp-static")
    assert (
        "unfiltered-redistribution-review-required"
        not in check_device("vyos", filtered).candidate.issues
    )
    with pytest.raises(ConfigError):
        parse("vyos", native + filtered)


@pytest.mark.parametrize("family", ["ipv4", "ipv6"])
def test_partner_rip_redistribution_resolves_policies_but_requires_export_review(family):
    native = "feature rip\n" + vector("nxos", f"rip-{family}-connected")
    assert [r.code for r in check_references(parse("nxos", native))] == ["rip-route-map"]
    policy = "route-map LAB-REDIST deny 10\n"
    model = parse("nxos", policy + native)
    assert not check_references(model)
    assert GATE in check_device("nxos", policy + native).candidate.issues
    with pytest.raises(ConfigError):
        parse("nxos", policy + " match rpki invalid\n" + native)
    with pytest.raises(ConfigError):
        parse("nxos", native.replace("direct", "connected"))


def test_cross_process_model_must_not_mix_redistribution_profiles():
    first = parse("ios", vector("ios", "igp-static"))
    other = parse("nxos", vector("nxos", "igp-connected"))
    first[ROOT]["routing"]["ospfv2-process"].extend(other[ROOT]["routing"]["ospfv2-process"])
    with pytest.raises(ConfigError, match="redistribution profiles"):
        validate(first)


def test_xr_process_attributes_cannot_be_attached_to_ios_redistribution():
    model = parse("ios", vector("ios", "igp-static"))
    model[ROOT]["routing"]["ospfv2-process"][0]["iosxr-mpls-te-router-id"] = "192.0.2.20"
    with pytest.raises(ConfigError, match="Conflicting redistribution"):
        validate(model)
