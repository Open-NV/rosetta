"""Compare two packet captures with the SONiC LLDP requests without a live OS."""

import hashlib
import json
from collections import Counter
from pathlib import Path

import pytest

from lab.sonic.cdp import run as cdp
from lab.sonic.lldp_manager import run
from lab.sonic.lldp_manager.check import assess
from opennv_rosetta.device_check import check_device

CAPTURES = Path(__file__).resolve().parents[2] / "fixtures/captures/discovery/manager"


def read(n):
    return json.loads((CAPTURES / f"run-{n}.json").read_bytes())


def test_same_inputs_and_manager_in_both_discovery_trials():
    evidence = json.loads((CAPTURES / "provenance.json").read_bytes())
    assert evidence["image_config_id"] == cdp.IMAGE
    assert evidence["artifact_sha256"] == cdp.PIN["artifact_sha256"]
    first, second = evidence["trials"]
    assert first["exit_status"] == 0 and second["exit_status"] == 1
    assert first["runner_revision"] != second["runner_revision"]
    for n, trial in enumerate(evidence["trials"], 1):
        assert trial["file"] == f"run-{n}.json"
        assert (
            hashlib.sha256((CAPTURES / trial["file"]).read_bytes()).hexdigest() == trial["sha256"]
        )
        assert set(read(n)["cases"]) == set(json.loads(cdp.PLAN.read_bytes())["source_fixture_ids"])
    assert read(1)["sources"] == read(2)["sources"]
    assert list(reversed(read(1)["cases"])) == list(read(2)["cases"])
    assert read(2)["sampling"] == "periodic"


@pytest.mark.parametrize("n", [1, 2])
def test_management_address_and_capabilities_did_not_disappear(n):
    report = read(n)
    observed = assess(report)
    assert Counter(observed.values()) == {"mismatch": 9, "already-matched": 3}
    assert {k for k, status in observed.items() if status == "already-matched"} == {
        "sonic-lldp-show-management",
        "sonic-lldp-show-capabilities",
        "sonic-lldp-show-both",
    }
    for row in report["cases"].values():
        assert row["database_match"] and row["advertised"]
        assert row["baseline_management"] and row["management"]
        assert row["baseline_capabilities"] and row["capabilities"]
        assert row["control_name_retained"] and row["description_unchanged"]


def test_missing_control_or_bad_types_do_not_pass_as_valid_evidence():
    for key in ("control_name_seen", "database_match", "advertised"):
        report = read(2)
        report["cases"]["sonic-lldp-identity"][key] = 1
        with pytest.raises(ValueError):
            assess(report)
    for missing in ("final_control", "phase"):
        report = read(2)
        del report[missing]
        with pytest.raises(ValueError):
            assess(report)
    report = read(2)
    report["cases"].popitem()
    with pytest.raises(ValueError):
        assess(report)


def test_absence_is_meaningful_only_when_transmission_was_disabled():
    report = read(2)
    silent = dict(
        control_name_seen=True,
        database_match=True,
        advertised=False,
        baseline_management=True,
        baseline_capabilities=True,
    )
    for case in ("identity-disabled", "hide-management"):
        report["cases"]["sonic-lldp-" + case] = silent
    report["cases"]["sonic-lldp-hide-capabilities"]["capabilities"] = False
    results = assess(report)
    assert results["sonic-lldp-identity-disabled"] == "silent"
    assert results["sonic-lldp-hide-management"] == "missing-frame"
    assert results["sonic-lldp-hide-capabilities"] == "changed"


def test_disabled_advertisement_requires_an_independent_check_even_on_equal_readback():
    text = '{"LLDP":{"GLOBAL":{"enabled":"false"}}}'
    check = check_device("sonic", text, readback=text)
    assert check.comparison == "identical"
    assert not check.passed_offline_checks
    assert "sonic-lldp-daemon-delivery-and-advertisement-review-required" in check.candidate.issues


def test_runner_reuses_checked_inputs_and_fails_closed_on_changed_code(monkeypatch):
    common = cdp.arguments()
    args = run.manager_arguments(common)
    assert args[:2] == ["-I", "-c"]
    assert args[3] == common[2] and args[-1] == common[-1]
    monkeypatch.setattr(run, "GUEST_SHA", "0" * 64)
    with pytest.raises(ValueError):
        run.manager_arguments(common)
