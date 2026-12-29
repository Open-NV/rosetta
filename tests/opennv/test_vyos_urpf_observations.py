"""Replay sanitized observations from one isolated VyOS trial."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path

from lab.vyos.urpf import bundle, probe, report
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
    for i, (mode, received) in enumerate(
        zip(("strict", "loose", "disable", "strict"), ("3003", "3303", "3333", "3003"), strict=True)
    ):
        name = f"{i + 1}-{mode}.set"
        actual = (folder / name).read_text("ascii")
        files[name] = actual
        mask = probe.encode_readback(actual.splitlines(), mode)
        assert mask == "32,32,32,32,0,0,64,64"
        assert (
            check_device("vyos", probe.candidate(mode), readback=actual).comparison
            == "equivalent-model"
        )
        rows.extend([f"readback {i} {mask}", f"udp {i} 4 {received}", f"udp {i} 6 {received}"])
    rows.extend(["complete", "exit 0", ""])
    decoded, restored = report.decode("\n".join(rows), 0)
    # This replay uses the shared guest library after a later addition.
    # Independently pin the historic guest bundle and compare all observations.
    assert (
        trial.pop("probe_sha256")
        == "6bedb1c678c71d34b035f653f3d675519cc7f87230cea9ae43b8a077b9cdd98d"
    )
    assert decoded.pop("probe_sha256") == sha256(bundle.archive()).hexdigest()
    assert (decoded, restored) == (trial, files)
    assert trial["status"] == "matched"
    tests = [t for state in trial["states"] for flow in state["flows"] for t in flow["tests"]]
    assert sum(t["sent"] for t in tests) == 96
    assert sum(t["received"] for t in tests) == 66
    return [*files, "trial.json"]


ROOT = Path(__file__).resolve().parents[2]
RECORDS = ROOT / "fixtures/captures/vyos/urpf"
# Shared launchers evolve. Pin their exact bytes at the recorded revision.
HISTORICAL = {
    "lab/vyos/run.sh": "af4fe37a48d20ebc955cc0bc0ca81cc82d5b76b492a9ad8cde7836bc196fa273",
    "lab/vyos/run-container.sh": "750769940883df31b785b58e4657cd0f358d8990d32d3ad0e2553d7a1c05d2b7",
    "lab/vyos/run-container.py": "cf0a3d3b0c39d2b9bf5592b36e10e1c6f3183f35e03f9df3d12aa3fee5600745",
    "lab/vyos/macsec/run.exp": "9de8aa5e4ee4920916ec2fe78032d87ee2a9ba1e71229343dc15b39bd1d17f44",
    "lab/vyos/urpf/probe.py": "563bc6bdf38fb254016280c98e0af643980e4bea567bc6819eaf3e2199a41682",
    "lab/vyos/urpf/report.py": "56f2962ccd6f051eb5daab3cf9b30f0a72cf5e36268b9d5e436aa9450c048134",
}


def test_artifact_identity_and_observations():
    raw = (RECORDS / "provenance.json").read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "ed76b70ae6b05046063ac71a533cb06c8043f8b04f94e758752da2e27f5c80d5"
    )
    info = json.loads(raw)
    assert info["runner_revision"] == "38be440e8a91d9b03a9e5ed84417372d4d774515"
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
