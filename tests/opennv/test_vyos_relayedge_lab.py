"""Offline preflight and bounded transcript checks for the VyOS relay phase."""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest

from lab.vyos.relaydual import preflight as dual
from lab.vyos.relayedge import preflight, sanitize
from opennv_rosetta import parse, translate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]
LAB = ROOT / "lab/vyos/relayedge"
VYOS = ROOT / "lab/vyos"


def transcript(candidate: str) -> str:
    initial = """set interfaces ethernet eth0 hw-id 02:00:00:00:00:10
set interfaces ethernet eth1 hw-id 02:00:00:00:00:11
"""
    final = initial + candidate
    commands = [*candidate.splitlines(), "commit", "run show version", "exit"]
    session = "".join(f"vyos@vyos# {command}\n" for command in commands)
    return (
        "Version: VyOS 2026.12.24-0014-rolling\n"
        f"{sanitize.INITIAL_START}\nshow configuration commands\n{initial}"
        f"{sanitize.INITIAL_END}\n{session}"
        f"{sanitize.READBACK_START}\nshow configuration commands\n{final}"
        f"{sanitize.READBACK_END}\n"
    )


def test_relayedge_candidate_is_pinned_typed_and_round_trips():
    candidate = (LAB / "candidate.set").read_text(encoding="ascii")
    assert preflight.validate(LAB / "candidate.set") == tuple(candidate.splitlines())
    assert require_valid(candidate).valid
    model = parse("vyos", candidate)
    assert model == preflight.EXPECTED_MODEL
    assert parse("vyos", translate("vyos", model)) == model
    relay = model["opennv-rosetta:device"]["dhcp-relay"]["relay"][0]
    assert relay["listen-interface"] == ["eth1"]
    assert relay["upstream-interface"] == ["eth0"]
    assert relay["servers"] == ["198.51.100.2"]


def test_relayedge_preflight_rejects_candidate_drift(tmp_path: Path):
    changed = tmp_path / "candidate.set"
    changed.write_text((LAB / "candidate.set").read_text() + "set service dhcp-relay disable\n")
    with pytest.raises(ConfigError):
        preflight.validate(changed)


def test_relayedge_sanitizer_exports_exact_readback_and_removes_raw(tmp_path: Path):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    candidate = (LAB / "candidate.set").read_text(encoding="ascii")
    (scratch / "relayedge.set").write_text(candidate, encoding="ascii")
    raw = scratch / "relayedge.raw.txt"
    raw.write_text(transcript(candidate), encoding="utf-8")

    assert sanitize.sanitize(scratch, capture) == 0
    assert not raw.exists()
    readback = (capture / "running-readback.set").read_text(encoding="ascii")
    assert {tuple(shlex.split(line)) for line in readback.splitlines()} == {
        tuple(line.split()) for line in candidate.splitlines()
    }
    report = json.loads((capture / "provenance.json").read_text(encoding="utf-8"))
    assert report["commit_readback_confirmed"] is True
    assert report["raw_transcript_removed_after_sanitization"] is True
    assert report["hardware_identity_exported"] is False
    assert "02:00:00:00:00:10" not in readback
    assert "02:00:00:00:00:11" not in readback
    assert "02:00:00:00:00:10" not in (capture / "provenance.json").read_text()
    assert not any(report[key] for key in ("forwarding_asserted", "traffic_generated"))


@pytest.mark.parametrize(
    "mutation",
    [
        lambda value: value + ("x" * 1_000_001),
        lambda value: value.replace("set service dhcp-relay server 198.51.100.2\n", ""),
        lambda value: value.replace("Version: VyOS 2026.12.24-0014-rolling", "Version: VyOS other"),
    ],
)
def test_relayedge_sanitizer_rejects_incomplete_or_unbounded_evidence(tmp_path: Path, mutation):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    candidate = (LAB / "candidate.set").read_text(encoding="ascii")
    (scratch / "relayedge.set").write_text(candidate, encoding="ascii")
    (scratch / "relayedge.raw.txt").write_text(mutation(transcript(candidate)), encoding="utf-8")
    assert sanitize.sanitize(scratch, capture) == 1
    assert not (capture / "running-readback.set").exists()


