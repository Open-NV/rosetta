"""Replay sanitized observations from one isolated EOS trial."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

from lab.eos.apis import probe

ROOT = Path(__file__).resolve().parents[2]
RECORDS = ROOT / "fixtures/captures/eos/apis"
# Shared launchers evolve. Pin their exact bytes at the recorded revision.
HISTORICAL = {
    "lab/eos/run.sh": "0882e743e5c13ac22524b6d5dd5b6b76cf99ba4334276e78fa1ce5bc7b02bdb1",
    "lab/eos/apis/probe.py": "9935f5aa71eb902f655a570d6486f27632820aff5e3c6b2fa64f6d476cdde078",
}


def test_artifact_identity_and_observations():
    raw = (RECORDS / "provenance.json").read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "bb1045abeec39fa9a70507d52322e8459ca855b9c47ba7001358336981a90df1"
    )
    info = json.loads(raw)
    assert info["runner_revision"] == "089f2dfbf4e93ff600bf63cd60dd02d330e35378"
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
    assert trial["plan_sha256"] == probe.signature(probe.PHASES)
    assert trial["preflight"] is trial["complete"] is True
    assert list(trial["phases"]) == list(probe.PHASES)
    start = [0, 4, 5, 7, 6, 8, 9, 10, 11, 13, 12, 14, 15, 17, 16, 1, 2, 3]
    changed = [{7: 18, 13: 19, 17: 20}.get(i, i) for i in start]
    expected = {
        "named": start,
        "changed": changed,
        "restored": start,
        "additional": start[:7] + [21, 22] + start[7:],
    }
    for phase, paths in probe.PHASES.items():
        row = trial["phases"][phase]
        results = [["prompt", len(path)] for path in paths]
        if phase == "additional":
            results[-1] = ["diagnostic", 1]
        assert row["results"] == results
        cfg = (RECORDS / f"{phase}.cfg").read_text()
        for when in ("immediate", "repeat"):
            snapshot = row[when]
            assert probe.selected(snapshot) == cfg
            assert snapshot["indices"] == expected[phase]
            assert snapshot["duplicates"] == snapshot["unexpected"] == 0
            assert probe.project(cfg) == {k: v for k, v in snapshot.items() if k != "status"}
            assert snapshot["status"][probe.HTTPS] == {"enabled": "no", "servers": []}
        assert "no shutdown" not in cfg
    phases = trial["phases"]
    assert phases["named"]["immediate"]["status"][probe.SSH]["enabled"] == "no"
    assert phases["named"]["repeat"]["status"][probe.SSH]["servers"] == [[10830, "LAB-API"]]
    assert phases["changed"]["immediate"]["status"][probe.GNMI]["enabled"] == "no"
    assert phases["changed"]["repeat"]["status"][probe.GNMI]["servers"] == [[16031, "LAB-API"]]
    assert phases["restored"]["repeat"]["status"][probe.GNMI]["servers"] == [[16030, "LAB-API"]]
    assert phases["additional"]["repeat"]["status"][probe.GNMI] == {
        "enabled": "unknown",
        "servers": [[16030, "LAB-API"], [16032, "default"]],
    }
    assert (RECORDS / "named.cfg").read_bytes() == (RECORDS / "restored.cfg").read_bytes()
