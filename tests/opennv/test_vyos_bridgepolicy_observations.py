"""Replay sanitized observations from one isolated VyOS trial."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path

from lab.vyos.bridgepolicy import bundle, probe, report
from opennv_rosetta import check_device


def verify_trial(folder, window):
    trial = json.loads((folder / "trial.json").read_bytes())
    observed = datetime.fromisoformat(trial.pop("capture_time_utc"))
    assert (
        datetime.fromisoformat(window["started_utc"])
        <= observed
        < datetime.fromisoformat(window["finished_utc"]) + timedelta(seconds=1)
    )
    actual = (folder / "running-readback.set").read_text("ascii")
    mask = probe.encode_readback(actual.splitlines())
    assert check_device("vyos", probe.CANDIDATE, readback=actual).comparison == "equivalent-model"
    rows = [
        "start " + sha256(bundle.archive()).hexdigest(),
        "login",
        "shell",
        "verified",
        "started",
        "preflight",
        "set_ok",
        "committed",
        "readback " + mask,
        "topology",
        "arp 1 1",
    ]
    for direction, counts in (("a", "1 1 0 0"), ("b", "1 1 1 1")):
        for case, number in (
            ("control_before", 1),
            ("allow", 1),
            ("drop", 0),
            ("control_after", 1),
        ):
            rows.append(f"flow {direction} {case} {number}")
        rows.append(f"counters {direction} {counts}")
    rows.extend(["cleanup", "complete", "exit 0", ""])
    assert report.decode("\n".join(rows), 0) == (trial, {"running-readback.set": actual})
    assert trial["status"] == "matched"
    return ["running-readback.set", "trial.json"]


ROOT = Path(__file__).resolve().parents[2]
RECORDS = ROOT / "fixtures/captures/vyos/bridgepolicy"
# Shared launchers evolve. Pin their exact bytes at the recorded revision.
HISTORICAL = {
    "lab/vyos/run.sh": "9bdf4da06e478c7cdc51c3689a3a8eaa5f13502d22a8026b426f5cd881902fa3",
    "lab/vyos/run-container.sh": "be9ac682ce03553700f259d7f73d14db7e8c388977efc331681837d613368e0b",
    "lab/vyos/run-container.py": "8d6796616f3d7136035f1a5d7292d9735955736ebf0b409bc91abed9effa90ce",
    "lab/vyos/macsec/run.exp": "e2a4365f01b8bd536b87ae3fb11e362376e35bfceb0a4e3d9353ee1203a9de06",
}


def test_artifact_identity_and_observations():
    raw = (RECORDS / "provenance.json").read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "53fe6fe1ad930ec9e94c949e3415935167bc2cd4b86e35d030e68edd05cf9734"
    )
    info = json.loads(raw)
    assert info["runner_revision"] == "1920331597a316ca6197d7b1ec62b85b09772c7b"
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
    assert set(verify_trial(RECORDS, info)) == set(info["artifact_sha256"])
