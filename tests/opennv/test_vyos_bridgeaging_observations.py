"""Replay sanitized observations from one isolated VyOS trial."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path

from lab.vyos.bridgeaging import bundle, probe, report
from opennv_rosetta import check_device


def readback(info, records):
    row = json.loads((records / "trial.json").read_bytes())
    when = datetime.fromisoformat(row.pop("capture_time_utc"))
    assert (
        datetime.fromisoformat(info["started_utc"])
        <= when
        < datetime.fromisoformat(info["finished_utc"]) + timedelta(seconds=1)
    )
    raw = (records / row["readback"]).read_text("ascii")
    assert sha256(raw.encode()).hexdigest() == row["readback_sha256"]
    check = check_device("vyos", probe.CANDIDATE, readback=raw)
    assert check.comparison == "equivalent-model"
    assert len(check.candidate.unresolved) == 2
    assert all(r.code == "bridge-member-interface" for r in check.candidate.unresolved)
    quotes = probe.encode_readback(raw.splitlines())
    assert report.decode_mask(quotes) == raw
    assert quotes == "32,32,0,32,32,32,0"
    assert row["user_hz"] == 100
    for name, age in (("br50", 10), ("br51", 300), ("br52", 0)):
        event = row["evidence"][name]
        assert event["aging_seconds"] == age
        assert event["sysfs_clock_t"] == 100 * age and event["user_hz"] == 100
    return row


ROOT = Path(__file__).resolve().parents[2]

HISTORICAL = {
    "lab/vyos/run.sh": "a7a8c407119e1b6fb49e34d0d842416bbbbfdb0d31aa19992d4cec24d099a4de",
    "lab/vyos/run-container.sh": "132d2fb9571c5a809e31f0d5e3aa84b5d5f696515f03e499413b72d79be9d361",
    "lab/vyos/run-container.py": "d84a69b9d43102860e2a43c70ab2c849a9fb88715ab548c78c99f1e501f50023",
    "lab/vyos/macsec/run.exp": "833fe5b34979645705068b0af877da8252a2f0eceda042c58c50a545f18665f0",
}


def archived(folder, revision, pin, *, previous=False):
    records = ROOT / "fixtures/captures/vyos" / folder
    raw = (records / "provenance.json").read_bytes()
    assert sha256(raw).hexdigest() == pin
    info = json.loads(raw)
    assert info["runner_revision"] == revision
    runner = dict(HISTORICAL)
    if previous:
        runner["lab/vyos/bridgeaging/probe.py"] = (
            "39f86fe24800e08a78202c0f702ba176c237eb60868058d93667f7e6018d51c4"
        )
    for path, digest in info["runner_sha256"].items():
        assert digest == (
            runner[path] if path in runner else sha256((ROOT / path).read_bytes()).hexdigest()
        )
    assert {
        path.name: sha256(path.read_bytes()).hexdigest()
        for path in records.iterdir()
        if path.name != "provenance.json"
    } == info["artifact_sha256"]
    return readback(info, records), records


def test_incomplete_bridge_trial():
    row, records = archived(
        "bridgeaging-trial-1",
        "db68ba2d5222a20e4c4eaf465ef099dea5c5a9c1",
        "b2282b67f0584ad18ef150ace8fe8cbabadf37a4d6afb8ba18e555883063e9af",
        previous=True,
    )
    assert (records / "candidate.set").read_text("ascii") == probe.CANDIDATE
    assert row["status"] == "incomplete" and row["exit_code"] == 1 and row["reason"] == "fdb"
    assert row["last_step"] == "ping"
    assert not any("fdb" in item for item in row["evidence"].values())


def test_complete_bridge_trial():
    row, records = archived(
        "bridgeaging",
        "e9aeee249f6f523e147fba4857f4c24bcb0a3c8e",
        "a4cd49553bfe48f317ac91f86f69a1196eec52427d18f457a575d37f1ab30382",
        previous=False,
    )
    assert row["status"] == "matched" and row["exit_code"] == 0 and row["last_step"] == "complete"
    assert row["evidence"]["br50"]["fdb"] == "aged_out"
    assert row["evidence"]["br50"]["elapsed_ms"] == 15688
    assert "fdb" not in row["evidence"]["br51"]
    assert row["evidence"]["br52"]["fdb"] == "absent"
    rows = [
        "start " + sha256(bundle.archive()).hexdigest(),
        "login",
        "shell",
        "verified",
        "started",
        "ROSETTA_PREFLIGHT",
        "ROSETTA_SET_OK",
        "ROSETTA_COMMITTED",
        "ROSETTA_READBACK 32,32,0,32,32,32,0",
        "ROSETTA_TOPOLOGY",
        "ROSETTA_CLOCK 100",
        "ROSETTA_SYSFS 50 10 1000 100",
        "ROSETTA_SYSFS 51 300 30000 100",
        "ROSETTA_SYSFS 52 0 0 100",
        "ROSETTA_PING 50 1",
        "ROSETTA_FDB 50 present",
        "ROSETTA_AGED 50 absent 15688",
        "ROSETTA_PING 52 1",
        "ROSETTA_FDB 52 absent",
        "ROSETTA_CLEANUP",
        "ROSETTA_COMPLETE",
        "exit 0",
    ]
    assert report.decode("\n".join(rows), 0) == (
        row,
        {"running-readback.set": (records / "running-readback.set").read_text("ascii")},
    )
