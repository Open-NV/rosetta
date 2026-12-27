from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]
FIXTURE = ROOT / "fixtures/captures/vyos/igp"
SANITIZER = ROOT / "lab/vyos/sanitize-config-capture.py"
RUNNER = ROOT / "lab/vyos/run-vyos-config.exp"


def _candidate() -> str:
    return (FIXTURE / "candidate.set").read_text(encoding="utf-8")


def _readback(lines: list[str], *, version: str = "VyOS 2026.12.24-0014-rolling") -> str:
    return "\n".join(
        [
            "ROSETTA_IGP_INITIAL_START",
            "show configuration commands",
            "ROSETTA_IGP_INITIAL_END",
            f"Version: {version}",
            "ROSETTA_IGP_READBACK_START",
            "show configuration commands",
            *lines,
            "ROSETTA_IGP_READBACK_END",
            "",
        ]
    )


def _sanitize(scratch: Path, capture: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SANITIZER), str(scratch), str(capture), "igp"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )


def test_igp_candidate_has_typed_roundtrip_and_pinned_paths():
    candidate = _candidate()
    case = json.loads((FIXTURE / "cases.json").read_text(encoding="utf-8"))[0]
    expected = json.loads((FIXTURE / "expected.json").read_text(encoding="utf-8"))
    assert set(case) == {"id", "feature", "source", "assumption", "native"}
    assert case["native"] + "\n" == candidate
    assert case["source"] == "https://docs.vyos.io/en/rolling/configuration/protocols/bfd.html"
    assert "passive level-2" in case["assumption"] and "BFD session state" in case["assumption"]
    assert len(require_valid(candidate).commands) == 21
    assert all(line.startswith("set ") and line.isprintable() for line in candidate.splitlines())
    assert not any(
        token in candidate.lower() for token in ("password", "secret", "key ", "delete ", "run ")
    )
    model = parse("vyos", candidate)
    assert model == expected
    assert parse("vyos", translate("vyos", model)) == model
    settings = model["opennv-rosetta:device"]["routing"]["bfd"]["setting"]
    peers = {row["peer"]: row for row in settings if row["kind"] == "peer-session"}
    assert set(peers) == {"192.0.2.2", "2001:db8:19::2"}
    assert peers["192.0.2.2"]["source-address"] == "192.0.2.1"
    assert peers["2001:db8:19::2"]["source-address"] == "2001:db8:19::1"
    assert peers["2001:db8:19::2"]["source-interface"] == "eth0"
    assert all(row["profile-name"] == "LAB-FAST" for row in peers.values())


def test_igp_sanitizer_accepts_complete_scoped_readback(tmp_path):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    candidate = _candidate()
    (scratch / "igp.set").write_text(candidate, encoding="utf-8")
    (scratch / "igp.raw.txt").write_text(_readback(candidate.splitlines()), encoding="utf-8")

    result = _sanitize(scratch, capture)
    assert result.returncode == 0, result.stderr
    assert not (scratch / "igp.raw.txt").exists()
    assert (capture / "running-readback.set").read_text(encoding="utf-8") == candidate
    provenance = json.loads((capture / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["phase"] == "igp"
    assert provenance["readback_statement_count"] == 21
    assert provenance["bfd_session_state_asserted"] is False
    assert provenance["isis_adjacency_state_asserted"] is False


@pytest.mark.parametrize(
    "mutation",
    [
        "missing",
        "duplicate",
        "unexpected-protocol",
        "unexpected-interface",
        "wrong-version",
        "bad-marker",
    ],
)
def test_igp_sanitizer_fails_closed(tmp_path, mutation):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    candidate = _candidate()
    expected = candidate.splitlines()
    source = _readback(expected)
    if mutation == "missing":
        source = _readback(expected[:-1])
    elif mutation == "duplicate":
        source = _readback(expected + [expected[-1]])
    elif mutation == "unexpected-protocol":
        source = _readback(expected + ["set protocols isis log-adjacency-changes"])
    elif mutation == "unexpected-interface":
        source = _readback(expected + ["set interfaces ethernet eth0 mtu 1400"])
    elif mutation == "wrong-version":
        source = _readback(expected, version="VyOS 2026.12.23-0014-rolling")
    else:
        source = source.replace("ROSETTA_IGP_READBACK_END", "BAD_END")
    (scratch / "igp.set").write_text(candidate, encoding="utf-8")
    raw = scratch / "igp.raw.txt"
    raw.write_text(source, encoding="utf-8")

    result = _sanitize(scratch, capture)
    assert result.returncode != 0
    assert not capture.exists()
    assert raw.exists()


FAKE_CONSOLE = r"""#!/usr/bin/env python3
import os
import sys

def prompt(label):
    print(label, end="", flush=True)
    return input()

case = os.environ["VYOS_IGP_CASE"]
assert prompt("VYOS login: ") == "vyos"
assert prompt("Password: ") == "DO_NOT_EXPORT"
op, cfg = "vyos@unit:~$ ", "vyos@unit# "
assert prompt(op) == "set terminal length 0"
assert prompt(op) == "show configuration commands"
print("set interfaces ethernet eth0 hw-id '02:00:00:00:00:42'")
assert prompt(op) == "configure"
candidate = [line for line in open(os.environ["VYOS_CANDIDATE"], encoding="utf-8").read().splitlines() if line]
for line in candidate:
    assert prompt(cfg) == line
    if case == "reject-command" and line.startswith("set protocols bfd profile"):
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
lines = candidate[:-1] if case == "missing" else list(candidate)
if case == "duplicate":
    lines.append(lines[-1])
if case == "unexpected":
    lines.append("set protocols isis log-adjacency-changes")
print("set interfaces ethernet eth0 hw-id '02:00:00:00:00:42'")
for line in lines:
    print(line)
assert prompt(op) == "sudo poweroff"
"""


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
@pytest.mark.parametrize(
    "case", ["success", "reject-command", "reject-commit", "missing", "duplicate", "unexpected"]
)
def test_igp_expect_runner_and_sanitizer(tmp_path, case):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(FAKE_CONSOLE, encoding="utf-8")
    fake.chmod(0o700)
    (tmp_path / "vyos-password").write_text("DO_NOT_EXPORT", encoding="utf-8")
    shutil.copyfile(FIXTURE / "candidate.set", tmp_path / "igp.set")
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "unused.iso", str(tmp_path), "igp"],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "VYOS_CANDIDATE": str(FIXTURE / "candidate.set"),
            "VYOS_IGP_CASE": case,
        },
        capture_output=True,
        text=True,
        timeout=8,
    )
    assert "DO_NOT_EXPORT" not in result.stdout + result.stderr
    assert result.returncode == int(case in {"reject-command", "reject-commit"})
    capture = tmp_path / "capture"
    sanitized = _sanitize(tmp_path, capture)
    passed = case == "success"
    assert sanitized.returncode == int(not passed)
    assert (tmp_path / "igp.raw.txt").exists() != passed
    if passed:
        assert (capture / "running-readback.set").read_text(encoding="utf-8") == _candidate()
        provenance = json.loads((capture / "provenance.json").read_text(encoding="utf-8"))
        assert provenance["readback_statement_count"] == 21
    else:
        assert not capture.exists()