def test_relayedge_is_registered_as_an_isolated_two_hub_config_phase():
    shell = (VYOS / "run.sh").read_text(encoding="utf-8")
    container = (VYOS / "run-container.py").read_text(encoding="utf-8")
    container_shell = (VYOS / "run-container.sh").read_text(encoding="utf-8")
    expect = (VYOS / "run-vyos-config.exp").read_text(encoding="utf-8")
    assert "relayedge)" in shell and "relayedge/preflight.py" in shell
    assert "vyos-relayedge/" in shell
    assert '"relayedge"' in container
    assert '"relayedge/candidate.set"' in container
    assert '"relayedge/preflight.py"' in container
    assert '"relayedge/sanitize.py"' in container
    assert "|relayedge|" in container_shell
    assert "bridgevlans relayedge relaydual bgpedge" in expect
    assert "{access bridgevlans relayedge relaydual}" in expect
    assert 'send_log "\\nROSETTA_[string toupper $phase]_INITIAL_START\\n"' in expect


FAKE_SERIAL = r"""#!/usr/bin/env python3
import os
import sys

case = os.environ["VYOS_RELAYEDGE_CASE"]
candidate = [line for line in open(os.environ["VYOS_RELAYEDGE_CANDIDATE"], encoding="ascii").read().splitlines() if line]
op, cfg = "vyos@unit:~$ ", "vyos@unit# "

def prompt(label):
    print(label, end="", flush=True)
    return input()

assert prompt("VYOS login: ") == "vyos"
assert prompt("Password: ") == "DO_NOT_EXPORT"
print(op, end="", flush=True)
assert prompt(op) == "set terminal length 0"
print(op, end="", flush=True)
if os.environ.get("VYOS_RELAY_PHASE") == "relaydual":
    assert prompt(op) == "stty cols 180"
    print(op, end="", flush=True)
assert prompt(op) == "show configuration commands"
print("set interfaces ethernet eth0 hw-id '02:00:00:00:00:10'")
print("set interfaces ethernet eth1 hw-id '02:00:00:00:00:11'")
print(op, end="", flush=True)
assert prompt(op) == "configure"
print(cfg, end="", flush=True)
for command in candidate:
    assert prompt(cfg) == command
    if case == "reject-command" and command == candidate[2]:
        print("Invalid command")
        sys.exit(8)
    print(cfg, end="", flush=True)
assert prompt(cfg) == "commit"
if case == "reject-commit":
    print("Commit failed")
    sys.exit(8)
print(cfg, end="", flush=True)
assert prompt(cfg) == "run show version"
print("Version: VyOS 2026.12.24-0014-rolling")
print(cfg, end="", flush=True)
assert prompt(cfg) == "exit"
print(op, end="", flush=True)
assert prompt(op) == "show configuration commands"
print("set interfaces ethernet eth0 hw-id '02:00:00:00:00:10'")
print("set interfaces ethernet eth1 hw-id '02:00:00:00:00:11'")
for command in candidate:
    print(command)
print(op, end="", flush=True)
assert prompt(op) == "sudo poweroff"
"""


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
@pytest.mark.parametrize("case", ["success", "reject-command", "reject-commit"])
@pytest.mark.parametrize("phase", ["relayedge", "relaydual"])
def test_relayedge_expect_fake_serial_and_sanitizer_handoff(tmp_path: Path, case: str, phase: str):
    runner = VYOS / "run-vyos-config.exp"
    fake_qemu = tmp_path / "qemu-system-x86_64"
    fake_qemu.write_text(FAKE_SERIAL, encoding="utf-8")
    fake_qemu.chmod(0o700)
    (tmp_path / "vyos-password").write_text("DO_NOT_EXPORT\n", encoding="ascii")
    candidate_path = tmp_path / f"{phase}.set"
    shutil.copyfile(VYOS / phase / "candidate.set", candidate_path)
    result = subprocess.run(
        ["expect", "-f", str(runner), "unused.iso", str(tmp_path), phase],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "VYOS_RELAYEDGE_CASE": case,
            "VYOS_RELAY_PHASE": phase,
            "VYOS_RELAYEDGE_CANDIDATE": str(candidate_path),
        },
        capture_output=True,
        text=True,
        timeout=8,
    )
    assert "DO_NOT_EXPORT" not in result.stdout + result.stderr
    failed = case != "success"
    assert (result.returncode != 0) is failed
    capture = tmp_path / "capture"
    sanitized = sanitize.sanitize(tmp_path, capture, phase)
    assert (sanitized != 0) is failed
    if failed:
        assert not capture.exists()
    else:
        assert not (tmp_path / f"{phase}.raw.txt").exists()
        assert (capture / "running-readback.set").read_text(encoding="ascii") == (
            candidate_path.read_text(encoding="ascii")
        )


