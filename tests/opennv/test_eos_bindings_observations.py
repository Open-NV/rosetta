"""Replay sanitized observations from one isolated EOS trial."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

from lab.eos.apis import probe

ROOT = Path(__file__).resolve().parents[2]
RECORDS = ROOT / "fixtures/captures/eos/bindings"
# Shared launchers evolve. Pin their exact bytes at the recorded revision.
HISTORICAL = {"lab/eos/run.sh": "f1a872dfb950cd686513ebb90bf1fc5eacff825a14c0e45a01d42b2e81c948a4"}


def test_artifact_identity_and_observations():
    raw = (RECORDS / "provenance.json").read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "447b2fb2143cd529070f4c6b4004a5e565a6f60029f3338c99051553dbbe0531"
    )
    info = json.loads(raw)
    assert info["runner_revision"] == "cdcd2fe0a56b97b752b9ae2a9dbff0f9b12da5ad"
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
    trial = json.loads((RECORDS / "observations.json").read_text())
    assert trial["plan_sha256"] == probe.signature(probe.BINDINGS)
    assert trial["preflight"] is trial["complete"] is True
    assert list(trial["phases"]) == list(probe.BINDINGS)
    start = [0, 4, 5, 7, 6, 8, 9, 10, 11, 13, 12, 14, 15, 17, 16, 18, 1, 2, 3]
    expected = {
        "access": start,
        "parallel": start[:3] + [23] + start[3:],
        "resumed": start,
        "profiles": start[:3] + [26] + start[3:13] + [25] + start[13:],
    }
    for phase, paths in probe.BINDINGS.items():
        row = trial["phases"][phase]
        results = [["prompt", len(path)] for path in paths]
        if phase == "parallel":
            results[:2] = [["diagnostic", 1], ["diagnostic", 1]]
        assert row["results"] == results
        cfg = (RECORDS / f"{phase}.cfg").read_text()
        for when in ("immediate", "repeat"):
            snapshot = row[when]
            assert probe.selected(snapshot, probe.BINDING_PLAN) == cfg
            assert snapshot["indices"] == expected[phase]
            assert snapshot["duplicates"] == snapshot["unexpected"] == 0
            assert probe.project(cfg, probe.BINDING_PLAN) == {
                k: v for k, v in snapshot.items() if k != "status"
            }
            assert snapshot["status"][probe.HTTPS] == {"enabled": "no", "servers": []}
        status = row["repeat"]["status"]
        assert status[probe.SSH]["servers"] == [[10830, "LAB-API"]]
        assert status[probe.GNMI] == (
            {"enabled": "yes", "servers": [[16030, "LAB-API"]]}
            if phase in {"access", "resumed"}
            else {"enabled": "no", "servers": []}
        )
        assert "LABSSH2" not in cfg and "LABHTTPS2" not in cfg
    assert (RECORDS / "access.cfg").read_bytes() == (RECORDS / "resumed.cfg").read_bytes()
