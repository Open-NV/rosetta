"""Offline checks for the isolated cEOS and SONiC cooling configuration run."""

import hashlib
import json
from pathlib import Path

import pytest

from lab import batch
from lab.eos import environment
from lab.sonic.export_campaign import canonical_input
from opennv_rosetta import ROOT, parse, translate

BASE = Path(__file__).resolve().parents[2]
CAPTURES = BASE / "fixtures/captures"
EOS = CAPTURES / "eos/environment/trial-1"


def saved():
    return json.loads((EOS / "observations.json").read_bytes())


def test_batch_replays_both_recorded_guests_and_every_sonic_input(tmp_path):
    info = json.loads((EOS / "provenance.json").read_bytes())
    assert (
        hashlib.sha256((EOS / "observations.json").read_bytes()).hexdigest()
        == info["observations_sha256"]
    )
    report = info["batch"]
    assert report["simultaneously_running"] == ["eos", "sonic"]
    assert report["observed_overlaps"] == [["eos", "sonic"]]
    assert all(row["exit_code"] == row["failed"] == 0 for row in report["results"].values())
    sonic = report["results"]["sonic"]
    eos = report["results"]["eos"]
    assert eos["passed"] == 18 and sonic["passed"] == 13
    args = ["--eos", "environment", "--plan"]
    for name in sonic["inputs"]:
        args.extend(["--sonic", name])
    jobs, _ = batch.arguments(args)
    assert len(batch.waves(jobs, 6, 2)) == 1
    assert len(batch.waves(jobs, 3, 2)) == 2
    capture = tmp_path / "captures/environment"
    capture.mkdir(parents=True)
    (capture / "observations.json").write_bytes((EOS / "observations.json").read_bytes())
    job = next(j for j in jobs if j.profile == "eos")
    assert batch.case_counts(job, tmp_path) == {"passed": 18, "failed": 0}
    plan = batch.sonic_plan(sonic["inputs"])
    assert info["sonic_image_config_id"] == plan["image_config_id"]
    assert info["sonic_artifact_sha256"] == plan["artifact_sha256"]
    assert list(info["sonic_matched_input_sha256"]) == plan["source_fixture_ids"]
    for name in sonic["inputs"]:
        section = json.loads((BASE / "lab/sonic" / name).read_bytes())
        for key in section["source_fixture_ids"]:
            file = CAPTURES / "sonic/campaigns" / section["campaign_id"] / f"{key}.json"
            original = json.loads(file.read_bytes())
            readback = original["sanitized_readback_config"]
            digest = hashlib.sha256(canonical_input(readback)).hexdigest()
            assert digest == info["sonic_matched_input_sha256"][key]


def test_each_transition_tracks_the_right_setting_and_rebuilds_the_issued_command():
    report = saved()
    assert environment.counts(report) == (18, 18)
    for (key, command, enabled), row in zip(environment.plan(), report["steps"], strict=True):
        assert row["id"] == key
        assert row["status"] == "prompt"
        model = parse("eos", command + "\n")
        assert translate("eos", model).strip() == command
        if enabled:
            assert row["reads"] == [[command], [command]]
            assert parse("eos", row["reads"][0][0] + "\n") == model
        else:
            assert row["reads"] == [[], []]
            assert "eos-environment" in model[ROOT]


def test_reset_needs_an_observed_override_and_two_clean_reads():
    report = saved()
    first, reset = report["steps"][:2]
    first["status"] = "invalid_input"
    first["reads"] = [[], []]
    labels = environment.outcomes(report)
    assert labels[first["id"]] == "invalid_input"
    assert labels[reset["id"]] == "unproven-reset"
    assert environment.counts(report) == (16, 18)
    report = saved()
    report["steps"][1]["reads"][1] = ["environment overheat action ignore"]
    labels = environment.outcomes(report)
    assert labels[reset["id"]] == "unstable"
    # A reset seen only once invalidates the starting state for the next pair.
    assert labels["overheat-no-set"] == "baseline-changed"
    assert labels["overheat-no-restore"] == "unproven-reset"
    assert environment.counts(report) == (15, 18)


@pytest.mark.parametrize("bad", ["before", "incomplete", "order", "duplicate", "unknown", "status"])
def test_malformed_or_contaminated_report_is_rejected(bad):
    report = saved()
    rows = report["steps"]
    if bad == "before":
        report["before"] = rows[0]["reads"]
    elif bad == "incomplete":
        rows.pop()
    elif bad == "order":
        rows.reverse()
    elif bad == "duplicate":
        rows[0]["reads"][0] *= 2
    elif bad == "unknown":
        rows[0]["reads"][0] = ["hostname private"]
    else:
        rows[0]["status"] = "skipped"
    with pytest.raises(ValueError):
        environment.counts(report)


def test_readback_is_bounded_and_does_not_expose_other_commands():
    command = "environment fan-speed override 100"
    text = "!\nhostname private\n!\n" + command + "\nend\n"
    assert environment.select(text) == [command]
    for bad in (
        text.removesuffix("end\n"),
        text + "hostname unexpected\n",
        text.replace(command, command + "\n" + command),
        text.replace(command, "banner motd ^C\n" + command + "\n^C"),
        text.replace("100", "81"),
    ):
        with pytest.raises(environment.CampaignError):
            environment.select(bad)
