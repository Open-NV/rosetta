"""Rerun selected-line checks from fresh, isolated cEOS campaigns."""

import json
from pathlib import Path

import pytest

from lab.eos.campaign.run import filter_readback, get_case_set
from lab.eos.campaign.validate_report import validate_report
from opennv_rosetta import ConfigError, check_device, parse, translate

BASE = Path(__file__).parents[2]
FOLDER = BASE / "fixtures/captures/eos/ethernet-policy"
NEGATIVES = {
    1: {
        "ospf-v3-stub": "readback_mismatch",
        "ospf-v3-range": "readback_mismatch",
        "buffer-limit": "cli_rejected",
    },
    2: {"buffer-size": "readback_mismatch", "buffer-severity": "readback_mismatch"},
    3: {"logging-facilities": "readback_mismatch"},
    4: {},
}


def trial(index):
    return json.loads((FOLDER / f"trial-{index}.json").read_text())


@pytest.mark.parametrize("index,count", [(1, 21), (2, 6), (3, 9), (4, 7)])
def test_archive_matches_fixed_plan_and_offline_model(index, count):
    result = validate_report(FOLDER / f"trial-{index}.json")
    report = trial(index)
    assert report["case_set_id"] == f"eos-ethernet-policy-v{index}"
    _, plans, _ = get_case_set(report["case_set_id"])
    assert len(result) == count
    assert {name: state for name, state, *_ in result if state != "passed"} == NEGATIVES[index]
    for case, plan in zip(report["cases"], plans, strict=True):
        assert case["id"] == plan["id"]
        assert case["expected_readback"] == plan["expected"]
        native = "\n".join(plan["expected"]) + "\n"
        model = parse("eos", native)
        assert parse("eos", translate("eos", model)) == model
        if case["status"] == "passed":
            readback = "\n".join(case["readback"]) + "\n"
            assert filter_readback(readback, plan["expected"]) == (case["readback"], [])
            assert check_device("eos", native, readback=readback).comparison == "identical"


def test_dotted_area_normalization_was_observed_in_an_independent_trial():
    for stem in ("ospf-v3-stub", "ospf-v3-range"):
        first = next(row for row in trial(1)["cases"] if row["id"] == stem)
        second = next(row for row in trial(2)["cases"] if row["id"] == stem + "-dotted")
        assert first["commands"] == second["commands"]
        assert first["missing"] and not second["missing"]
        assert (
            check_device(
                "eos", "\n".join(first["expected_readback"]), readback="\n".join(second["readback"])
            ).comparison
            == "equivalent-model"
        )
        lines = second["readback"]
        wrong = "\n".join([*lines[:2], "ipv6 router ospf 11", lines[2]])
        assert filter_readback(wrong, lines) == (lines[:2], lines[2:])


def test_logger_updates_retain_the_other_parameter_on_this_image():
    third = {case["id"]: case for case in trial(3)["cases"]}
    for label, statement, observed in [
        ("logging-new-size", "8192", "8192 informational"),
        ("logging-new-level", "warnings", "8192 warnings"),
    ]:
        case = third[label]
        assert case["commands"][1]["command"] == "logging buffered " + statement
        assert case["readback"] == ["logging buffered " + observed]
    assert trial(4)["cases"][4]["readback"] == ["logging buffered 8192"]


def test_preserve_documented_level_first_input_but_report_image_rejection():
    previous = "logging buffered informational 8192\n"
    actual = "logging buffered 8192 informational\n"
    assert translate("eos", parse("eos", previous)) == actual
    result = check_device("eos", previous, readback=actual)
    assert result.comparison == "equivalent-model"
    assert not result.passed_offline_checks
    assert "eos-log-buffer-severity-first-rejected-on-ceos-4-35-8m" in result.candidate.issues
    assert (
        "eos-log-facility-readback-review-required"
        in check_device("eos", "logging level all informational").candidate.issues
    )


@pytest.mark.parametrize(
    "value",
    [
        "9",
        "0",
        "214748365",
        "warnings 0099",
        "debug",
        "100 110",
        "alerts alerts",
        "alerts warnings",
        "8192 errors 12",
        "alerts\nlogging buffered alerts",
        "100\nlogging buffered 200",
    ],
)
def test_bad_buffer_fragments_fail(value):
    with pytest.raises(ConfigError):
        parse("eos", "logging buffered " + value)


def test_message_count_and_ios_byte_count_are_not_interchangeable():
    data = "logging buffered 8192 informational"
    with pytest.raises(ConfigError):
        translate("iosxe", parse("eos", data))
    with pytest.raises(ConfigError):
        translate("eos", parse("iosxe", data))
    with pytest.raises(ConfigError):
        translate("eos", parse("iosxe", "logging host 192.0.2.20 transport tcp port 514"))
