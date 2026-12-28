"""Offline checks for the isolated VyOS IS-IS SR campaign."""

from __future__ import annotations

import hashlib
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
LAB = ROOT / "lab/vyos"
SEGMENT = LAB / "segment"
CANDIDATE = SEGMENT / "candidate.set"
PREFLIGHT = SEGMENT / "preflight.py"
SANITIZER = LAB / "sanitize-config-capture.py"
RUNNER = LAB / "run-vyos-config.exp"
COUNT = 7
HW_ID = "set interfaces ethernet eth0 hw-id '02:00:00:00:00:42'"


def candidate() -> str:
    return CANDIDATE.read_text(encoding="ascii")


def raw_readback(rows: list[str], *, version: str = "VyOS 2026.12.24-0014-rolling") -> str:
    return "\n".join(
        [
            "ROSETTA_SEGMENT_INITIAL_START",
            "show configuration commands",
            HW_ID,
            "ROSETTA_SEGMENT_INITIAL_END",
            f"Version: {version}",
            "ROSETTA_SEGMENT_READBACK_START",
            "show configuration commands",
            HW_ID,
            *rows,
            "ROSETTA_SEGMENT_READBACK_END",
            "",
        ]
    )


def sanitize(scratch: Path, capture: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SANITIZER), str(scratch), str(capture), "segment"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )


def test_candidate_is_exact_sourced_is_is_sr_and_path_valid():
    text = candidate()
    case = next(
        row
        for row in json.loads((ROOT / "fixtures/research/vyos.json").read_text())
        if row["id"] == "vyos-sr-passive-ethernet-prefix"
    )
    assert (
        case["source"]
        == "https://docs.vyos.io/en/rolling/configuration/protocols/segment-routing.html"
    )
    assert text == case["native"].rstrip() + "\n"
    assert len(require_valid(text).commands) == COUNT
    assert all(line.startswith("set protocols isis ") for line in text.splitlines()[1:])
    result = subprocess.run(
        [sys.executable, str(PREFLIGHT), str(CANDIDATE)],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_sanitizer_exports_only_exact_sourced_readback_and_hashes(tmp_path: Path):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    (scratch / "segment.set").write_text(candidate(), encoding="ascii")
    raw = scratch / "segment.raw.txt"
    raw.write_text(raw_readback(candidate().splitlines()), encoding="utf-8")

    result = sanitize(scratch, capture)
    assert result.returncode == 0, result.stderr
    assert not raw.exists()
    assert (capture / "candidate.set").read_text(encoding="ascii") == candidate()
    assert (capture / "running-readback.set").read_text(encoding="ascii") == candidate()
    provenance = json.loads((capture / "provenance.json").read_text())
    assert provenance["phase"] == "segment"
    assert provenance["candidate_sha256"] == hashlib.sha256(candidate().encode()).hexdigest()
    assert provenance["source_case"] == "vyos-sr-passive-ethernet-prefix"
    assert provenance["source_url"].endswith("/protocols/segment-routing.html")
    assert provenance["readback_statement_count"] == COUNT
    assert provenance["minisign_verified"] and provenance["commit_readback_confirmed"]
    assert provenance["isis_adjacency_asserted"] is False
    assert provenance["prefix_origination_asserted"] is False
    assert provenance["label_programming_asserted"] is False
    exported = "".join(
        path.read_text(errors="ignore") for path in capture.iterdir() if path.is_file()
    )
    assert "02:00:00:00:00:42" not in exported
    assert "ROSETTA_SEGMENT" not in exported


@pytest.mark.parametrize(
    "readback,version,alter_candidate",
    [
        (lambda rows: rows[:-1], "VyOS 2026.12.24-0014-rolling", False),
        (
            lambda rows: rows + ["set protocols isis log-adjacency-changes"],
            "VyOS 2026.12.24-0014-rolling",
            False,
        ),
        (lambda rows: rows, "VyOS 2026.12.23-0014-rolling", False),
        (lambda rows: rows, "VyOS 2026.12.24-0014-rolling", True),
    ],
)
def test_sanitizer_fails_closed_on_incomplete_unscoped_or_drifted_state(
    tmp_path: Path, readback, version: str, alter_candidate: bool
):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    text = candidate()
    if alter_candidate:
        text += "set protocols isis log-adjacency-changes\n"
    (scratch / "segment.set").write_text(text, encoding="ascii")
    raw = scratch / "segment.raw.txt"
    raw.write_text(raw_readback(readback(candidate().splitlines()), version=version))
    result = sanitize(scratch, capture)
    assert result.returncode != 0
    assert not capture.exists()
    assert raw.exists()


FAKE_QEMU = r"""#!/usr/bin/env python3
import os
import sys

def ask(prompt):
    print(prompt, end="", flush=True)
    return input()

assert ask("VYOS login: ") == "vyos"
assert ask("Password: ") == "TEST_ONLY_SECRET"
op, cfg = "vyos@unit:~$ ", "vyos@unit# "
assert ask(op) == "set terminal length 0"
assert ask(op) == "show configuration commands"
print("set interfaces ethernet eth0 hw-id '02:00:00:00:00:42'")
assert ask(op) == "configure"
commands = [x for x in open(os.environ["VYOS_CANDIDATE"], encoding="ascii").read().splitlines() if x]
for command in commands:
    assert ask(cfg) == command
assert ask(cfg) == "commit"
assert ask(cfg) == "run show version"
print("Version: VyOS 2026.12.24-0014-rolling")
assert ask(cfg) == "exit"
assert ask(op) == "show configuration commands"
print("set interfaces ethernet eth0 hw-id '02:00:00:00:00:42'")
for command in commands:
    print(command)
assert ask(op) == "sudo poweroff"
"""


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
def test_expect_runner_replays_literal_candidate_in_mock_console(tmp_path: Path):
    fake_qemu = tmp_path / "qemu-system-x86_64"
    fake_qemu.write_text(FAKE_QEMU, encoding="utf-8")
    fake_qemu.chmod(0o700)
    work = tmp_path / "work"
    work.mkdir()
    (work / "segment.set").write_text(candidate(), encoding="ascii")
    (work / "vyos-password").write_text("TEST_ONLY_SECRET\n", encoding="ascii")
    env = {
        **os.environ,
        "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
        "VYOS_CANDIDATE": str(CANDIDATE),
    }
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "unused.iso", str(work), "segment"],
        capture_output=True,
        text=True,
        timeout=10,
        env=env,
        check=False,
    )
    assert "TEST_ONLY_SECRET" not in result.stdout + result.stderr
    assert result.returncode == 0, result.stderr
    capture = tmp_path / "capture"
    sanitized = sanitize(work, capture)
    assert sanitized.returncode == 0, sanitized.stderr
    assert (capture / "running-readback.set").read_text(encoding="ascii") == candidate()


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
def test_expect_phase_allowlist_rejects_unknown_phase(tmp_path: Path):
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "unused.iso", str(tmp_path), "unlisted"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    assert result.returncode == 2
    assert "Unsupported VyOS configuration phase" in result.stderr


