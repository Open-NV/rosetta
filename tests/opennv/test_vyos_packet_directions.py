"""Prove which offline commands ran, and what the guest recorded for them."""

import hashlib
import json
from pathlib import Path

import pytest

from lab import batch
from lab.vyos.packet_directions import bundle, directions, report
from lab.vyos.packet_monitor import probe
from tools import replay_snippets

ROOT = Path(__file__).resolve().parents[2]
TRIAL = ROOT / "fixtures/captures/vyos/packet-directions/trial-1"
PROGRESS = (TRIAL / "progress.txt").read_bytes().decode("ascii")


def test_fixed_commands_and_archived_counts_match_replay():
    artifact = json.loads((TRIAL / "provenance.json").read_bytes())
    assert {p.name for p in TRIAL.iterdir()} == {"progress.txt", "provenance.json"}
    assert artifact["artifact_sha256"] == {
        "progress.txt": hashlib.sha256(PROGRESS.encode()).hexdigest()
    }
    compile(bundle.archive(), "rosetta.py", "exec")
    decoded = report.decode(PROGRESS, artifact["exit_code"])
    assert all(artifact[key] == value for key, value in decoded.items())
    assert artifact["owned_container_removed"] and decoded["cleanup"]
    assert report.counts(PROGRESS, 0) == (4, 4)
    assert [(r["captured"], r["dropped"]) for r in decoded["checks"].values()] == [
        (3, 0),
        (2, 0),
        (3, 0),
        (2, 0),
    ]
    examples = replay_snippets.select(ROOT, ["Packet capture"], [], ["vyos"])
    cases = {c["id"]: c for c in examples if c["collection"] == "monitor operations"}
    assert len(cases) == 24
    for slot in probe.SLOTS:
        case = cases["vyos-monitor-" + slot]
        assert directions.selection(slot) + "\n" == case["native"]
        assert not replay_snippets.replay(case)
        assert replay_snippets.replay(dict(case, interface_status="configured")) == [
            "interface-review"
        ]


@pytest.mark.parametrize("index,expected", [(0, 3), (1, 2)])
def test_saved_packet_check_requires_reverse_count_zero(monkeypatch, tmp_path, index, expected):
    path = tmp_path / "test.pcap"
    path.write_bytes(b"x" * 25)
    monkeypatch.setattr(probe, "FILE", path)
    peer, local, _ = directions.ENDPOINTS[index]
    src, dst = (local, peer) if index == 0 else (peer, local)
    protocol = ("icmp", "icmp6")[index]
    for reverse in (0, 1):
        outcomes = {
            (): expected,
            (protocol, "and", "src", src, "and", "dst", dst): expected,
            (protocol, "and", "src", dst, "and", "dst", src): reverse,
        }

        def fake_read(*command):
            assert command[:5] == ("tcpdump", "-nn", "-q", "-r", str(path))
            return "packet\n" * outcomes.pop(command[5:])

        monkeypatch.setattr(probe, "run", fake_read)
        assert directions.verify_direction(index) == (reverse == 0)
        assert not outcomes


@pytest.mark.parametrize(
    "before,after",
    [
        ("start ", "start 0"),
        ("live-b", "file-b"),
        ("file-a counts 3 2 3 0\n", ""),
        ("ready", "ready\nRAW-SAMPLE"),
        ("live-b counts 3 2 2 0", "live-b timeout"),
        ("cleaned\n", ""),
        ("exit 0", "exit 1"),
        ("\n", "\r\n"),
    ],
)
def test_invalid_evidence_never_counts_as_verified(before, after):
    with pytest.raises(ValueError):
        report.counts(PROGRESS.replace(before, after), 0)


def test_batch_requires_consistent_results_and_cleanup(tmp_path):
    folder = tmp_path / "captures"
    folder.mkdir()
    job = batch.Job("vyos", ("packet-directions",))
    (folder / "result.json").write_text(json.dumps(report.decode(PROGRESS, 0)))
    (folder / "progress.txt").write_text(PROGRESS)
    assert batch.case_counts(job, tmp_path) == {"passed": 4, "failed": 0}
    dropped = PROGRESS.replace("file-b counts 3 2 2 0", "file-b counts 3 2 2 1")
    (folder / "progress.txt").write_text(dropped)
    with pytest.raises(ValueError, match="disagrees"):
        batch.case_counts(job, tmp_path)
    assert report.counts(dropped, 0) == (3, 4)
    assert report.counts(PROGRESS.replace("cleaned\nexit 0", "fail cleanup\nexit 1"), 1) == (0, 4)
