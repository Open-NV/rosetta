"""Classic IOS EIGRP path settings shared with the FRR model."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse
from opennv_rosetta import sonic_frr_eigrp as e

ROOT = Path(__file__).resolve().parents[2]
IOS = (ROOT / "lab/sonic/split/eigrp/red-ios.cfg").read_text()
IOSXE = (ROOT / "lab/sonic/split/eigrp/blue-iosxe.cfg").read_text()


def source_for(profile):
    return IOS if profile == "ios" else IOSXE


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "options",
    [
        " variance 1\n maximum-paths 1\n",
        " maximum-paths 32\n variance 128\n",
        " variance 3\n",
        " maximum-paths 7\n",
    ],
)
def test_optional_path_settings_translate_both_directions(profile, options):
    source = source_for(profile).replace(" no auto-summary\n", options + " no auto-summary\n")
    frr = e.to_frr(profile, source)
    parsed = e.parse(frr)[e.ROOT]
    for key in ("variance", "maximum-paths"):
        values = [
            int(line.split()[1]) for line in options.splitlines() if line.startswith(" " + key)
        ]
        if values:
            assert parsed[key] == values[0]
        else:
            assert key not in parsed
    assert parse(profile, e.from_frr(profile, frr)) == parse(profile, source)
    assert e.to_frr(profile, e.from_frr(profile, frr)) == frr


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_omitted_path_settings_stay_omitted(profile):
    source = source_for(profile)
    frr = e.to_frr(profile, source)
    assert "variance" not in e.parse(frr)[e.ROOT]
    assert "maximum-paths" not in e.parse(frr)[e.ROOT]
    assert e.to_frr(profile, e.from_frr(profile, frr)) == frr


@pytest.mark.parametrize(
    "line", ["variance 0", "variance 129", "maximum-paths 0", "maximum-paths 33"]
)
def test_values_outside_model_intersection_fail_closed(line):
    source = IOS.replace(" no auto-summary", f" {line}\n no auto-summary")
    with pytest.raises(ConfigError):
        e.to_frr("iosxe", source)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "option",
    [
        "variance 0",
        "variance 129",
        "maximum-paths 0",
        "maximum-paths 33",
        "maximum-paths 2\n maximum-paths 2",
        "variance 2\n variance 4",
    ],
)
def test_invalid_frr_settings_never_produce_cisco_commands(profile, option):
    source = e.to_frr(profile, source_for(profile))
    with pytest.raises(ConfigError):
        e.from_frr(profile, source.replace("!\n", f" {option}\n!\n"))


def test_other_classic_settings_still_fail_closed_with_path_settings():
    source = IOS.replace(" no auto-summary", " variance 2\n eigrp stub\n no auto-summary")
    with pytest.raises(ConfigError):
        e.to_frr("ios", source)


def test_path_setting_order_is_semantic_and_rendered_canonically():
    source = IOS.replace(" no auto-summary", " maximum-paths 5\n variance 4\n no auto-summary")
    frr = e.to_frr("ios", source)
    assert frr.index(" variance 4") < frr.index(" maximum-paths 5")
    assert e.to_frr("ios", e.from_frr("ios", frr)) == frr


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_research_cases_round_trip_across_both_cisco_profiles(profile):
    cases = json.loads((ROOT / "fixtures/research" / f"{profile}.json").read_bytes())
    examples = {
        item["id"].removeprefix(f"{profile}-eigrp-ethernet-"): item["native"]
        for item in cases
        if item["id"].startswith(f"{profile}-eigrp-ethernet-")
    }
    assert examples.keys() == {"limit", "variance", "variance-only", "explicit-minimum"}
    for name, native in examples.items():
        if name in ("limit", "variance"):
            assert (ROOT / "examples/eigrp" / f"{profile}-{name}.cfg").read_text() == native
        converted = e.to_frr(profile, native)
        assert e.parse(e.render(e.parse(converted))) == e.parse(converted)
        for target in ("ios", "iosxe"):
            assert e.to_frr(target, e.from_frr(target, converted)) == converted
