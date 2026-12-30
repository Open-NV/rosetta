"""Offline evidence and synthetic filter checks for the VyOS operational guest."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.vyos.packet_monitor import probe, report
from opennv_rosetta import ConfigError, parse
from opennv_rosetta.vyos_monitor_traffic import parse as parse_operation
from opennv_rosetta.vyos_monitor_traffic import render

ROOT = Path(__file__).resolve().parents[2]
PREFIX = (
    "start "
    + hashlib.sha256(Path(probe.__file__).read_bytes()).hexdigest()
    + "\nlogin\nshell\nverified\nstarted\n"
)
OK = (
    PREFIX
    + "ready\nlive-a counts 3 2 6 0\nlive-b counts 3 2 4 0\nfile-a counts 3 2 6 0\nfile-b counts 3 2 4 0\ncleaned\nexit 0\n"
)


def test_commands_are_exactly_the_four_fixed_offline_procedures():
    cases = json.loads((ROOT / "fixtures/supplements/vyos-monitor-traffic.json").read_text())[
        "cases"
    ]
    assert len(cases) == 4
    for slot, example in zip(probe.SLOTS, cases, strict=True):
        command = probe.command(slot) + "\n"
        assert command == example["native"]
        assert render(parse_operation(command)) == command
        with pytest.raises(ConfigError):
            parse("vyos", command)


def test_summary_has_no_raw_output():
    assert probe.counts(
        b"unrelated\n6 packets captured\r\n6 packets received by filter\n0 packets dropped by kernel\n"
    ) == (6, 0)
    for message in (
        b"6 packets captured\n",
        b"4 packets captured\n6 packets captured\n0 packets dropped by kernel\n",
    ):
        with pytest.raises(ValueError):
            probe.counts(message)


def test_evidence_requires_both_distinct_counts_clean_shutdown_and_no_loss():
    assert report.decode(OK, 0)["status"] == "matched"
    for bad in (
        OK.replace("2 6 0", "2 4 0"),
        OK.replace("2 4 0", "2 4 1"),
        OK.replace("counts 3 2 4 0", "file"),
    ):
        assert report.decode(bad, 0)["status"] == "partial"
    for bad in (
        OK.replace("file-b", "file-a"),
        OK.replace("3 2", "3 0"),
        OK.replace("cleaned\n", ""),
        OK + "extra\n",
        OK.replace("ready", "login"),
        OK.replace("start ", "start a"),
        OK.replace("counts", "secret"),
    ):
        with pytest.raises(ValueError):
            report.decode(bad, 0)
    assert report.decode(PREFIX + "fail preflight\nexit 1\n", 1)["status"] == "incomplete"


def test_both_direction_counts_required(tmp_path, monkeypatch):
    file = tmp_path / "frame"
    file.write_bytes(b"x" * 32)
    monkeypatch.setattr(probe, "FILE", file)

    def reply(*args):
        count = 6 if "src" not in args else 3
        return b"row\n" * count

    monkeypatch.setattr(probe, "run", reply)
    assert probe.verify_file(0)
    assert not probe.verify_file(1)
    monkeypatch.setattr(probe, "run", lambda *args: b"row\n" * (6 if "src" not in args else 2))
    assert not probe.verify_file(0)


def test_saved_trial_replays_without_any_packet_file():
    folder = ROOT / "fixtures/captures/vyos/packet-monitor/trial-1"
    assert {path.name for path in folder.iterdir()} == {"progress.txt", "provenance.json"}
    info = json.loads((folder / "provenance.json").read_bytes())
    raw = (folder / "progress.txt").read_bytes()
    assert raw == OK.encode("ascii")
    assert info["artifact_sha256"] == {"progress.txt": hashlib.sha256(raw).hexdigest()}
    assert info["host_exit_code"] == 0 and info["owned_container_removed"]
    assert not info["persistence_tested"] and not info["forwarding_tested"]
    for key, value in report.decode(raw.decode("ascii"), 0).items():
        assert info[key] == value
