"""Replay cEOS management projections, including an actual rejected command."""

import json
from pathlib import Path

import pytest

from lab.eos.campaign.run import filter_readback, get_case_set
from lab.eos.campaign.validate_report import validate_report
from opennv_rosetta import ConfigError, check_device, parse, translate

FOLDER = Path(__file__).parents[2] / "fixtures/captures/eos/management"


def test_initial_combined_limit_failed_at_the_device_and_is_rejected_offline():
    path = FOLDER / "trial-1.json"
    summary = validate_report(path)
    assert len(summary) == 6
    assert [(r[0], r[1]) for r in summary if r[1] != "passed"] == [
        ("management-ssh-limits", "cli_rejected")
    ]
    row = json.loads(path.read_text())["cases"][2]
    assert row["failed_command"] == "connection limit 20 per-host 4"
    assert row["readback"] == ["management ssh"]
    assert row["missing"] == ["   connection limit 20 per-host 4"]
    with pytest.raises(ConfigError):
        parse("eos", "\n".join(row["expected_readback"]))


def test_independent_commands_and_management_api_vrf_in_fresh_guest():
    plan, cases, _ = get_case_set("eos-management-retry-v1")
    path = FOLDER / "trial-2.json"
    report = json.loads(path.read_text())
    assert report["case_set_id"] == plan
    assert report["raw_cli_output_retained"] is False and report["network_mode"] == "none"
    assert len(cases) == 7
    assert [(r[0], r[1], r[4]) for r in validate_report(path)] == [
        (c["id"], "passed", "roundtrip") for c in cases
    ]
    # A single session collected separate, allowlisted projections. Rebuild
    # one stanza per parent, then check each projection against its own scope.
    merged = {}
    for case in report["cases"]:
        header, *body = case["readback"]
        merged.setdefault(header, []).extend(body)
    combined = "".join(
        header + "\n" + "".join(line + "\n" for line in body) for header, body in merged.items()
    )
    assert len(combined.splitlines()) == 11
    for case in cases:
        expected = case["expected"]
        assert filter_readback(combined, expected) == (expected, [])
    model = parse("eos", combined)
    check = check_device("eos", combined, readback=translate("eos", model))
    assert not check.passed_offline_checks and not check.candidate.unresolved
    assert check.comparison == "equivalent-model"
    assert "eos-ssh-access-and-session-review-required" in check.candidate.issues
    assert "eos-http-api-vrf-and-service-acl-review-required" in check.candidate.issues
    for before, after in (
        ("limit 20", "limit 21"),
        ("per-host 4", "per-host 5"),
        ("port 8443", "port 8444"),
        ("no shutdown", "shutdown"),
    ):
        assert (
            check_device("eos", combined, readback=combined.replace(before, after)).comparison
            == "different"
        )
    misplaced = combined.replace("      no shutdown", "   no shutdown")
    assert filter_readback(misplaced, cases[-1]["expected"])[1] == ["      no shutdown"]
