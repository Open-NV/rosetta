"""Keep capture setup, operational status and requested license levels separate."""

import pytest

from lab.c8000v import survey_report as survey
from opennv_rosetta import ConfigError, parse
from opennv_rosetta.capture_plan import parse_capture_plan, render_capture_plan

VERSION = "xe-17.18.5|c8000v|autonomous|package-heading|perpetual:network-essentials:network-advantage|subscription:dna-essentials:dna-advantage"
SUMMARY = "usage-heading|in-use:network-essentials"
BOOT = "boot:network-advantage:dna-advantage"


def synthetic():
    report = []
    for p in ("first", "second"):
        report.extend([f"{p}|version|{VERSION}", f"{p}|summary|{SUMMARY}", f"{p}|boot|{BOOT}"])
    for name, port, direction, size in (("LAB-CAP", 1, "both", 10), ("ROSE2", 2, "in", 5)):
        report.append(f"{name}|setup|accepted|accepted|accepted")
        for p in ("first", "second"):
            report.append(
                f"{name}|{p}-parameter|config:{name}:interface:{port}:{direction}|config:{name}:hosts|config:{name}:circular:{size}"
            )
            report.append(
                f"{name}|{p}-status|point:{name}|section|interface:{port}:{direction}|status:inactive|section|address-pair|section|buffer:circular|size:{size}"
            )
        report.extend([f"{name}|cleanup|accepted", f"{name}|after|empty"])
    return "\n".join(report) + "\n"


def replay(tmp_path, text):
    path = tmp_path / "survey.psv"
    path.write_text(text, encoding="ascii")
    return survey.summary(path)


def test_synthetic_readback_exact_settings_in_both_passes(tmp_path):
    result = replay(tmp_path, synthetic())
    assert all(result["stable"].values())
    assert result["reported_packages"] == {
        "perpetual": {"current": "network-essentials", "next_boot": "network-advantage"},
        "subscription": {"current": "dna-essentials", "next_boot": "dna-advantage"},
    }
    for name, item in result["points"].items():
        assert item["parameters_match_twice"] and item["inactive_target_and_buffer_match_twice"]
        assert item["cleanup_accepted"] and item["post_cleanup_observation"] == ["empty"]
        plan = item["plan_from_parameters"]
        assert plan["capture"]["name"] == name
        assert parse_capture_plan("iosxe", render_capture_plan("iosxe", plan)) == plan
        with pytest.raises(ConfigError):
            parse("iosxe", survey.setup(name))


@pytest.mark.parametrize(
    "before,after",
    [
        (
            "config:LAB-CAP:interface:1:both|config:LAB-CAP:hosts|config:LAB-CAP:circular:10",
            "empty",
        ),
        ("interface:1:both", "interface:2:both"),
        ("config:LAB-CAP:hosts", "config:ROSE2:hosts"),
        ("config:LAB-CAP:hosts", "address-pair"),
        ("config:LAB-CAP:hosts", "config:LAB-CAP:hosts|config:LAB-CAP:other"),
        ("config:LAB-CAP:hosts", "config:LAB-CAP:hosts|diagnostic"),
        ("config:LAB-CAP:circular:10", "config:LAB-CAP:size:10"),
        ("config:LAB-CAP:circular:10", "config:LAB-CAP:circular:10|config:LAB-CAP:circular:10"),
        ("accepted|accepted|accepted", "accepted|error|accepted"),
    ],
)
def test_prompt_or_incomplete_parameter_view_cannot_produce_a_plan(tmp_path, before, after):
    text = synthetic()
    assert before in text
    text = text.replace(before, after, 1)
    result = replay(tmp_path, text)["points"]
    assert result["LAB-CAP"]["plan_from_parameters"] is None
    assert not result["LAB-CAP"]["parameters_match_twice"]
    assert result["ROSE2"]["parameters_match_twice"]


@pytest.mark.parametrize(
    "change",
    [
        "status:active",
        "status:stopped",
        "status:inactive|match-any",
        "status:inactive|notice",
        "status:inactive|status:inactive",
    ],
)
def test_a_different_or_ambiguous_status_is_never_an_inactive_match(tmp_path, change):
    result = replay(tmp_path, synthetic().replace("status:inactive", change))["points"]
    for point in result.values():
        assert (
            point["parameters_match_twice"] and not point["inactive_target_and_buffer_match_twice"]
        )


@pytest.mark.parametrize(
    "version",
    [
        "unrecognized",
        "empty",
        "diagnostic",
        VERSION + "|notice",
        VERSION + "|diagnostic",
        VERSION.replace("package-heading|", ""),
        VERSION.replace("network-essentials", "unknown"),
        VERSION.replace("dna-advantage", "network-advantage"),
        VERSION + "|subscription:unparsed",
        VERSION + "|perpetual:none:none",
    ],
)
def test_ambiguous_software_levels_never_inferred_from_configuration_or_usage(tmp_path, version):
    result = replay(tmp_path, synthetic().replace(VERSION, version))
    assert result["reported_packages"] is None
    assert result["stable"]["version"]


def test_different_subsequent_boot_does_not_count_as_same_observation(tmp_path):
    result = replay(tmp_path, synthetic().replace("network-advantage", "network-essentials", 1))
    assert result["reported_packages"] is None and not result["stable"]["version"]
    assert result["stable"]["boot"]


@pytest.mark.parametrize(
    "bad",
    [
        "first|version|unrecognized\n",
        synthetic()[:-1],
        synthetic() + synthetic(),
        synthetic().replace(VERSION, "unrecognized|diagnostic"),
        synthetic().replace("first|version", "second|version"),
        synthetic().replace(BOOT, "perpetual:none:none"),
        synthetic().replace(SUMMARY, "usage-heading|in-use:PRIVATE"),
        synthetic().replace("point:LAB-CAP", "point:PRIVATE"),
        synthetic().replace("cleanup|accepted", "cleanup|accepted|accepted"),
        synthetic().replace("empty", "empty\r"),
    ],
)
def test_only_bounded_observations_under_the_correct_heading_are_accepted(tmp_path, bad):
    with pytest.raises(ValueError) as err:
        replay(tmp_path, bad)
    assert "PRIVATE" not in str(err.value)
