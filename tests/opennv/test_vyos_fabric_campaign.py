"""Offline preflight and strict readback tests for the VyOS fabric mode."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]
LAB = ROOT / "lab/vyos"
FIXTURE = ROOT / "fixtures/captures/vyos/fabric/candidate.set"
SANITIZER = LAB / "sanitize-config-capture.py"
RUNNER = LAB / "run-vyos-config.exp"


def candidate() -> str:
    return FIXTURE.read_text(encoding="utf-8")


def raw_readback(lines: list[str], *, unexpected: str | None = None) -> str:
    initial = [
        "ROSETTA_FABRIC_INITIAL_START",
        "show configuration commands",
        "set interfaces ethernet eth0",
        "set interfaces ethernet eth0 hw-id '02:00:00:00:00:01'",
        "ROSETTA_FABRIC_INITIAL_END",
    ]
    final = [
        "ROSETTA_FABRIC_READBACK_START",
        "show configuration commands",
        "set interfaces ethernet eth0 hw-id '02:00:00:00:00:01'",
        *lines,
    ]
    if unexpected:
        final.append(unexpected)
    final.extend(["ROSETTA_FABRIC_READBACK_END", ""])
    return "\n".join([*initial, "Version: VyOS 2026.12.24-0014-rolling", *final])


def sanitize(scratch: Path, capture: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SANITIZER), str(scratch), str(capture), "fabric"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )


def test_fixed_candidate_has_exact_pinned_paths_and_projection():
    source = candidate()
    assert len(require_valid(source).commands) == 11
    result = subprocess.run(
        [sys.executable, str(LAB / "fabric/validate.py"), str(FIXTURE)],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "set protocols bgp system-as 64512" in source
    assert "set interfaces vxlan vxlan10 source-address 192.0.2.2" in source
    assert "set interfaces vxlan vxlan10 vlan-to-vni 110 vni 10110" in source


def test_sanitizer_accepts_only_complete_fabric_readback(tmp_path: Path):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    source = candidate()
    (scratch / "fabric.set").write_text(source, encoding="utf-8")
    (scratch / "fabric.raw.txt").write_text(raw_readback(source.splitlines()), encoding="utf-8")
    result = sanitize(scratch, capture)
    assert result.returncode == 0, result.stderr
    assert (capture / "candidate.set").read_text(encoding="utf-8") == source
    assert (capture / "running-readback.set").read_text(encoding="utf-8") == source
    evidence = json.loads((capture / "provenance.json").read_text(encoding="utf-8"))
    assert evidence["phase"] == "fabric"
    assert evidence["readback_statement_count"] == 11
    assert evidence["bgp_session_asserted"] is False
    assert evidence["evpn_route_exchange_asserted"] is False
    assert evidence["vxlan_forwarding_asserted"] is False


@pytest.mark.parametrize("drift", ["missing", "unexpected", "duplicate", "wrong-version"])
def test_sanitizer_rejects_drift_and_extra_fabric_settings(tmp_path: Path, drift: str):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    source = candidate()
    lines = source.splitlines()
    raw = raw_readback(lines)
    if drift == "missing":
        raw = raw_readback(lines[:-1])
    elif drift == "unexpected":
        raw = raw_readback(
            lines, unexpected="set protocols bgp address-family l2vpn-evpn unsupported yes"
        )
    elif drift == "duplicate":
        raw = raw_readback(lines + [lines[-1]])
    else:
        raw = raw.replace("VyOS 2026.12.24-0014-rolling", "VyOS 2026.12.23-0014-rolling")
    (scratch / "fabric.set").write_text(source, encoding="utf-8")
    (scratch / "fabric.raw.txt").write_text(raw, encoding="utf-8")
    result = sanitize(scratch, capture)
    assert result.returncode != 0
    assert not capture.exists()


FAKE_CONSOLE = r"""#!/usr/bin/env python3
import os
import sys

def prompt(label):
    print(label, end="", flush=True)
    return input()

case = os.environ["VYOS_FABRIC_CASE"]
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
lines = [line for line in open(os.environ["VYOS_CANDIDATE"], encoding="utf-8").read().splitlines() if line]
for line in lines:
    assert prompt(cfg) == line
    if case == "reject" and "l2vpn-evpn" in line:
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
for line in (lines[:-1] if case == "missing" else lines):
    print(line)
if case == "unexpected":
    print("set protocols bgp address-family l2vpn-evpn unsupported yes")
assert prompt(op) == "sudo poweroff"
"""


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
@pytest.mark.parametrize("case", ["success", "reject", "reject-commit", "missing", "unexpected"])
def test_runner_phase_and_sanitizer_under_synthetic_console(tmp_path: Path, case: str):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(FAKE_CONSOLE, encoding="utf-8")
    fake.chmod(0o700)
    (tmp_path / "vyos-password").write_text("DO_NOT_EXPORT", encoding="utf-8")
    candidate_path = tmp_path / "fabric.set"
    candidate_path.write_text(candidate(), encoding="utf-8")
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "unused.iso", str(tmp_path), "fabric"],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "VYOS_FABRIC_CASE": case,
            "VYOS_CANDIDATE": str(candidate_path),
        },
        capture_output=True,
        text=True,
        timeout=8,
    )
    assert "DO_NOT_EXPORT" not in result.stdout + result.stderr
    assert result.returncode == int(case in {"reject", "reject-commit"}), result.stderr
    if case in {"reject", "reject-commit"}:
        assert (tmp_path / "fabric.raw.txt").exists()
        return
    capture = tmp_path / "capture"
    sanitized = sanitize(tmp_path, capture)
    assert "DO_NOT_EXPORT" not in sanitized.stdout + sanitized.stderr
    if case == "success":
        assert sanitized.returncode == 0, sanitized.stderr
    else:
        assert sanitized.returncode != 0
        assert not capture.exists()
