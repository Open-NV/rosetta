from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from opennv_rosetta import inspect, parse, translate
from opennv_rosetta.sflow import Projection as SFlowProjection
from opennv_rosetta.vyos_bridge_filter import Projection as BridgeFilterProjection
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]
LAB = ROOT / "lab/vyos"
ACCESS = LAB / "access"
SANITIZER = LAB / "sanitize-config-capture.py"
EXPECT_RUNNER = LAB / "run-vyos-config.exp"
CANDIDATE = ACCESS / "candidate.set"
COUNT = 14


def _candidate() -> str:
    return CANDIDATE.read_text(encoding="utf-8")


def _raw(lines: list[str], *, version: str = "VyOS 2026.12.24-0014-rolling") -> str:
    return "\n".join(
        [
            "ROSETTA_ACCESS_INITIAL_START",
            "show configuration commands",
            "set interfaces ethernet eth0 hw-id '02:00:00:00:00:01'",
            "set interfaces ethernet eth1 hw-id '02:00:00:00:00:02'",
            "ROSETTA_ACCESS_INITIAL_END",
            f"Version: {version}",
            "ROSETTA_ACCESS_READBACK_START",
            "show configuration commands",
            "set interfaces ethernet eth0 hw-id '02:00:00:00:00:01'",
            "set interfaces ethernet eth1 hw-id '02:00:00:00:00:02'",
            *lines,
            "ROSETTA_ACCESS_READBACK_END",
            "",
        ]
    )


def _sanitize(scratch: Path, capture: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SANITIZER), str(scratch), str(capture), "access"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )


def test_candidate_has_valid_pinned_paths_and_feature_projections() -> None:
    source = _candidate()
    assert len(require_valid(source).commands) == COUNT
    statements = inspect("vyos", source).statements
    bridge = BridgeFilterProjection("vyos")
    sflow = SFlowProjection("vyos")
    for statement in statements:
        if statement.fields[:3] == ("set", "firewall", "bridge"):
            assert bridge.consume(statement)
        elif statement.fields[:3] == ("set", "system", "sflow"):
            assert sflow.consume(statement)
    assert bridge.data() is not None
    assert sflow.data() == {
        "profile": "vyos",
        "agent-interface": "br10",
        "interface": [{"name": "eth0"}, {"name": "eth1"}],
        "polling": 10,
        "sampling-rate": 100,
        "vyos-server": [{"address": "192.0.2.11", "port": 6343}],
    }
    assert all(
        line.startswith("set ")
        and line.isprintable()
        and not any(token in line.lower() for token in ("delete ", "password", "secret", "run "))
        for line in source.splitlines()
    )


def test_integrated_candidate_round_trips_and_keeps_the_local_scope() -> None:
    source = _candidate()
    model = parse("vyos", source)
    assert parse("vyos", translate("vyos", model)) == model
    device = model["opennv-rosetta:device"]
    assert device["vyos-bridge-filter"]["filter-set"][0]["hook"] == "forward"
    assert device["sflow"]["agent-interface"] == "br10"
    bridge = next(
        row["config"] for row in device["interfaces"]["interface"] if row["name"] == "br10"
    )
    assert bridge["address"] == ["192.0.2.10/29"]
    assert {row["interface"] for row in bridge["vyos-bridge"]["bridge-member"]} == {
        "eth0",
        "eth1",
    }


