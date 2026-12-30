"""Replay success and failure streams for the isolated VyOS BFD guest."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.c8000v.bfd_path import PLAN, TALLIES
from lab.vyos.bfd_static import bundle, probe, report

FIXTURES = Path(__file__).parents[2] / "fixtures"


def synthetic():
    # Reuse a measured packet series only as test input to the offline decoder.
    measured = json.loads(
        (FIXTURES / "captures/eos/bfd/static/trial-3/observations.json").read_bytes()
    )
    series = measured["packets"]["series"]
    encoded = probe.masks(probe.candidate().splitlines())
    lines = [
        "start " + hashlib.sha256(bundle.archive()).hexdigest(),
        "login",
        "shell",
        "verified",
        "started",
        "step committed",
        "read " + encoded,
    ]
    for stage, (_, _, state) in PLAN.items():
        lines.append("step " + stage)
        if state:
            data = (
                "up primary-1 primary-1 connected primary primary"
                if state == "up"
                else "down absent backup-200 connected absent backup"
            )
            lines.extend([f"state {stage} {data}"] * 2)
    for name, row in series.items():
        lines.append("row " + name + " " + ",".join(str(row[key]) for key in TALLIES))
    return lines + ["result passed", "read " + encoded, "step complete", "exit 0"]


def test_decoder_keeps_scope_and_requires_all_steps():
    lines = synthetic()
    decoded = report.decode("\n".join(lines) + "\n", 0)
    assert decoded["complete"] and decoded["reads"] == [probe.candidate().splitlines()] * 2
    for i in range(len(lines)):
        with pytest.raises(ValueError):
            report.decode("\n".join(lines[:i] + lines[i + 1 :]), 0)


def test_incomplete_commit_retains_bounded_evidence():
    lines = synthetic()[:6]
    failed = report.decode("\n".join(lines + ["fail readback", "exit 1"]), 1)
    assert failed["failure"] == "readback" and not failed["complete"] and not failed["reads"]
    with pytest.raises(ValueError):
        report.decode("\n".join(lines + ["fail unrelated", "exit 1"]), 1)


def test_missing_or_duplicate_read_and_wrong_route_are_rejected():
    lines = synthetic()
    for i, line in enumerate(lines):
        if line.startswith("read "):
            replacements = [line + ",0-0", "read 0-0", "read 0-99999"]
        elif line.startswith("state withdrawn "):
            replacements = [
                line.replace("absent backup-200", "primary-1 backup-200"),
                line.replace("200", "199"),
            ]
        else:
            continue
        for new in replacements:
            with pytest.raises((ValueError, probe.Failed)):
                report.decode("\n".join(lines[:i] + [new] + lines[i + 1 :]), 0)
