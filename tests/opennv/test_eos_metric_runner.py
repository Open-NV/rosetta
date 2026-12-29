"""Offline checks for the isolated EOS route-map metric campaign."""

import json
from pathlib import Path

import pytest

from lab.eos.campaign.run import (
    CampaignError,
    filter_readback,
    get_case_set,
    initial_config_conflict,
)

ROOT = Path(__file__).parents[2]
PLAN = ROOT / "lab/eos/campaign/route-metric-v1.json"
CASE_SET = "eos-route-metric-v1"


def test_fixed_metric_case_set_uses_documented_spellings_in_separate_sequences():
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    case_set_id, cases, markers = get_case_set(CASE_SET)

    assert case_set_id == plan["case_set_id"] == CASE_SET
    assert cases == plan["cases"]
    assert markers == tuple(plan["collision_markers"])
    assert [case["id"] for case in cases] == ["scalar-and-relative-route-metrics"]
    case = cases[0]
    assert [
        step["command"] for step in case["steps"] if step["command"].startswith("set metric")
    ] == [
        "set metric 75",
        "set metric + 10",
        "set metric - 10",
    ]
    assert [line for line in case["expected"] if line.lstrip().startswith("set metric")] == [
        "   set metric 75",
        "   set metric + 10",
        "   set metric - 10",
    ]
    assert all(
        step["mode"] == "route-map"
        for step in case["steps"]
        if step["command"].startswith("set metric")
    )
    assert case["source"] == "https://www.arista.com/en/um-eos/eos-acls-and-route-maps"
    assert "unattached" in case["assumption"]


def test_readback_requires_exact_metric_command_under_each_permit_sequence():
    _, (case,), _ = get_case_set(CASE_SET)
    valid = "\n".join(case["expected"]) + "\n"
    assert filter_readback(valid, case["expected"]) == (case["expected"], [])

    changed_spacing = valid.replace("set metric + 10", "set metric +10")
    matched, missing = filter_readback(changed_spacing, case["expected"])
    assert "   set metric + 10" not in matched
    assert "   set metric + 10" in missing

    wrong_parent = valid.replace(
        "route-map EOS-ROUTE-METRIC-LAB permit 20", "route-map OTHER permit 20"
    )
    matched, missing = filter_readback(wrong_parent, case["expected"])
    assert "   set metric + 10" not in matched
    assert missing == ["route-map EOS-ROUTE-METRIC-LAB permit 20", "   set metric + 10"]


def test_case_set_selection_and_preflight_are_fixed_to_the_campaign_objects():
    with pytest.raises(ValueError, match="unknown fixed"):
        get_case_set("eos-route-metric-unknown")

    _, _, markers = get_case_set(CASE_SET)
    assert markers == ("route-map EOS-ROUTE-METRIC-LAB",)
    assert initial_config_conflict("route-map EOS-ROUTE-METRIC-LAB permit 99\n", markers)
    assert initial_config_conflict("route-map UNRELATED permit 10\n", markers) is None


def test_shell_exposes_only_the_opt_in_metric_campaign():
    runner = (ROOT / "lab/eos/run.sh").read_text(encoding="utf-8")
    assert "campaign-route-metric) start_container campaign-route-metric ;;" in runner
    assert "plan=eos-route-metric-v1" in runner
    assert "plan=eos-route-metric-v2" in runner
    assert '"$cid" "$plan"' in runner


def test_opt_in_modes_are_enabled_everywhere_their_reference_modes_are():
    lines = (ROOT / "lab/eos/run.sh").read_text().splitlines()
    for base, extra in (
        ("campaign-standard-acl", "campaign-route-metric"),
        ("policy-continue", "policy-med"),
    ):
        guards = [line for line in lines if '"$mode" == ' + repr(base) in line and " || " in line]
        assert len(guards) >= 3
        assert all('"$mode" == ' + repr(extra) in line for line in guards)


@pytest.mark.parametrize(
    "extra", ["   set local-preference 111", "route-map EOS-ROUTE-METRIC-LAB deny 40"]
)
def test_unplanned_extra_clause_is_not_a_complete_match(extra):
    expected = get_case_set(CASE_SET)[1][0]["expected"]
    with pytest.raises(CampaignError):
        filter_readback("\n".join(expected + [extra]), expected)