@pytest.mark.parametrize(
    "mutation",
    [
        "missing",
        "duplicate",
        "unexpected-firewall",
        "unexpected-sflow",
        "wrong-version",
        "bad-marker",
        "changed-hw-id",
    ],
)
def test_sanitizer_rejects_incomplete_or_unscoped_readback(tmp_path: Path, mutation: str) -> None:
    candidate = _candidate()
    lines = candidate.splitlines()
    raw = _raw(lines)
    if mutation == "missing":
        raw = _raw(lines[:-1])
    elif mutation == "duplicate":
        raw = _raw(lines + [lines[-1]])
    elif mutation == "unexpected-firewall":
        raw = _raw(lines + ["set firewall bridge forward filter rule 30 action accept"])
    elif mutation == "unexpected-sflow":
        raw = _raw(lines + ["set system sflow enable-egress"])
    elif mutation == "wrong-version":
        raw = _raw(lines, version="VyOS 2026.12.23-0014-rolling")
    elif mutation == "bad-marker":
        raw = raw.replace("ROSETTA_ACCESS_READBACK_END", "BAD_END")
    elif mutation == "changed-hw-id":
        old = "02:00:00:00:00:02"
        before, separator, after = raw.rpartition(old)
        assert separator
        raw = before + "02:00:00:00:00:03" + after
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    (scratch / "access.set").write_text(candidate, encoding="utf-8")
    (scratch / "access.raw.txt").write_text(raw, encoding="utf-8")

    result = _sanitize(scratch, capture)
    assert result.returncode != 0
    assert not capture.exists()
    assert (scratch / "access.raw.txt").exists()


