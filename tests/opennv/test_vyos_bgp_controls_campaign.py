"""Offline VyOS BGP-control phase checks; no guest or container is started."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from opennv_rosetta import parse, translate
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]
FIXTURE = ROOT / "fixtures/captures/vyos/bgpcontrols"
SANITIZER = ROOT / "lab/vyos/sanitize-config-capture.py"
RUNNER = ROOT / "lab/vyos/run-vyos-config.exp"


def test_bgpcontrols_candidate_is_typed_and_path_valid():
    candidate = (FIXTURE / "candidate.set").read_text(encoding="utf-8")
    case = json.loads((FIXTURE / "cases.json").read_text(encoding="utf-8"))[0]
    assert set(case) == {"id", "feature", "source", "assumption", "native"}
    assert case["native"] == candidate
    assert case["feature"] == "BGP peer controls"
    assert "64512" in case["assumption"] and "reachability" in case["assumption"]
    assert len(require_valid(candidate).commands) == 15
    model = parse("vyos", candidate)
    assert parse("vyos", translate("vyos", model)) == model
    controls = model["opennv-rosetta:device"]["routing"]["bgp"]["neighbor"]
    assert len(controls) == 4
    assert not any(
        token in candidate.lower() for token in ("password", "secret", "key ", "delete ", "run ")
    )
    assert all(line.startswith("set ") and line.isprintable() for line in candidate.splitlines())


def test_bgpcontrols_frozen_live_readback_and_provenance():
    candidate = (FIXTURE / "candidate.set").read_text(encoding="utf-8")
    readback = (FIXTURE / "running-readback.set").read_text(encoding="utf-8")
    provenance = json.loads((FIXTURE / "provenance.json").read_text(encoding="utf-8"))
    digest = (FIXTURE / "vyos-iso.sha256").read_text(encoding="utf-8").split()[0]
    verification = (FIXTURE / "vyos-iso-verification.txt").read_text(encoding="utf-8")

    assert provenance["phase"] == "bgpcontrols"
    assert provenance["guest_version"] == "VyOS 2026.12.24-0014-rolling"
    assert provenance["minisign_verified"] is True
    assert provenance["commit_readback_confirmed"] is True
    assert provenance["readback_statement_count"] == 15
    assert provenance["iso_sha256"] == digest
    assert "verification succeeded" in verification
    assert len(require_valid(candidate).commands) == 15
    assert len(require_valid(readback).commands) == 15

    expected = parse("vyos", candidate)
    observed = parse("vyos", readback)
    assert observed == expected == json.loads((FIXTURE / "expected.json").read_text())
    assert parse("vyos", translate("vyos", observed)) == observed


def _raw_capture(lines: list[str]) -> str:
    return "\n".join(
        [
            "Version: VyOS 2026.12.24-0014-rolling",
            "ROSETTA_BGPCONTROLS_READBACK_START",
            "show configuration commands",
            *lines,
            "ROSETTA_BGPCONTROLS_READBACK_END",
            "",
        ]
    )


def _sanitize(scratch: Path, capture: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SANITIZER), str(scratch), str(capture), "bgpcontrols"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )


def test_bgpcontrols_sanitizer_accepts_complete_allowlisted_readback(tmp_path):
    candidate = (FIXTURE / "candidate.set").read_text(encoding="utf-8")
    expected = [line for line in candidate.splitlines() if line]
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    (scratch / "bgpcontrols.set").write_text(candidate, encoding="utf-8")
    raw = scratch / "bgpcontrols.raw.txt"
    raw.write_text(_raw_capture(expected), encoding="utf-8")

    result = _sanitize(scratch, capture)
    assert result.returncode == 0, result.stderr
    assert not raw.exists()
    assert (capture / "running-readback.set").read_text(encoding="utf-8") == candidate
    provenance = json.loads((capture / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["phase"] == "bgpcontrols"
    assert provenance["readback_statement_count"] == 15


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "wrong-release", "bad-marker"])
def test_bgpcontrols_sanitizer_fails_closed(tmp_path, mutation):
    candidate = (FIXTURE / "candidate.set").read_text(encoding="utf-8")
    expected = [line for line in candidate.splitlines() if line]
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    (scratch / "bgpcontrols.set").write_text(candidate, encoding="utf-8")
    lines = list(expected)
    source = _raw_capture(lines)
    if mutation == "missing":
        lines.pop()
        source = _raw_capture(lines)
    elif mutation == "duplicate":
        lines.append(lines[-1])
        source = _raw_capture(lines)
    elif mutation == "wrong-release":
        source = source.replace("2026.12.24-0014", "2026.12.23-0014")
    else:
        source = source.replace("ROSETTA_BGPCONTROLS_READBACK_END", "NO_END_MARKER")
    (scratch / "bgpcontrols.raw.txt").write_text(source, encoding="utf-8")

    result = _sanitize(scratch, capture)
    assert result.returncode != 0
    assert not capture.exists()
    assert (scratch / "bgpcontrols.raw.txt").exists()


FAKE_CONSOLE = r"""#!/usr/bin/env python3
import os
import sys

def prompt(label):
    print(label, end="", flush=True)
    return input()

assert prompt("VYOS login: ") == "vyos"
assert prompt("Password: ") == "DO_NOT_EXPORT"
op, cfg = "vyos@unit:~$ ", "vyos@unit# "
assert prompt(op) == "set terminal length 0"
assert prompt(op) == "configure"
candidate = [line for line in open(os.environ["VYOS_CANDIDATE"], encoding="utf-8").read().splitlines() if line]
for line in candidate:
    assert prompt(cfg) == line
assert prompt(cfg) == "commit"
assert prompt(cfg) == "run show version"
print("Version: VyOS 2026.12.24-0014-rolling")
assert prompt(cfg) == "exit"
assert prompt(op) == "show configuration commands"
for line in candidate:
    print(line)
assert prompt(op) == "sudo poweroff"
"""


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
def test_bgpcontrols_expect_phase_with_synthetic_console(tmp_path):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(FAKE_CONSOLE, encoding="utf-8")
    fake.chmod(0o700)
    (tmp_path / "vyos-password").write_text("DO_NOT_EXPORT", encoding="utf-8")
    shutil.copyfile(FIXTURE / "candidate.set", tmp_path / "bgpcontrols.set")
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "unused.iso", str(tmp_path), "bgpcontrols"],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "VYOS_CANDIDATE": str(FIXTURE / "candidate.set"),
        },
        capture_output=True,
        text=True,
        timeout=8,
    )
    assert result.returncode == 0, result.stderr
    assert "DO_NOT_EXPORT" not in result.stdout + result.stderr
    raw = tmp_path / "bgpcontrols.raw.txt"
    assert raw.exists()
    sanitized = _sanitize(tmp_path, tmp_path / "capture")
    assert sanitized.returncode == 0, sanitized.stderr
    assert not raw.exists()
    assert (tmp_path / "capture/running-readback.set").read_text(encoding="utf-8") == (
        FIXTURE / "candidate.set"
    ).read_text(encoding="utf-8")
