"""Replay sanitized observations from one isolated autonomous IOS XE trial."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

from lab.c8000v.history import URPF_SHARED_RUNNERS
from lab.c8000v.replay_urpf import PROBES

ROOT = Path(__file__).resolve().parents[2]
RECORDS = ROOT / "fixtures/captures/iosxe/c8000v-urpf-trial-4"
# Shared launchers evolve. Pin their exact bytes at the recorded revision.
HISTORICAL = URPF_SHARED_RUNNERS


def test_artifact_identity_and_observations():
    raw = (RECORDS / "provenance.json").read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "6a95b8fb9bc9d79e7180a4d3aadae56a83c68bc944112813d02f6aec2c5eea3b"
    )
    info = json.loads(raw)
    assert info["runner_revision"] == "d7b1c82759fe5f5bf537c6a3028cc6e4fb238fbc"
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
    assert info["error"] == "C8000V stage: unexpected ACL section content at row 0"
    assert not info["artifact_sha256"]
