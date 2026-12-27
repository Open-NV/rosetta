"""Replay scope-checked routing captures without treating an incomplete case as a rejection."""

import json
from pathlib import Path

import pytest

from lab.eos.campaign.run import expected_scopes
from lab.eos.campaign.validate_report import validate_report
from opennv_rosetta import parse, translate
from opennv_rosetta.render import normalized

BASE = Path(__file__).parents[2] / "fixtures/captures/eos/routing-features"
TRIAL = BASE / "trial-1.json"


def native(lines):
    return "".join(
        ("   " if header else "") + line + "\n" for header, line in expected_scopes(lines)
    )


def test_verified_statuses_and_incomplete_nat_profile():
    summary = validate_report(TRIAL)
    assert [(name, status) for name, status, *_ in summary] == [
        ("bfd-loopback-intervals", "passed"),
        ("isis-passive-loopback", "passed"),
        ("nat44-profile-definition", "prompt_mismatch"),
    ]
    report = json.loads(TRIAL.read_text())
    assert report["case_set_id"] == "eos-routing-native-v1"
    nat = report["cases"][-1]
    assert nat["failure_category"] == "unexpected_prompt"
    assert nat["failed_command"] == "ip nat profile EOS-NAT44-LAB"
    assert nat["readback"] == nat["expected_readback"][:2]
    assert nat["missing"] == nat["expected_readback"][2:]
    assert [s["command"] for s in nat["commands"] if s["status"] == "not_run"] == [
        "ip nat source dynamic access-list EOS-NAT44-SOURCES overload"
    ]


@pytest.mark.parametrize("index", [0, 1])
def test_verified_routing_readback_is_model_equivalent(index):
    case = json.loads(TRIAL.read_text())["cases"][index]
    assert not case["missing"] and case["cli_status"] == "accepted"
    assert all(step["status"] == "accepted" for step in case["commands"])
    expected = parse("eos", native(case["expected_readback"]))
    observed = parse("eos", native(case["readback"]))
    assert normalized(observed) == normalized(expected)
    assert normalized(parse("eos", translate("eos", observed))) == normalized(expected)
