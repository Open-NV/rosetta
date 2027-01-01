"""Cross-check the offline transcripts and the fixed private image experiment."""

import hashlib
import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from lab import batch
from lab.eos.transactions import probe, timed
from opennv_rosetta.eos_session import audit_eos_session, parse_eos_session, render_eos_session

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
TRIAL = FIXTURES / "captures/eos/timed-session/trial-1"
SAVED = json.loads((TRIAL / "observations.json").read_bytes())
CASES = {r["id"]: r["native"] for r in json.loads((FIXTURES / "sessions/eos.json").read_bytes())}


def test_observations_are_complete_and_tied_to_the_timer_experiment():
    meta = json.loads((TRIAL / "provenance.json").read_bytes())
    assert meta["removed"] and meta["exit_status"] == 0
    assert meta["container"]["network"] == "none"
    assert (
        meta["artifact_sha256"]["observations.json"]
        == hashlib.sha256((TRIAL / "observations.json").read_bytes()).hexdigest()
    )
    assert re.fullmatch("[a-f0-9]{40}", meta["runner_revision"])
    assert "lab/eos/transactions/timed.py" in meta["runner_sha256"]
    assert "lab/eos/transactions/probe.py" in meta["runner_sha256"]
    assert len(SAVED["stages"]) == 50
    assert set(SAVED["observations"]) == set(timed.expected())
    for record in SAVED["stages"].values():
        assert record["outcome"] == "ok"
        assert re.fullmatch("[a-f0-9]{64}", record["output_sha256"])
    assert timed.counts(SAVED) == (2, 2)
    observed = SAVED["observations"]
    assert observed["initial"] == observed["cleanup"]
    assert observed["baseline"] == observed["expire_after"]
    assert observed["expire_active"] != observed["expire_after"]
    assert observed["confirm_active"] == observed["confirm_after"] != observed["baseline"]
    assert {
        o["first"]["Ethernet7"] for k, o in observed.items() if k not in {"initial", "cleanup"}
    } == {"Ethernet7"}


@pytest.mark.parametrize("fault", ["expiry", "confirm", "neighbor", "early", "late", "incomplete"])
def test_false_success_is_rejected(fault):
    report = json.loads((TRIAL / "observations.json").read_bytes())
    observations = report["observations"]
    if fault == "expiry":
        observations["expire_after"] = observations["expire_active"]
    elif fault == "confirm":
        observations["confirm_after"] = observations["baseline"]
    elif fault == "neighbor":
        observations["expire_after"]["repeat"]["Ethernet7"] = None
    elif fault == "early":
        report["elapsed_ms"]["expire"]["after"] = 29000
    elif fault == "late":
        report["elapsed_ms"]["confirm"]["confirmed"] = 30001
    else:
        report["complete"] = False
    assert timed.counts(report) == (0, 2)


def test_lab_plan_matches_saved_transcripts_including_the_confirm_decision(tmp_path, monkeypatch):
    sent = []
    elapsed = [0.0]
    cli = SimpleNamespace(close=lambda: None)
    monkeypatch.setattr(probe, "verify_owned_container", lambda _: None)
    monkeypatch.setattr(probe, "CampaignCli", lambda *_: cli)
    monkeypatch.setattr(
        timed,
        "time",
        SimpleNamespace(
            monotonic=lambda: elapsed[0],
            sleep=lambda seconds: elapsed.__setitem__(0, elapsed[0] + seconds),
        ),
    )

    def exchange(connection, command, mode):
        assert connection is cli
        sent.append((command, mode))
        elapsed[0] += 0.01
        return "ok", "1" * 64, ""

    def read(connection, result, stage):
        result["observations"][stage] = SAVED["observations"][stage]
        return result["observations"][stage]["first"]

    monkeypatch.setattr(probe, "_exchange", exchange)
    monkeypatch.setattr(probe, "_read", read)
    out = tmp_path / "captures/timed-session/observations.json"
    out.parent.mkdir(parents=True)
    assert timed.run("f" * 64, out) == (2, 2)
    jobs, _ = batch.arguments(["--eos", "timed-session"])
    assert batch.case_counts(jobs[0], tmp_path) == {"passed": 2, "failed": 0}
    assert len(sent) == 22
    actions = [cmd for cmd, _ in sent]
    start = actions.index("configure session LAB-EXPIRE")
    second = actions.index("configure session LAB-KEEP")
    stop = actions.index("configure terminal", second)
    for key, commands in (("expiry", actions[start:second]), ("confirm", actions[second:stop])):
        native = CASES["eos-session-" + key]
        assert commands == native.splitlines()
        session = parse_eos_session(native)
        assert session.timer_seconds == SAVED["timer_seconds"]
        assert render_eos_session(session) == native


@pytest.mark.parametrize("trial", [1, 2])
def test_intervening_port_change_is_flagged_from_each_earlier_trial(trial):
    earlier = json.loads((FIXTURES / f"captures/eos/transactions/trial-{trial}.json").read_bytes())

    def selected(stage):
        state = earlier["observations"][stage]["first"]
        return "\n".join(
            f"interface {port}\n description {probe.DESCRIPTIONS[value]}"
            for port, value in state.items()
            if value
        ).encode()

    # Private test of the recorded difference. These fragments are not complete snapshots.
    baseline = selected("after_commit")
    current = selected("stale_before_commit")
    assert b"Ethernet7" in current and b"Ethernet7" not in selected("stale_after_commit")
    result = audit_eos_session(CASES["eos-session-stale"], baseline=baseline, current=current)
    assert result["running_snapshot"] == "changed"
    assert result["deployment_blocked"] and result["follow_up"] == "commit"