@pytest.mark.parametrize(
    "condition", ["boot-conflict", "identity-change", "malformed-initial", "nested-whitespace"]
)
def test_igp_initial_and_final_scope(tmp_path, condition):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    lines = _candidate().splitlines()
    initial = ""
    if condition == "boot-conflict":
        initial = lines[0]
    if condition == "identity-change":
        initial = "set interfaces ethernet eth0 hw-id 02:00:00:00:00:42"
        lines.append("set interfaces ethernet eth0 hw-id 02:00:00:00:00:43")
    if condition == "nested-whitespace":
        lines.append("set   protocols   isis log-adjacency-changes")
    source = _readback(lines).replace(
        "ROSETTA_IGP_INITIAL_END", initial + "\nROSETTA_IGP_INITIAL_END"
    )
    if condition == "malformed-initial":
        source = source.replace("ROSETTA_IGP_INITIAL_START", "")
    (scratch / "igp.set").write_text(_candidate())
    (scratch / "igp.raw.txt").write_text(source)
    assert _sanitize(scratch, capture).returncode != 0
    assert not capture.exists()


def test_shell_forwards_igp_to_the_configuration_runner():
    shell = (ROOT / "lab/vyos/run-container.sh").read_text()
    assert "policy|ospfv3|bgpcontrols|igp)" in shell
    assert 'run-vyos-config.exp "$iso" /scratch "$1"' in shell


def test_igp_first_trial_is_path_valid_but_fails_ipv6_bfd_validation():
    rejected = (FIXTURE / "rejected-interface-only.set").read_text()
    assert len(require_valid(rejected).commands) == 20
    assert rejected == _candidate().replace(
        "set protocols bfd peer 2001:db8:19::2 source address 2001:db8:19::1\n", ""
    )
    with pytest.raises(ConfigError, match="source address"):
        parse("vyos", rejected)


def test_vyos_bfd_link_local_requires_source_address_and_interface():
    base = "set protocols bfd peer fe80::2 source "
    address = base + "address fe80::1\n"
    with pytest.raises(ConfigError, match="source interface"):
        parse("vyos", address)
    model = parse("vyos", address + base + "interface eth0\n")
    assert parse("vyos", translate("vyos", model)) == model


def test_verified_igp_capture_replays_and_rejects_semantic_drift():
    import shlex

    from opennv_rosetta import check_device

    readback = (FIXTURE / "running-readback.set").read_text()
    info = json.loads((FIXTURE / "provenance.json").read_text())
    assert info["guest_version"] == "VyOS 2026.12.24-0014-rolling"
    assert info["phase"] == "igp"
    assert info["minisign_verified"] and info["commit_readback_confirmed"]
    assert info["iso_sha256"] == (FIXTURE / "vyos-iso.sha256").read_text().split()[0]
    assert info["readback_statement_count"] == len(require_valid(readback).commands) == 21
    assert not info["bfd_session_state_asserted"] and not info["isis_adjacency_state_asserted"]
    assert [shlex.split(x) for x in readback.splitlines()] == [
        shlex.split(x) for x in _candidate().splitlines()
    ]
    assert parse("vyos", readback) == json.loads((FIXTURE / "expected.json").read_text())
    result = check_device("vyos", _candidate(), readback=readback)
    assert result.passed_offline_checks and result.comparison == "equivalent-model"
    for current, altered in [("receive '300'", "receive '500'"), ("metric '100'", "metric '101'")]:
        drift = check_device("vyos", _candidate(), readback=readback.replace(current, altered))
        assert not drift.passed_offline_checks and drift.comparison == "different"
