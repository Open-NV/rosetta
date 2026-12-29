"""Recheck each independent Option 82 trial with its own release boundary."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from lab.vyos.relayguard import report
from opennv_rosetta import ROOT, parse, translate
from opennv_rosetta.vyos_paths import require_valid

REPO = Path(__file__).parents[2]
ARCHIVE = REPO / "fixtures/captures/vyos"
GUARD = ARCHIVE / "relayguard"

TRIALS = {
    # trial: (runner revision, final report digest, reason, phases with readback, observations)
    1: (
        "b8495ab812199ddc2da61696127d6c19c3694336",
        "99651944ecfd7487c5b84979b10ff11cf3641f1a28c118afc140627102a6a4df",
        None,
        ("forward", "discard", "restore"),
        [(2, 3), (2, 0), (2, 3)],
    ),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def test_relay_guard_has_no_unregistered_trials():
    assert set(GUARD.iterdir()) == {GUARD / f"trial-{trial}" for trial in TRIALS}


@pytest.mark.parametrize("trial", TRIALS)
def test_relay_policy_trials(trial):
    folder = GUARD / f"trial-{trial}"
    revision, pinned, reason, phases, counts = TRIALS[trial]
    raw = (folder / "trial.json").read_bytes()
    assert digest(raw) == pinned
    data = json.loads(raw)
    assert data.pop("runner_revision") == revision
    assert len(data.pop("runner_sha256")) == 12
    assert data["schema"] == "opennv-vyos-dhcp-relay-guard/v1"
    assert data["iso"] == report.ISO
    assert data["guest"] == report.GUEST
    assert data["container"] == report.CONTAINER
    assert data["candidate_sha256"] == report.CANDIDATE_SHA256
    assert not data["physical_forwarding_asserted"] and not data["host_network_or_uplink_used"]
    start, end = data.pop("started_utc"), data.pop("ended_utc")
    assert (
        start <= datetime.fromisoformat(data["observed_utc"]).strftime("%Y-%m-%dT%H:%M:%SZ") <= end
    )
    prior = GUARD / f"trial-{trial - 1}" if trial > 1 else ARCHIVE / "relayprobe/trial-2"
    assert json.loads((prior / "trial.json").read_text())["ended_utc"] < start
    assert data["reason"] == reason
    assert data.pop("runner_exit") == int(reason is not None)
    assert (data["status"] == "pass") == (reason is None)
    original = data.pop("original_report_sha256")
    assert digest((json.dumps(data, indent=2, sort_keys=True) + "\n").encode()) == original
    assert [s["phase"] for s in data["steps"]] == list(phases[: len(counts)])
    assert [(s["untagged_requests"], s["option_82_requests"]) for s in data["steps"]] == counts
    assert {p.name for p in folder.iterdir()} == {"trial.json", *phases}
    for index, name in enumerate(phases):
        path = folder / name
        assert {p.name for p in path.iterdir()} == {"candidate.set", "running-readback.set"}
        candidate = (path / "candidate.set").read_bytes()
        assert candidate == report.candidate_bytes(name)
        readback = (path / "running-readback.set").read_text()
        if index < len(counts):
            assert digest(readback.encode()) == data["steps"][index]["readback_sha256"]
        assert require_valid(readback).valid
        model = parse("vyos", readback)
        assert parse("vyos", candidate.decode()) == model == parse("vyos", translate("vyos", model))
        mode = "forward" if name == "restore" else name
        assert model[ROOT]["dhcp-relay"]["relay"][0]["relay-agents-packets"] == mode
    if reason is None:
        assert data["last_step"] == "complete" and data["configuration_restored"] is True
        assert counts == [(2, 3), (2, 0), (2, 3)]
        assert (folder / "forward/running-readback.set").read_bytes() == (
            folder / "restore/running-readback.set"
        ).read_bytes()
