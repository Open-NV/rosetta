"""Replay sanitized observations from one isolated autonomous IOS XE trial."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

from lab.c8000v.history import URPF_SHARED_RUNNERS
from lab.c8000v.replay_urpf import PROBES

ROOT = Path(__file__).resolve().parents[2]
RECORDS = ROOT / "fixtures/captures/iosxe/c8000v-urpf-trial-2"
# Shared launchers evolve. Pin their exact bytes at the recorded revision.
HISTORICAL = {
    **URPF_SHARED_RUNNERS,
    "lab/c8000v/run-c8000v-urpf.exp": "32071d5ce63a00a7009c1df39c6a4e63e4be2608c9ff3a5eb8e15358a494c16e",
}


def test_artifact_identity_and_observations():
    raw = (RECORDS / "provenance.json").read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "7d22028c9c5bff72aab92ca6c70d86351d2c412edfb213e4f2d1ee2ec0f761f6"
    )
    info = json.loads(raw)
    assert info["runner_revision"] == "13e80941313017f57b63012e8a1ac69e589fa86d"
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
    assert info["error"] == "C8000V uRPF rejected an unframed IPv6 ACL readback line"
    assert not info["artifact_sha256"]
