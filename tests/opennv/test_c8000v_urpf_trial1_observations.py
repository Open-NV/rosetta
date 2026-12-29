"""Replay sanitized observations from one isolated autonomous IOS XE trial."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

import pytest

from lab.c8000v import replay_urpf as replay
from lab.c8000v.history import URPF_SHARED_RUNNERS
from opennv_rosetta import ConfigError, check_device


def verify_unframed_acl(raw):
    # Never synthesize the absent ACL header. Pin the incomplete body and
    # compare just the two independently observed interface blocks.
    with pytest.raises(ConfigError, match="canonical readback is absent"):
        replay.verify(raw)
    expected = dict.fromkeys(replay.PROBES, "confirmed")
    lines = raw.decode("ascii").splitlines()
    offset = lines.index(replay.OUTPUT) + 1
    assert lines[:offset] == [
        *(f"Probe {k} confirmed" for k in expected),
        replay.INPUT,
        *replay.input_commands(expected),
        "terminal length 0",
        "terminal width 512",
        replay.OUTPUT,
    ]
    assert lines[offset] == replay.SEQUENCED
    actual = lines[offset + 1 :]
    assert len(actual) == 12
    for i in (0, 6):
        block = actual[i : i + 6]
        start = 2 + i
        assert block[0] == replay.READBACK_ORDER[start]
        assert set(block) == set(replay.READBACK_ORDER[start : start + 6])
    source = replay.SOURCE.read_text("ascii").splitlines()[3:]
    result = check_device("iosxe", "\n".join(source) + "\n", readback="\n".join(actual) + "\n")
    assert result.comparison == "equivalent-model"
    assert result.readback.unresolved
    return expected


ROOT = Path(__file__).resolve().parents[2]
RECORDS = ROOT / "fixtures/captures/iosxe/c8000v-urpf-trial-1"
# Shared launchers evolve. Pin their exact bytes at the recorded revision.
HISTORICAL = {
    **URPF_SHARED_RUNNERS,
    "lab/c8000v/run-c8000v-urpf.exp": "937d955cfa56bb9ff3e6b531e0eca3848315ea78e2fd5d2f22e1bf297f36e5d3",
}


def test_artifact_identity_and_observations():
    raw = (RECORDS / "provenance.json").read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "7d0923e0d92974162ca719ad0d50e99ab5040f69aef2e42a6e70562970cc6542"
    )
    info = json.loads(raw)
    assert info["runner_revision"] == "13ab904f94006cd63eac18d4431b17b810ac0121"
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
    assert not info["verified_full_scope"] and info["missing"] == ["ACL header"]
    assert info["command_results"] == verify_unframed_acl((RECORDS / "readback.txt").read_bytes())
