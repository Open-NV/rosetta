"""Replay both selected CLI readbacks and the separately observed path changes."""

import json
from hashlib import sha256
from pathlib import Path

import pytest

from lab.c8000v import bfd_path as peer
from lab.c8000v import replay_bfd_path as replay

TRIAL = Path(__file__).resolve().parents[2] / "fixtures/captures/iosxe/c8000v-bfd-static/trial-1"


def test_actual_static_bfd_projections_and_two_ethernet_paths():
    info = json.loads((TRIAL / "provenance.json").read_bytes())
    assert info["accepted_commands"] == 14
    assert info["exit_code"] == 0 and info["removed"]
    assert info["runner_sha256"][info["candidate"]] == replay.DIGEST
    assert info["artifact_sha256"] == {
        name: sha256((TRIAL / name).read_bytes()).hexdigest()
        for name in ("projection.txt", "observations.json")
    }
    raw = (TRIAL / "projection.txt").read_bytes()
    assert info["configuration_match"] and info["peer_series_match"]
    first, repeat = replay.verify(raw)
    assert first == repeat and len(first.splitlines()) == 12
    initial, one, two = replay.selected_frames(raw)
    assert initial[-2:] == [" shutdown"] * 2
    for snapshot in (one, two):
        assert all(snapshot[i] is None for i in (5, 9, 14, 15))
    observed = peer.load_report(TRIAL / "observations.json")
    peer.verify(observed)
    for phase, counts in observed.items():
        n = counts["sent"]
        assert counts["connected_return"] == counts["alternate_return"] == n
        assert counts["primary_return"] + counts["backup_return"] == n
        assert counts["single_return"] == counts["primary_return"]
        assert counts["poll"] == counts["final"]
        if phase in ("baseline", "withdrawn"):
            assert counts["backup_return"] == n
        elif phase in ("active", "recovered"):
            assert counts["single_return"] == n
    assert observed["interrupt"]["expired"] > 0
    assert observed["interrupt"]["tx"] == 0
    assert observed["withdrawn"]["tx"] == 0


@pytest.mark.parametrize(
    "phase,field,bad",
    [
        ("active", "backup", 1),
        ("withdrawn", "single", 1),
        ("withdrawn", "up", 1),
        ("withdrawn", "alternate_return", 0),
        ("recovered", "single_return", 0),
        ("interrupt", "tx", 1),
    ],
)
def test_changed_observation_cannot_establish_a_clean_transition(phase, field, bad):
    report = peer.load_report(TRIAL / "observations.json")
    report[phase][field] = bad
    with pytest.raises(ValueError):
        peer.verify(report)