def test_sanitizer_writes_only_allowlisted_access_evidence(tmp_path: Path) -> None:
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    candidate = _candidate()
    (scratch / "access.set").write_text(candidate, encoding="utf-8")
    (scratch / "access.raw.txt").write_text(_raw(candidate.splitlines()), encoding="utf-8")
    result = _sanitize(scratch, capture)
    assert result.returncode == 0, result.stderr
    assert not (scratch / "access.raw.txt").exists()
    assert (capture / "candidate.set").read_text(encoding="utf-8") == candidate
    assert (capture / "running-readback.set").read_text(encoding="utf-8") == candidate
    provenance = json.loads((capture / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["phase"] == "access"
    assert provenance["readback_statement_count"] == COUNT
    assert provenance["prerequisites"] == ["eth0", "eth1"]
    assert provenance["configured_bridge"] == "br10"
    assert provenance["bridge_packet_filtering_asserted"] is False
    assert provenance["sflow_export_asserted"] is False
    assert provenance["collector_reachability_asserted"] is False
    exported = "".join(path.read_text(encoding="utf-8") for path in capture.iterdir())
    assert "02:00:00:00:00:01" not in exported
    assert "02:00:00:00:00:02" not in exported
    assert all(path.stat().st_mode & 0o077 == 0 for path in capture.iterdir())


FAKE_CONSOLE = r"""#!/usr/bin/env python3
import os
import sys

def prompt(label):
    print(label, end="", flush=True)
    return input()

case = os.environ["VYOS_ACCESS_CASE"]
assert "hubport,id=net0,hubid=0" in sys.argv
assert "hubport,id=net1,hubid=1" in sys.argv
assert prompt("VYOS login: ") == "vyos"
assert prompt("Password: ") == "DO_NOT_EXPORT"
op, cfg = "vyos@unit:~$ ", "vyos@unit# "
assert prompt(op) == "set terminal length 0"
assert prompt(op) == "show configuration commands"
print("set interfaces ethernet eth0 hw-id '02:00:00:00:00:01'")
print("set interfaces ethernet eth1 hw-id '02:00:00:00:00:02'")
assert prompt(op) == "configure"
candidate = [line for line in open(os.environ["VYOS_CANDIDATE"], encoding="utf-8").read().splitlines() if line]
for line in candidate:
    assert prompt(cfg) == line
    if case == "reject-command" and line.startswith("set firewall bridge "):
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
print("set interfaces ethernet eth0 hw-id '02:00:00:00:00:01'")
print("set interfaces ethernet eth1 hw-id '02:00:00:00:00:02'")
for line in (candidate[:-1] if case == "missing" else candidate):
    print(line)
if case == "duplicate":
    print(candidate[-1])
if case == "unexpected":
    print("set system sflow enable-egress")
assert prompt(op) == "sudo poweroff"
"""


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
@pytest.mark.parametrize(
    "case", ["success", "reject-command", "reject-commit", "missing", "duplicate", "unexpected"]
)
def test_expect_runner_uses_two_isolated_guest_ports_and_sanitizes(
    tmp_path: Path, case: str
) -> None:
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(FAKE_CONSOLE, encoding="utf-8")
    fake.chmod(0o700)
    (tmp_path / "vyos-password").write_text("DO_NOT_EXPORT", encoding="utf-8")
    candidate = tmp_path / "access.set"
    candidate.write_text(_candidate(), encoding="utf-8")
    result = subprocess.run(
        ["expect", "-f", str(EXPECT_RUNNER), "unused.iso", str(tmp_path), "access"],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "VYOS_ACCESS_CASE": case,
            "VYOS_CANDIDATE": str(candidate),
        },
        capture_output=True,
        text=True,
        timeout=8,
    )
    assert "DO_NOT_EXPORT" not in result.stdout + result.stderr
    assert result.returncode == int(case in {"reject-command", "reject-commit"}), result.stderr
    raw = tmp_path / "access.raw.txt"
    if case in {"reject-command", "reject-commit"}:
        assert raw.exists()
        return
    capture = tmp_path / "capture"
    sanitized = _sanitize(tmp_path, capture)
    assert "DO_NOT_EXPORT" not in sanitized.stdout + sanitized.stderr
    if case == "success":
        assert sanitized.returncode == 0, sanitized.stderr
        assert not raw.exists()
    else:
        assert sanitized.returncode != 0
        assert not capture.exists()
        assert raw.exists()


@pytest.mark.parametrize("change", ["none", "new", "lost", "extra", "duplicate", "changed"])
def test_exact_boot_port_declarations_only(tmp_path, change):
    candidate = _candidate()
    initial, after = _raw(candidate.splitlines()).split("ROSETTA_ACCESS_INITIAL_END")
    for index in (0, 1):
        hw = f"set interfaces ethernet eth{index} hw-id '02:00:00:00:00:0{index + 1}'"
        bare = f"set interfaces ethernet eth{index}"
        initial = initial.replace(hw, bare)
        after = after.replace(hw, bare)
    first = "set interfaces ethernet eth0"
    if change == "new":
        initial = initial.replace(first, "")
    elif change == "lost":
        after = after.replace(first, "")
    elif change == "extra":
        after = after.replace(first, first + "\n" + first + " mtu '9000'")
    elif change == "duplicate":
        after = after.replace(first, first + "\n" + first)
    elif change == "changed":
        after = after.replace(first, first + " disable")
    scratch, capture = tmp_path / "scratch", tmp_path / "observed"
    scratch.mkdir()
    (scratch / "access.set").write_text(candidate)
    (scratch / "access.raw.txt").write_text(initial + "ROSETTA_ACCESS_INITIAL_END" + after)
    result = _sanitize(scratch, capture)
    assert (result.returncode == 0) == (change == "none")
    if change == "none":
        assert (capture / "running-readback.set").read_text() == candidate
    else:
        assert not capture.exists()


def test_observed_access_capture_keeps_all_commands_and_limits():
    from opennv_rosetta import parse, translate

    folder = ROOT / "fixtures/captures/vyos/access"
    assert (folder / "candidate.set").read_text() == _candidate()
    observed = (folder / "running-readback.set").read_text()
    require_valid(observed)
    assert len(observed.splitlines()) == COUNT
    assert "hw-id" not in observed
    actual = parse("vyos", observed)
    assert actual == parse("vyos", _candidate()) == parse("vyos", translate("vyos", actual))
    record = json.loads((folder / "provenance.json").read_text())
    assert record["readback_statement_count"] == COUNT
    assert record["minisign_verified"] and record["commit_readback_confirmed"]
    assert record["iso_sha256"] == (folder.parent / "links/vyos-iso.sha256").read_text().split()[0]
    assert record["iso_sha256"] == (folder / "vyos-iso.sha256").read_text().split()[0]
    assert not any(
        record[key]
        for key in (
            "bridge_packet_filtering_asserted",
            "sflow_export_asserted",
            "collector_reachability_asserted",
        )
    )
