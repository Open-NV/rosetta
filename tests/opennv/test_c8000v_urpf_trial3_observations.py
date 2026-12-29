"""Replay sanitized observations from one isolated autonomous IOS XE trial."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

from lab.c8000v.history import URPF_SHARED_RUNNERS
from lab.c8000v.replay_urpf import PROBES

ROOT = Path(__file__).resolve().parents[2]
RECORDS = ROOT / "fixtures/captures/iosxe/c8000v-urpf-trial-3"
# Shared launchers evolve. Pin their exact bytes at the recorded revision.
HISTORICAL = {
    **URPF_SHARED_RUNNERS,
    "lab/c8000v/run-c8000v-urpf.exp": "4f91179c8cfd9af28f2d9154fe76f8ffb19b8d1701937d0da6c3e3f32138142d",
}


def test_artifact_identity_and_observations():
    raw = (RECORDS / "provenance.json").read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "717d4b55c534cbeda10002fb732b6e8f102fdfc96c6bc40d5c5c83ba86cdc73a"
    )
    info = json.loads(raw)
    assert info["runner_revision"] == "80a1b110a1dd9e580cd6b4c280156c3fe3e30f9c"
    for path, digest in info["runner_sha256"].items():
        assert digest == (
            HISTORICAL[path]
            if path in HISTORICAL
            else sha256((ROOT / path).read_bytes()).hexdigest()
        )
    assert {
        path.name: sha256(path.read_bytes()).hexdigest()
        for path in RECORDS.iterdir()
        if path.name != "provenance.json"
    } == info["artifact_sha256"]
    assert info["status"] == "incomplete" and info["exit_code"] == 1
    assert not info["verified_full_scope"] and not info["selected_lines"]
    assert info["command_results"] == dict.fromkeys(PROBES, "confirmed")
    assert info["error"] == "C8000V uRPF rejected data before the running-config frame"
    assert not info["artifact_sha256"]
