from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from opennv_rosetta.native import inspect
from opennv_rosetta.pbr_policy import Projection, render
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]
LAB = ROOT / "lab/vyos"
FIXTURE = LAB / "pbr"
RUNNER = LAB / "run-vyos-config.exp"
SANITIZER = LAB / "sanitize-config-capture.py"
COUNT = 12


def candidate() -> str:
    return (FIXTURE / "candidate.set").read_text(encoding="utf-8")


def project(source: str):
    result = Projection("vyos")
    for statement in inspect("vyos", source).statements:
        if statement.fields[:2] == ("set", "policy"):
            assert result.consume(statement)
    return result.data()


def raw_readback(lines: list[str], *, version="VyOS 2026.12.24-0014-rolling") -> str:
    return "\n".join(
        [
            "ROSETTA_PBR_INITIAL_START",
            "show configuration commands",
            "set interfaces ethernet eth0",
            "set interfaces ethernet eth0 hw-id '02:00:00:00:00:01'",
            "ROSETTA_PBR_INITIAL_END",
            f"Version: {version}",
            "ROSETTA_PBR_READBACK_START",
            "show configuration commands",
            "set interfaces ethernet eth0",
            "set interfaces ethernet eth0 hw-id '02:00:00:00:00:01'",
            *lines,
            "ROSETTA_PBR_READBACK_END",
            "",
        ]
    )


def sanitize(scratch: Path, capture: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SANITIZER), str(scratch), str(capture), "pbr"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )


def test_candidate_paths_and_dual_stack_projection_are_exact():
    source = candidate()
    assert len(require_valid(source).commands) == COUNT
    data = project(source)
    assert [route["family"] for route in data["route"]] == ["ipv4", "ipv6"]
    assert [route["interface"] for route in data["route"]] == [["eth0"], ["eth0"]]
    assert [[rule["table"] for rule in route["rule"]] for route in data["route"]] == [
        [100, "main"],
        [100, "main"],
    ]
    policy_lines = [line for line in source.splitlines() if line.startswith("set policy ")]
    assert render("vyos", data) == "\n".join(policy_lines) + "\n"
    assert all(
        line.startswith("set interfaces ethernet eth0 ") or line.startswith("set policy ")
        for line in source.splitlines()
    )
    assert "eth1" not in source and "set protocols static" not in source


@pytest.mark.parametrize(
    "mutation",
    ["missing", "duplicate", "unexpected", "wrong-version", "bad-marker", "changed-hw-id"],
)
def test_sanitizer_rejects_incomplete_or_unscoped_readback(tmp_path: Path, mutation: str):
    lines = candidate().splitlines()
    raw = raw_readback(lines)
    if mutation == "missing":
        raw = raw_readback(lines[:-1])
    elif mutation == "duplicate":
        raw = raw_readback(lines + [lines[-1]])
    elif mutation == "unexpected":
        raw = raw_readback(lines + ["set policy route LAB-V4 rule 30 set table 100"])
    elif mutation == "wrong-version":
        raw = raw_readback(lines, version="VyOS 2026.12.23-0014-rolling")
    elif mutation == "bad-marker":
        raw = raw.replace("ROSETTA_PBR_READBACK_END", "BAD_END")
    elif mutation == "changed-hw-id":
        before, marker, after = raw.partition("ROSETTA_PBR_INITIAL_END")
        assert marker
        raw = before + marker + after.replace("02:00:00:00:00:01", "02:00:00:00:00:02", 1)
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    (scratch / "pbr.set").write_text(candidate(), encoding="utf-8")
    (scratch / "pbr.raw.txt").write_text(raw, encoding="utf-8")
    result = sanitize(scratch, capture)
    assert result.returncode != 0
    assert not capture.exists()
    assert (scratch / "pbr.raw.txt").exists()


def test_sanitizer_exports_only_complete_pbr_readback(tmp_path: Path):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    source = candidate()
    (scratch / "pbr.set").write_text(source, encoding="utf-8")
    (scratch / "pbr.raw.txt").write_text(raw_readback(source.splitlines()), encoding="utf-8")
    result = sanitize(scratch, capture)
    assert result.returncode == 0, result.stderr
    assert not (scratch / "pbr.raw.txt").exists()
    assert (capture / "running-readback.set").read_text(encoding="utf-8") == source
    evidence = json.loads((capture / "provenance.json").read_text(encoding="utf-8"))
    assert evidence["phase"] == "pbr"
    assert evidence["readback_statement_count"] == COUNT
    assert evidence["prerequisites"] == ["eth0"]
    assert evidence["traffic_generated"] is False
    assert evidence["routing_tables_created"] is False
    assert evidence["pbr_forwarding_asserted"] is False
    exported = "".join(path.read_text(encoding="utf-8") for path in capture.iterdir())
    assert "hw-id" not in exported
    assert all(path.stat().st_mode & 0o077 == 0 for path in capture.iterdir())


