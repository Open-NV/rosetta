"""Ordered DNS search suffixes across native platform representations."""

import json

import pytest

from opennv_rosetta import ConfigError, check_device, merge, parse, translate
from opennv_rosetta.model import ROOT
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

# Deliberately nonalphabetical: search-list order controls resolver behavior.
SEARCH = ["zeta.example", "alpha.example", "middle.example"]


def native(profile, suffixes=SEARCH):
    if profile in {"ios", "iosxe"}:
        return "".join(f"ip domain list {suffix}\n" for suffix in suffixes)
    if profile in {"nxos", "eos"}:
        return "".join(f"ip domain-list {suffix}\n" for suffix in suffixes)
    if profile == "iosxr":
        return "".join(f"domain list {suffix}\n" for suffix in suffixes)
    if profile == "vyos":
        return "".join(f"set system domain-search {suffix}\n" for suffix in suffixes)
    if profile == "sonic":
        return json.dumps({"DNS_OPTIONS": {"GLOBAL": {"search": suffixes}}})
    raise AssertionError(profile)


PROFILES = ["ios", "iosxe", "nxos", "eos", "iosxr", "vyos", "sonic"]


@pytest.mark.parametrize("profile", PROFILES)
def test_ordered_search_list_round_trips_native_openconfig_and_back(profile):
    source = parse(profile, native(profile))
    config = source[ROOT]["system"]["config"]
    assert config["domain-search"] == SEARCH

    oc = to_openconfig(source, platform=profile)
    assert oc["openconfig-system:system"]["dns"]["config"]["search"] == SEARCH
    restored = from_openconfig(oc, platform=profile)
    rendered = translate(profile, restored)
    reparsed = parse(profile, rendered)
    assert reparsed[ROOT]["system"]["config"]["domain-search"] == SEARCH


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("suffixes", [["zeta.example", "zeta.example"], ["bad_label.example"]])
def test_duplicate_or_invalid_search_suffix_is_rejected(profile, suffixes):
    with pytest.raises(ConfigError):
        parse(profile, native(profile, suffixes))


def test_sdwan_profile_does_not_silently_drop_search_suffixes():
    model = parse("ios", native("ios"))
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="iosxe_sdwan")


@pytest.mark.parametrize("profile", PROFILES)
def test_check_device_detects_reversed_search_order(profile):
    intended = native(profile)
    reordered = native(profile, list(reversed(SEARCH)))

    report = check_device(profile, intended, readback=reordered)
    assert report.comparison == "different"
    assert report.changed_fields and all(
        path.endswith("domain-search") for path in report.changed_fields
    )


@pytest.mark.parametrize("profile", PROFILES)
def test_merge_replaces_the_whole_search_list_in_candidate_order(profile):
    running = parse(profile, native(profile))
    candidate = parse(profile, native(profile, list(reversed(SEARCH))))
    assert merge(candidate, running) == candidate


@pytest.mark.parametrize("source", PROFILES)
@pytest.mark.parametrize("target", PROFILES)
def test_every_supported_source_to_target_path_preserves_order(source, target):
    original = parse(source, native(source))
    oc = to_openconfig(original, platform=source)
    rendered = translate(target, from_openconfig(oc, platform=target))
    assert parse(target, rendered) == original
    assert to_openconfig(parse(target, rendered), platform=target) == oc


def test_reject_managed_search_during_import_and_direct_translation():
    source = parse("ios", native("ios"))
    with pytest.raises(ConfigError):
        from_openconfig(to_openconfig(source), platform="iosxe_sdwan")
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", source)


@pytest.mark.parametrize("target", PROFILES)
def test_dual_stack_resolvers_and_search_suffixes_preserve_distinct_order(target):
    source = parse("ios", native("ios") + "ip name-server 2001:db8::53 192.0.2.53\n")
    oc = to_openconfig(source, platform="ios")
    rendered = translate(target, from_openconfig(oc, platform=target))
    assert parse(target, rendered) == source
