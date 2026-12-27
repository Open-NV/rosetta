"""Offline OSPFv3 candidate and sanitized readback checks."""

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
FIXTURE = ROOT / "fixtures/captures/vyos/ospfv3"
SANITIZER = ROOT / "lab/vyos/sanitize-config-capture.py"
RUNNER = ROOT / "lab/vyos/run-vyos-config.exp"


def test_ospfv3_fixture_matches_pinned_paths_and_typed_model():
    candidate = (FIXTURE / "candidate.set").read_text(encoding="utf-8")
    cases = json.loads((FIXTURE / "cases.json").read_text(encoding="utf-8"))
    expected = json.loads((FIXTURE / "expected.json").read_text(encoding="utf-8"))
    assert len(cases) == 1
    case = cases[0]
    assert set(case) == {"id", "feature", "source", "assumption", "native"}
    assert case["id"] == "vyos-ospfv3-basic-ipv6-link"
    assert case["feature"] == "OSPFv3"
    assert case["source"] == "https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html"
    assert case["native"] + "\n" == candidate
    assert len(require_valid(candidate).commands) == 5
    assert all(line.startswith("set ") for line in candidate.splitlines())
    assert not any(word in candidate for word in ("delete ", "run ", "password", "key "))

    model = parse("vyos", candidate)
    assert model == expected
    rendered = translate("vyos", model)
    assert parse("vyos", rendered) == model
    assert require_valid(rendered).valid


def test_ospfv3_frozen_live_readback_and_provenance():
    candidate = (FIXTURE / "candidate.set").read_text(encoding="utf-8")
    readback = (FIXTURE / "running-readback.set").read_text(encoding="utf-8")
    provenance = json.loads((FIXTURE / "provenance.json").read_text(encoding="utf-8"))
    digest = (FIXTURE / "vyos-iso.sha256").read_text(encoding="utf-8").split()[0]
    verification = (FIXTURE / "vyos-iso-verification.txt").read_text(encoding="utf-8")

    assert provenance["phase"] == "ospfv3"
    assert provenance["guest_version"] == "VyOS 2026.12.24-0014-rolling"
    assert provenance["minisign_verified"] is True
    assert provenance["commit_readback_confirmed"] is True
    assert provenance["readback_statement_count"] == 5
    assert provenance["iso_sha256"] == digest
    assert "verification succeeded" in verification
    assert len(require_valid(candidate).commands) == 5
    assert len(require_valid(readback).commands) == 5

    expected = parse("vyos", candidate)
    observed = parse("vyos", readback)
    assert observed == expected
    assert parse("vyos", translate("vyos", observed)) == observed


def _raw_capture(readback: list[str]) -> str:
    return "\n".join(
        [
            "Version: VyOS 2026.12.24-0014-rolling",
            "ROSETTA_OSPFV3_READBACK_START",
            "show configuration commands",
            *readback,
            "ROSETTA_OSPFV3_READBACK_END",
            "",
        ]
    )


