"""Offline regression of the 42 security commands scheduled for one C8000V."""

import json
from pathlib import Path

import pytest

from lab.c8000v import security_report as report
from opennv_rosetta import ROOT, check_device, parse, translate

DATA = Path(__file__).resolve().parents[2] / "fixtures/devices/iosxe-security"
CANDIDATE = (DATA / "candidate.cfg").read_text()
MODEL = json.loads((DATA / "model.json").read_text())
CHANGES = json.loads((DATA / "changes.json").read_text())
IDS = [r[0] for r in report.plan()]


def test_candidate_and_dependencies():
    assert report.assemble() == CANDIDATE
    assert len(IDS) == 42 and len(CHANGES) == 27
    assert parse("iosxe", CANDIDATE) == MODEL
    native = translate("iosxe", MODEL)
    assert parse("iosxe", native) == MODEL
    result = check_device("iosxe", CANDIDATE, readback=native)
    assert result.comparison == "equivalent-model"
    assert not result.passed_offline_checks
    assert [x.code for x in result.candidate.unresolved] == [
        "ipsec-external-ike-authentication-material"
    ]
    assert set(result.candidate.issues) >= {
        "zone-firewall-policy-direction-and-session-review-required",
        "ipsec-ike-peer-authentication-and-tunnel-review-required",
    }
    rules = MODEL[ROOT]["cisco-zones"]["inspect-policy"][0]["inspect-rule"]
    assert [row["action"] for row in rules] == ["inspect", "pass", "drop", "drop"]
    assert [row["class"] for row in rules if row.get("log")] == ["LAB-STREAMS", "class-default"]


@pytest.mark.parametrize("name", IDS)
def test_lost_setting_or_section(name):
    broken = report.assemble({name: None})
    invalid = {
        "inside",
        "outside",
        "web",
        "http",
        "dns",
        "dns-match",
        "streams",
        "policy",
        "web-action",
        "dns-action",
        "streams-action",
        "default-action",
        "attachment",
        "cipher",
        "integrity",
        "group",
        "ike-select",
    }
    result = check_device("iosxe", CANDIDATE, readback=broken)
    assert result.comparison == ("unavailable" if name in invalid else "different")
    assert not result.passed_offline_checks


@pytest.mark.parametrize("name", list(CHANGES))
def test_changed_setting_or_reference(name):
    revised = report.assemble({name: CHANGES[name]})
    result = check_device("iosxe", CANDIDATE, readback=revised)
    assert result.comparison == ("unavailable" if name == "attachment" else "different")
    assert not result.passed_offline_checks
    if name in {"profile-transform", "bind", "ike-select"}:
        assert len(result.readback.unresolved) > len(result.candidate.unresolved)


def test_switching_port_membership_and_reversing_policy_are_independent():
    swapped = {name: CHANGES[name] for name in ("lan-zone", "wan-zone")}
    for edits in [swapped, {**swapped, "pair": CHANGES["pair"]}]:
        result = check_device("iosxe", CANDIDATE, readback=report.assemble(edits))
        assert result.comparison == "different"


def test_unrecognized_offline_edits_are_never_ignored():
    with pytest.raises(ValueError):
        report.assemble({"invented": "drop"})