def test_shell_and_container_wrappers_route_segment_to_configuration_allowlist():
    run_shell = (LAB / "run.sh").read_text(encoding="utf-8")
    container_shell = (LAB / "run-container.sh").read_text(encoding="utf-8")
    container_python = (LAB / "run-container.py").read_text(encoding="utf-8")
    expect_script = RUNNER.read_text(encoding="utf-8")
    assert "segment)" in run_shell and "segment/preflight.py" in run_shell
    assert "bgpcontrols|segment|igp" in container_shell
    assert '"segment"' in container_python and '"segment/candidate.set"' in container_python
    assert 'set candidate_file "$work/$phase.set"' in expect_script
    assert 'set readback_start "ROSETTA_[string toupper $phase]_READBACK_START"' in expect_script
    assert "segment" in expect_script.split("proc issue", 1)[0]


def test_signed_rolling_image_kept_the_passive_ethernet_prefix_and_segment_settings():
    root = ROOT / "fixtures/captures/vyos/segment"
    record = json.loads((root / "provenance.json").read_text())
    assert record["phase"] == "segment"
    assert record["iso_filename"] == "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
    assert (
        record["iso_sha256"] == "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
    )
    assert record["iso_sha256"] == (root / "vyos-iso.sha256").read_text().split()[0]
    assert record["minisign_verified"] and record["commit_readback_confirmed"]
    assert record["readback_statement_count"] == COUNT
    assert record["candidate_sha256"] == hashlib.sha256(CANDIDATE.read_bytes()).hexdigest()
    assert record["source_case"] == "vyos-sr-passive-ethernet-prefix"
    assert record["container_limits"]["network"] == "none"
    for key in (
        "isis_adjacency_asserted",
        "prefix_origination_asserted",
        "label_programming_asserted",
        "forwarding_asserted",
        "traffic_generated",
    ):
        assert record[key] is False
    expected = json.loads((root / "expected.json").read_text())
    assert (root / "candidate.set").read_text() == candidate()
    for path in ("candidate.set", "running-readback.set"):
        native = (root / path).read_text()
        assert len(require_valid(native).commands) == COUNT
        assert parse("vyos", native) == expected
    assert parse("vyos", translate("vyos", expected)) == expected
