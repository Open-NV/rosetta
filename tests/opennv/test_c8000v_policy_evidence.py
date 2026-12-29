"""Replay the recorded, scoped autonomous Catalyst policy trial."""

import json
from datetime import datetime
from hashlib import sha256
from pathlib import Path

import pytest

from lab.c8000v import replay_policy
from opennv_rosetta import check_device

BASE = Path(__file__).resolve().parents[2]
OUT = BASE / "fixtures/captures/iosxe/c8000v-policy"
RAW = (OUT / "readback.txt").read_bytes()


def test_policy_capture_image_and_scope():
    raw = (OUT / "trial-1.json").read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "949ae70a671dd0c8ee64b305501978d655bb158ead18ab4e8c23f370631443cf"
    )
    trial = json.loads(raw)
    previous = json.loads((OUT.parent / "c8000v-track/trial-1.json").read_text())
    for key in ("platform", "release", "image", "image_sha512", "source", "emulator", "resources"):
        assert trial[key] == previous[key]
    assert trial["release"] == "17.18.5"
    assert trial["runner_revision"] == "a9cd94a254df4cc805e4fecf6e8b3339a765ad5a"
    assert datetime.fromisoformat(trial["started_utc"]) < datetime.fromisoformat(
        trial["finished_utc"]
    )
    assert trial["status"] == "complete" and trial["candidate_lines"] == 18
    assert BASE / trial["candidate"] == replay_policy.SOURCE
    assert trial["runner_sha256"][trial["candidate"]] == replay_policy.DIGEST
    for key in (
        "policy_attached",
        "peer_tested",
        "route_selection_tested",
        "forwarding_tested",
        "persistence_tested",
        "restart_tested",
    ):
        assert trial[key] is False


def test_policy_observation_positions_and_parent_scope():
    trial = json.loads((OUT / "trial-1.json").read_text())
    assert trial["evidence"] == "readback.txt"
    assert (
        sha256(RAW).hexdigest()
        == trial["readback_sha256"]
        == "23d76428d83bc2a75e877f8a86f2aec0785f0c1a55ecab722e521bd18db71b1d"
    )
    data = replay_policy.verify(RAW)
    assert data["scope"] == trial["readback_scope"] == "complete"
    assert data["commands"] == trial["command_results"] == ["accepted"] * 18
    ids = (7, 8, 5, 6, 1, 2, 3, 4, 15, 16, 17, 18, 9, 10, 11, 12, 13, 14)
    assert data["observed"] == [(i, "uppercase" if i in (3, 4) else "exact") for i in ids]
    assert trial["observed"] == [{"line": i, "spelling": style} for i, style in data["observed"]]
    assert replay_policy.matched(data) is trial["readback_verified"] is True
    observed = replay_policy.selected_config(data)
    assert observed.count("2001:DB8:1200::/48") == 2
    assert (
        check_device("iosxe", replay_policy.SOURCE.read_text(), readback=observed).comparison
        == "equivalent-model"
    )


@pytest.mark.parametrize(
    "old,new",
    [
        (b"observed 5 exact\nobserved 6 exact", b"observed 6 exact\nobserved 5 exact"),
        (b"observed 7 exact\nobserved 8 exact", b"observed 8 exact\nobserved 7 exact"),
        (b"observed 17 exact\n", b""),
        (b"observed 15 exact", b"observed 9 exact"),
        (b"scope complete", b"scope unexpected"),
        (b"command 18 accepted", b"command 18 rejected-invalid-input"),
    ],
)
def test_missing_or_changed_observation_never_becomes_a_native_capture(old, new):
    assert old in RAW
    data = replay_policy.verify(RAW.replace(old, new))
    assert not replay_policy.matched(data)
    with pytest.raises(ValueError):
        replay_policy.selected_config(data)


@pytest.mark.parametrize(
    "changed",
    [
        RAW + b"unfiltered\n",
        RAW.replace(b"5 exact", b"5 uppercase"),
        RAW.replace(b"accepted", b"unknown", 1),
        RAW.replace(b"observed 5", b"observed 19"),
        RAW.replace(b"command 3 accepted", b"command 3 skipped-after-failure"),
        RAW.replace(b"command 3 accepted", b"command 3 rejected-invalid-input"),
        RAW.replace(b"scope complete", b"scope incomplete"),
    ],
)
def test_malformed_or_contradictory_records_fail(changed):
    with pytest.raises(ValueError):
        replay_policy.verify(changed)