FAKE_CONSOLE = r"""#!/usr/bin/env python3
import os
import sys

def prompt(label):
    print(label, end="", flush=True)
    return input()

case = os.environ["VYOS_PBR_CASE"]
assert "hubport,id=net0,hubid=0" in sys.argv
assert "hubport,id=net1,hubid=1" not in sys.argv
assert prompt("VYOS login: ") == "vyos"
assert prompt("Password: ") == "DO_NOT_EXPORT"
op, cfg = "vyos@unit:~$ ", "vyos@unit# "
assert prompt(op) == "set terminal length 0"
assert prompt(op) == "show configuration commands"
print("set interfaces ethernet eth0")
print("set interfaces ethernet eth0 hw-id '02:00:00:00:00:01'")
assert prompt(op) == "configure"
candidate = [line for line in open(os.environ["VYOS_CANDIDATE"], encoding="utf-8").read().splitlines() if line]
for line in candidate:
    assert prompt(cfg) == line
    if case == "reject-command" and line.startswith("set policy "):
        print("Invalid command")
        raise SystemExit(8)
assert prompt(cfg) == "commit"
if case == "reject-commit":
    print("Commit failed")
    raise SystemExit(8)
assert prompt(cfg) == "run show version"
print("Version: VyOS 2026.12.24-0014-rolling")
assert prompt(cfg) == "exit"
assert prompt(op) == "show configuration commands"
print("set interfaces ethernet eth0")
print("set interfaces ethernet eth0 hw-id '02:00:00:00:00:01'")
for line in (candidate[:-1] if case == "missing" else candidate):
    print(line)
if case == "duplicate":
    print(candidate[-1])
if case == "unexpected":
    print("set policy route LAB-V4 rule 30 set table 100")
assert prompt(op) == "sudo poweroff"
"""


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
@pytest.mark.parametrize(
    "case", ["success", "reject-command", "reject-commit", "missing", "duplicate", "unexpected"]
)
def test_shared_runner_and_sanitizer_with_synthetic_console(tmp_path: Path, case: str):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(FAKE_CONSOLE, encoding="utf-8")
    fake.chmod(0o700)
    (tmp_path / "vyos-password").write_text("DO_NOT_EXPORT", encoding="utf-8")
    candidate_path = tmp_path / "pbr.set"
    candidate_path.write_text(candidate(), encoding="utf-8")
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "unused.iso", str(tmp_path), "pbr"],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "VYOS_PBR_CASE": case,
            "VYOS_CANDIDATE": str(candidate_path),
        },
        capture_output=True,
        text=True,
        timeout=8,
    )
    assert "DO_NOT_EXPORT" not in result.stdout + result.stderr
    assert result.returncode == int(case in {"reject-command", "reject-commit"}), result.stderr
    raw = tmp_path / "pbr.raw.txt"
    if case in {"reject-command", "reject-commit"}:
        assert raw.exists()
        return
    capture = tmp_path / "capture"
    sanitized = sanitize(tmp_path, capture)
    assert "DO_NOT_EXPORT" not in sanitized.stdout + sanitized.stderr
    if case == "success":
        assert sanitized.returncode == 0, sanitized.stderr
        assert not raw.exists()
    else:
        assert sanitized.returncode != 0
        assert not capture.exists()
        assert raw.exists()


def test_runner_mode_is_literal_and_uses_one_isolated_port():
    run = (LAB / "run.sh").read_text(encoding="utf-8")
    container = (LAB / "run-container.py").read_text(encoding="utf-8")
    shell = (LAB / "run-container.sh").read_text(encoding="utf-8")
    expect = RUNNER.read_text(encoding="utf-8")
    assert '"pbr"' in container
    lines = shell.splitlines()
    assert any(
        "pbr" in label.strip().removesuffix(")").split("|")
        and 'run-vyos-config.exp "$iso" /scratch "$1"' in command
        for label, command in zip(lines, lines[1:])
    )
    assert "    pbr)" in run and "lab/vyos/pbr/validate.py" in run
    assert any(
        line.startswith("if {$phase in {") and " pbr " in line for line in expect.splitlines()
    )
    assert 'set readback_start "ROSETTA_[string toupper $phase]_READBACK_START"' in expect


@pytest.mark.parametrize(
    "change", ["none", "missing-ipv4", "missing-ipv6", "missing-mac", "extra-parent", "other-port"]
)
def test_bare_eth0_replaced_only_by_both_addresses_with_unchanged_identity(tmp_path, change):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    lines = candidate().splitlines()
    initial, marker, final = raw_readback(lines).partition("ROSETTA_PBR_READBACK_START")
    bare = "set interfaces ethernet eth0\n"
    final = final.replace(bare, "")
    if change == "missing-ipv4":
        final = final.replace(lines[0] + "\n", "")
    elif change == "missing-ipv6":
        final = final.replace(lines[1] + "\n", "")
    elif change == "missing-mac":
        final = final.replace("set interfaces ethernet eth0 hw-id '02:00:00:00:00:01'\n", "")
    elif change == "extra-parent":
        final = final.replace(lines[0], bare + bare + lines[0])
    elif change == "other-port":
        final = final.replace(lines[0], lines[0].replace("eth0", "eth1"))
    (scratch / "pbr.set").write_text(candidate())
    (scratch / "pbr.raw.txt").write_text(initial + marker + final)
    result = sanitize(scratch, capture)
    if change == "none":
        assert result.returncode == 0, result.stderr
        assert json.loads((capture / "provenance.json").read_text())[
            "bare_ethernet_parent_replaced_by_addresses"
        ]
        assert (capture / "running-readback.set").read_text() == candidate()
    else:
        assert result.returncode != 0
        assert not capture.exists()