def test_relayedge_preserves_identity_when_children_replace_empty_parent_rows(tmp_path):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    candidate = (LAB / "candidate.set").read_text(encoding="ascii")
    (scratch / "relayedge.set").write_text(candidate)
    first, last = transcript(candidate).split(sanitize.READBACK_START)
    for port, suffix in (("eth0", "10"), ("eth1", "11")):
        bare = f"set interfaces ethernet {port}"
        identity = f"{bare} hw-id 02:00:00:00:00:{suffix}"
        first = first.replace(identity, bare)
        last = last.replace(identity + "\n", "")
    text = first + sanitize.READBACK_START + last
    raw = scratch / "relayedge.raw.txt"
    for bad in (
        first.replace(sanitize.INITIAL_END, candidate.splitlines()[0] + "\n" + sanitize.INITIAL_END)
        + sanitize.READBACK_START
        + last,
        text.replace("set interfaces ethernet eth1\n", "set interfaces ethernet\n", 1),
        first + sanitize.READBACK_START + last.replace("192.0.2.1/24", "192.0.2.7/24"),
        first
        + sanitize.READBACK_START
        + last.replace(
            sanitize.READBACK_END, candidate.splitlines()[0] + "\n" + sanitize.READBACK_END
        ),
        first.replace("eth0\n", "eth0 hw-id 02:00:00:00:00:10\n") + sanitize.READBACK_START + last,
        text.replace(
            sanitize.READBACK_END, "set system host-name changed\n" + sanitize.READBACK_END
        ),
        transcript(candidate).replace("hw-id 02:00:00:00:00:10", "hw-id 02:00:00:00:00:99", 1),
    ):
        raw.write_text(bad)
        assert sanitize.sanitize(scratch, capture) == 1
        assert not capture.exists()
    raw.write_text(text)
    assert sanitize.sanitize(scratch, capture) == 0
    assert (capture / "running-readback.set").read_text() == candidate


def test_relaydual_has_the_pinned_dual_stack_addresses_and_servers(tmp_path):
    candidate = VYOS / "relaydual/candidate.set"
    commands = dual.validate(candidate)
    assert len(commands) == 14
    assert "set service dhcpv6-relay listen-interface eth1" not in commands
    assert "set service dhcpv6-relay listen-interface eth1 address 2001:db8:200::1" in commands
    assert dual.EXPECTED_MODEL["opennv-rosetta:device"]["dhcp-relay"]["relay"][0]["servers"] == [
        "198.51.100.2",
        "198.51.100.3",
    ]
    with pytest.raises(ConfigError):
        dual.validate(LAB / "candidate.set")
    with pytest.raises(ConfigError):
        preflight.validate(candidate)
    assert sanitize.sanitize(tmp_path, tmp_path / "export", "unknown") == 1
