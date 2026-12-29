"""Replay sanitized observations from one isolated VyOS trial."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path

from lab.vyos.rpfpolicy import bundle, probe, report
from opennv_rosetta.device_check import check_device


def verify_trial(folder, window):
    trial = json.loads((folder / "trial.json").read_bytes())
    observed = datetime.fromisoformat(trial.pop("capture_time_utc"))
    assert (
        datetime.fromisoformat(window["started_utc"])
        <= observed
        < datetime.fromisoformat(window["finished_utc"]) + timedelta(seconds=1)
    )
    rows = [
        "start " + sha256(bundle.archive()).hexdigest(),
        "login",
        "shell",
        "verified",
        "started",
    ]
    files = {}
    counts = (("3003", "3003"), ("3303", "3003"), ("3003", "3303"), ("3333", "3333"))
    for i, (mode, (v4, v6)) in enumerate(
        zip(("global", "override", "swapped", "off"), counts, strict=True)
    ):
        name = f"{i + 1}-{mode}.set"
        actual = (folder / name).read_text("ascii")
        files[name] = actual
        mask = probe.encode_readback(actual.splitlines(), mode)
        assert mask == "32,32,32,32,0,0,16,16,64,64"
        assert (
            check_device("vyos", probe.candidate(mode), readback=actual).comparison
            == "equivalent-model"
        )
        rows.extend([f"readback {i} {mask}", f"udp {i} 4 {v4}", f"udp {i} 6 {v6}"])
    rows.extend(["complete", "exit 0", ""])
    assert report.decode("\n".join(rows), 0) == (trial, files)
    assert trial["status"] == "matched"
    tests = [t for state in trial["states"] for flow in state["flows"] for t in flow["tests"]]
    assert sum(t["sent"] for t in tests) == 96
    assert sum(t["received"] for t in tests) == 66
    return [*files, "trial.json"]


ROOT = Path(__file__).resolve().parents[2]
RECORDS = ROOT / "fixtures/captures/vyos/rpfpolicy"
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
        == "ff5a6f0d1aac41e2e2f89d99427e8f1ea6c33a964816adbdb506c0e08952d9f2"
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