def test_ospfv3_sanitizer_saves_only_complete_allowlisted_readback(tmp_path):
    candidate = (FIXTURE / "candidate.set").read_text(encoding="utf-8")
    scratch = tmp_path / "scratch"
    capture = tmp_path / "capture"
    scratch.mkdir()
    (scratch / "ospfv3.set").write_text(candidate, encoding="utf-8")
    expected_lines = [line for line in candidate.splitlines() if line]
    raw = scratch / "ospfv3.raw.txt"
    raw.write_text(_raw_capture(expected_lines), encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(SANITIZER), str(scratch), str(capture), "ospfv3"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert not raw.exists()
    assert (capture / "running-readback.set").read_text(encoding="utf-8") == candidate
    provenance = json.loads((capture / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["phase"] == "ospfv3"
    assert provenance["commit_readback_confirmed"] is True
    assert provenance["readback_statement_count"] == 5


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "wrong-release", "bad-marker"])
def test_ospfv3_sanitizer_fails_closed(tmp_path, mutation):
    candidate = (FIXTURE / "candidate.set").read_text(encoding="utf-8")
    expected_lines = [line for line in candidate.splitlines() if line]
    scratch = tmp_path / "scratch"
    capture = tmp_path / "capture"
    scratch.mkdir()
    (scratch / "ospfv3.set").write_text(candidate, encoding="utf-8")
    readback = list(expected_lines)
    source = _raw_capture(readback)
    if mutation == "missing":
        readback.pop()
        source = _raw_capture(readback)
    elif mutation == "duplicate":
        readback.append(readback[-1])
        source = _raw_capture(readback)
    elif mutation == "wrong-release":
        source = source.replace("2026.12.24-0014", "2026.12.23-0014")
    else:
        source = source.replace("ROSETTA_OSPFV3_READBACK_END", "NO_END_MARKER")
    (scratch / "ospfv3.raw.txt").write_text(source, encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(SANITIZER), str(scratch), str(capture), "ospfv3"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    assert result.returncode != 0
    assert not capture.exists()
    assert (scratch / "ospfv3.raw.txt").exists()


@pytest.mark.parametrize("phase", ["unknown", "policy"])
def test_shared_sanitizer_rejects_wrong_phase_for_ospfv3_candidate(tmp_path, phase):
    candidate = (FIXTURE / "candidate.set").read_text(encoding="utf-8")
    scratch = tmp_path / "scratch"
    capture = tmp_path / "capture"
    scratch.mkdir()
    (scratch / "ospfv3.set").write_text(candidate, encoding="utf-8")
    (scratch / "ospfv3.raw.txt").write_text(
        _raw_capture([line for line in candidate.splitlines() if line]), encoding="utf-8"
    )
    result = subprocess.run(
        [sys.executable, str(SANITIZER), str(scratch), str(capture), phase],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    assert result.returncode != 0
    assert not capture.exists()


def test_shared_sanitizer_rejects_candidate_with_wrong_command_count(tmp_path):
    candidate = (FIXTURE / "candidate.set").read_text(encoding="utf-8")
    scratch = tmp_path / "scratch"
    capture = tmp_path / "capture"
    scratch.mkdir()
    (scratch / "ospfv3.set").write_text(
        candidate + candidate.splitlines()[0] + "\n", encoding="utf-8"
    )
    (scratch / "ospfv3.raw.txt").write_text(
        _raw_capture([line for line in candidate.splitlines() if line]), encoding="utf-8"
    )
    result = subprocess.run(
        [sys.executable, str(SANITIZER), str(scratch), str(capture), "ospfv3"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    assert result.returncode != 0
    assert not capture.exists()


OSPFV3_CONSOLE = r"""#!/usr/bin/env python3
import os
import sys

def prompt(label):
    print(label, end="", flush=True)
    return input()

assert prompt("VYOS login: ") == "vyos"
assert prompt("Password: ") == "DO_NOT_EXPORT"
op, cfg = "vyos@unit:~$ ", "vyos@unit# "
assert prompt(op) == "set terminal length 0"
case = os.environ["VYOS_OSPFV3_CASE"]
assert prompt(op) == "configure"
candidate = [
    "set interfaces ethernet eth0 address 2001:db8:19::2/64",
    "set interfaces loopback lo address 2001:db8:19::19/128",
    "set protocols ospfv3 parameters router-id 192.0.2.19",
    "set protocols ospfv3 interface eth0 area 0",
    "set protocols ospfv3 interface eth0 cost 30",
]
for line in candidate:
    assert prompt(cfg) == line
    if case == "invalid-value" and line.endswith("cost 30"):
        print("Invalid value\nValue validation failed\nSet failed")
        print(cfg, end="", flush=True)
        sys.exit(8)
assert prompt(cfg) == "commit"
if case == "reject":
    print("Commit failed")
    print(cfg, end="", flush=True)
    sys.exit(8)
assert prompt(cfg) == "run show version"
print("Version: VyOS 2026.12.24-0014-rolling")
assert prompt(cfg) == "exit"
assert prompt(op) == "show configuration commands"
for line in (candidate[:-1] if case == "missing" else candidate):
    print(line)
if case == "duplicate":
    print(candidate[-1])
assert prompt(op) == "sudo poweroff"
"""


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
@pytest.mark.parametrize("case", ["success", "reject", "invalid-value", "missing", "duplicate"])
def test_shared_ospfv3_console_and_sanitizer(tmp_path, case):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(OSPFV3_CONSOLE)
    fake.chmod(0o700)
    (tmp_path / "vyos-password").write_text("DO_NOT_EXPORT")
    shutil.copyfile(FIXTURE / "candidate.set", tmp_path / "ospfv3.set")
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "unused.iso", str(tmp_path), "ospfv3"],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "VYOS_OSPFV3_CASE": case,
        },
        capture_output=True,
        text=True,
        timeout=8,
    )
    assert "DO_NOT_EXPORT" not in result.stdout + result.stderr
    assert result.returncode == int(case in {"reject", "invalid-value"}), result.stderr
    capture = tmp_path / "capture"
    sanitized = subprocess.run(
        [sys.executable, str(SANITIZER), str(tmp_path), str(capture), "ospfv3"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    success = case == "success"
    assert sanitized.returncode == int(not success), sanitized.stderr
    assert "DO_NOT_EXPORT" not in sanitized.stdout + sanitized.stderr
    assert (tmp_path / "ospfv3.raw.txt").exists() != success
    if success:
        assert (capture / "running-readback.set").read_text() == (
            FIXTURE / "candidate.set"
        ).read_text()
        evidence = json.loads((capture / "provenance.json").read_text())
        assert evidence["phase"] == "ospfv3"
        assert evidence["readback_statement_count"] == 5
        assert all("DO_NOT_EXPORT" not in path.read_text() for path in capture.iterdir())
    else:
        assert not capture.exists()
