"""Replay recorded peer behavior and verify what was actually tested."""

import csv
import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from lab.batch import Job, case_counts
from lab.discovery.check import issues, vyos_counts
from lab.sonic.cdp.run import IMAGE, PLAN
from lab.vyos.cdp_wire import probe
from opennv_rosetta import parse, translate
from opennv_rosetta.device_check import check_device
from opennv_rosetta.vyos_paths import require_valid

BASE = Path(__file__).resolve().parents[2]
OBS = BASE / "fixtures/captures/discovery"
WIRE = BASE / "lab/vyos/cdp_wire"


def load(name):
    return json.loads((OBS / (name + ".json")).read_bytes())


def test_captured_trials_are_distinct_and_only_completed_trials_are_scored():
    provenance = load("provenance")
    assert provenance["sonic"]["image_config_id"] == IMAGE
    assert provenance["vyos"]["artifact_sha256"] in (WIRE.parent / "run-container.sh").read_text()
    trials = provenance["trials"]
    assert [(r["file"], r["exit_status"]) for r in trials] == [
        ("sonic-1.json", 0),
        ("vyos-1.json", 2),
        ("vyos-2.json", 0),
    ]
    for row in trials:
        assert datetime.fromisoformat(row["started_utc"]) < datetime.fromisoformat(
            row["finished_utc"]
        )
        assert hashlib.sha256((OBS / row["file"]).read_bytes()).hexdigest() == row["sha256"]
        assert len(row["runner_revision"]) == 40
        for path in ("lab/discovery/cdp.py", "lab/discovery/exchange.py"):
            assert (
                hashlib.sha256((BASE / path).read_bytes()).hexdigest() == row["runner_sha256"][path]
            )
    first = load("vyos-1")
    assert first["error"] == "readback"
    assert set(first["observations"]) == {"plain", "version2", "version1"}
    with pytest.raises(ValueError):
        issues(first)
    for name in ("sonic-1", "vyos-2"):
        assert issues(load(name)) == []


def test_sonic_templates_preserve_the_gap_between_database_storage_and_service_delivery():
    evidence = load("sonic-1")
    ids = json.loads(PLAN.read_bytes())["source_fixture_ids"]
    assert len(ids) == 12
    assert evidence["template_matches_baseline"] == dict.fromkeys(ids, True)
    assert evidence["monitor_root"] == dict.fromkeys(probe.STEPS, True)
    examples = json.loads((BASE / "fixtures/research/sonic.json").read_bytes())
    for sample in (item for item in examples if item["id"] in ids):
        check = check_device("sonic", sample["native"])
        assert check.candidate.round_trip
        assert (
            "sonic-lldp-daemon-delivery-and-advertisement-review-required" in check.candidate.issues
        )
    with (BASE / "inventory/gaps.csv").open() as f:
        row = next(
            r for r in csv.DictReader(f) if (r["platform"], r["feature"]) == ("sonic", "CDP")
        )
    assert row["lab_plan"] == "P" and row["primary_case"] == "missing"
    assert "local-control-plane" in row["local_observations"]


def test_vyos_command_files_are_the_actual_probe_inputs():
    for name, lines in {
        "plain": probe.PORT + "\n",
        "enabled": probe.PORT + "\n" + probe.CDP + "\n",
        "med": probe.MED,
    }.items():
        assert (WIRE / (name + ".set")).read_text() == lines
        require_valid(lines)
        model = parse("vyos", lines)
        assert parse("vyos", translate("vyos", model)) == model
    assert set(check_device("vyos", probe.MED).candidate.issues) >= {
        "vyos-lldp-management-address-assignment-review-required",
        "vyos-lldp-med-location-and-advertisement-review-required",
    }


def test_protocol_failures_do_not_cancel_each_other():
    report = load("sonic-1")
    obs = report["observations"]
    obs["plain"]["before"]["lldp"] = 0
    obs["version2"]["after"]["v1"] = 1
    obs["version1"]["still_present"] = True
    obs["removed"]["learned"] = True
    assert issues(report) == [
        "plain-missing-lldp-control",
        "version2-after-unexpected-versions",
        "version1-did-not-expire",
        "removed-neighbor-mismatch",
    ]


@pytest.mark.parametrize("field,value", [("age_seconds", 21), ("learned", 1), ("still_present", 0)])
def test_discovery_rejects_short_aging_or_invalid_flags(field, value):
    report = load("sonic-1")
    report["observations"]["version1"][field] = value
    with pytest.raises(ValueError):
        issues(report)


def test_vyos_untrusted_or_inconsistent_results_are_not_successes(tmp_path):
    job = Job("vyos", ("cdp-wire",))
    captures = tmp_path / "captures"
    captures.mkdir()
    report = load("vyos-2")
    out = captures / "observation.json"
    out.write_text(json.dumps(report))
    assert case_counts(job, tmp_path) == vyos_counts(report)
    for field, value in (
        ("archive_sha256", "0" * 64),
        ("readbacks", []),
        ("rollback", "unknown"),
        ("location_and_management", "unknown"),
    ):
        out.write_text(json.dumps({**report, field: value}))
        with pytest.raises(ValueError):
            case_counts(job, tmp_path)


def test_vyos_retains_the_empty_container_without_enabling_cdp():
    from opennv_rosetta import ROOT, ConfigError
    from opennv_rosetta.openconfig import to_openconfig

    report = load("vyos-2")
    assert vyos_counts(report) == {
        "passed": 5,
        "failed": 1,
        "rollback": "empty-parent",
        "location_and_management": "exact",
        "protocol_issues": [],
    }
    plain = (WIRE / "plain.set").read_text()
    restored = (WIRE / "restored.set").read_text()
    require_valid(restored)
    assert probe.classify([], [tuple(s.split()) for s in restored.splitlines()]) == "empty-parent"
    model = parse("vyos", restored)
    system = model[ROOT]["system"]["config"]
    assert system["vyos-lldp-legacy-parent"] is True and "vyos-lldp-cdp" not in system
    assert sorted(translate("vyos", model).splitlines()) == sorted(restored.splitlines())
    assert check_device("vyos", plain, readback=restored).comparison == "different"
    with pytest.raises(ConfigError):
        parse("vyos", restored + probe.CDP + "\n")
    with pytest.raises(ConfigError):
        translate("sonic", model)
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="vyos")
    system["vyos-lldp-cdp"] = True
    with pytest.raises(ConfigError):
        translate("vyos", model)


def test_exact_rollback_and_changed_options_are_scored_separately():
    report = load("vyos-2")
    report["rollback"] = "clean"
    report["readbacks"].append("removed")
    assert vyos_counts(report)["passed"] == 6
    report["location_and_management"] = "changed"
    assert vyos_counts(report)["failed"] == 1
    report["observations"]["removed"]["learned"] = True
    assert vyos_counts(report)["failed"] == 2
