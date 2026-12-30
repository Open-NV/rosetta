"""Replay the filtered Cisco peer trial and its separate readback and forwarding claims."""

import hashlib
import json
from pathlib import Path

from lab.c8000v import replay_rip, rip_peer

ROOT = Path(__file__).resolve().parents[2]
TRIAL = ROOT / "fixtures/captures/iosxe/c8000v-rip-peer/trial-1"


def test_rip_trial_one():
    source = (TRIAL / "provenance.json").read_bytes()
    assert (
        hashlib.sha256(source).hexdigest()
        == "9fe9b15b2bf1979c58865b1059a70cf01634925adb7181321e708a58ff821496"
    )
    meta = json.loads(source)
    assert meta["peer_checks_passed"] and meta["removed"] and not meta["managed_tested"]
    assert meta["exit_code"] == 0 and meta["status"] == "matched"
    assert set(meta["artifact_sha256"]) == {"readback.txt", "selected.cfg", "observations.json"}
    for file, expected in meta["artifact_sha256"].items():
        assert hashlib.sha256((TRIAL / file).read_bytes()).hexdigest() == expected
    assert (
        hashlib.sha256(replay_rip.SOURCE.read_bytes()).hexdigest()
        == meta["runner_sha256"][meta["candidate"]]
    )
    selected = replay_rip.verify((TRIAL / "readback.txt").read_bytes())
    assert selected.encode("ascii") == (TRIAL / "selected.cfg").read_bytes()
    report = json.loads((TRIAL / "observations.json").read_bytes())
    rip_peer.verify(report)
    assert [row["permit"] for row in report.values()] == [0, 49, 1, 0, 29]
    assert [row["exports"] for row in report.values()] == [1, 2, 1, 2, 1]
    assert all(row["connected"] == row["sent"] and not row["deny"] for row in report.values())
    assert sum(row["sent"] for row in report.values()) == 132
