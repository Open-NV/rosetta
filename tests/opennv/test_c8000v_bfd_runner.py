"""Offline Expect fake for the fixed C8000V BFD readback trial."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from lab.c8000v import replay_bfd

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "lab/c8000v/run-c8000v.exp"
PLAN = ROOT / "lab/c8000v/bfd.cfg"
pytestmark = pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")

CONSOLE = r"""#!/usr/bin/env python3
import os

scenario = os.environ["BFD_SCENARIO"]
plan = [line.rstrip("\n") for line in open(os.environ["BFD_PLAN"], encoding="ascii")]
base = ["hostname ROSETTA-C8000V", "interface GigabitEthernet1", "interface GigabitEthernet2"]
blocks = {
    "interface GigabitEthernet1": [" no ip redirects"],
    "interface GigabitEthernet2": [],
}
parent = ""
reads = 0
hostname_set = False

def prompt(value):
    print(value, end="", flush=True)
    answer = input()
    with open(os.environ["BFD_TRACE"], "a", encoding="utf-8") as trace:
        trace.write(value + " => " + answer + "\n")
    return answer

assert prompt("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert prompt("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert prompt("Press RETURN to get started!") == ""
assert prompt("Router>") == "enable"
state = "Router#"

while True:
    command = prompt(state)
    if command == "configure terminal":
        state = "ROSETTA-C8000V(config)#" if hostname_set else "Router(config)#"
    elif command == "hostname ROSETTA-C8000V":
        hostname_set = True
        state = "ROSETTA-C8000V(config)#"
    elif command in {"terminal length 0", "terminal width 200"}:
        state = "ROSETTA-C8000V#"
    elif command == "end":
        parent = ""
        state = "ROSETTA-C8000V#"
    elif command == "configure terminal":
        state = "ROSETTA-C8000V(config)#"
    elif command == "show running-config":
        reads += 1
        lines = []
        for header in base:
            lines.append(header)
            lines.extend(blocks.get(header, []))
        if scenario == "wrong-parent" and reads > 1:
            lines.remove(" bfd interval 300 min_rx 300 multiplier 3")
            lines.extend(["interface Loopback99", " bfd interval 300 min_rx 300 multiplier 3"])
        if scenario == "duplicate-line" and reads > 1:
            lines.append(" no ip redirects")
        if scenario == "trailing-data":
            print("Current configuration : 4096 bytes")
            for line in lines:
                print(line)
            print("end")
            print("PRIVATE-CANARY-NEVER-EXPORT")
            state = "ROSETTA-C8000V#"
            continue
        print("Current configuration : 4096 bytes")
        for line in lines:
            print(line)
        print("end")
        state = "ROSETTA-C8000V#"
    elif command.startswith("interface "):
        if scenario == "wrong-header" and command == "interface GigabitEthernet1":
            print("% Invalid input detected")
            parent = ""
            state = "ROSETTA-C8000V(config)#"
            continue
        parent = command
        blocks.setdefault(parent, [])
        state = "ROSETTA-C8000V(config-if)#"
    else:
        if not parent:
            raise AssertionError("child command outside interface: " + command)
        if scenario == "redirect-rejected" and parent == "interface GigabitEthernet2" and command == "no ip redirects":
            print("% Invalid input detected")
            continue
        if scenario == "echo-rejected" and parent == "interface GigabitEthernet2" and command == "bfd echo":
            print("% Invalid input detected")
            continue
        if scenario == "echo-error" and parent == "interface GigabitEthernet2" and command == "bfd echo":
            print("% Cannot configure this feature")
            continue
        # IOS XE may accept the explicit default without printing it in show run.
        if parent == "interface GigabitEthernet2" and command == "bfd echo":
            continue
        shown = " " + command
        if shown not in blocks[parent]:
            blocks[parent].append(shown)
"""


def run_console(tmp_path, scenario):
    mock = tmp_path / "qemu-system-x86_64"
    mock.write_text(CONSOLE, encoding="utf-8")
    mock.chmod(0o700)
    capture = tmp_path / "bfd.private"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "BFD_SCENARIO": scenario,
            "BFD_PLAN": str(PLAN),
            "BFD_TRACE": str(tmp_path / "trace.txt"),
            "ROSETTA_C8000V_READBACK": "bfd",
            "ROSETTA_C8000V_SETTLE": "0",
        },
        capture_output=True,
        text=True,
        timeout=8,
    )
    return result, capture


def test_fake_console_records_exact_status_and_repeated_readback(tmp_path):
    result, capture = run_console(tmp_path, "accepted")
    assert result.returncode == 0, result.stderr
    outcomes, statuses = replay_bfd.verify(capture.read_bytes())
    assert statuses["gi1-header"] == statuses["gi2-header"] == "accepted"
    assert statuses["gi1-redirects"] == "preexisting"
    assert outcomes["gi1-interval"] == "observed-stable"
    assert outcomes["gi1-echo"] == "observed-stable"
    assert outcomes["gi2-redirects"] == "observed-stable"
    assert outcomes["gi2-echo"] == "accepted-unobserved"


def test_wrong_interface_header_blocks_children_and_other_port_runs(tmp_path):
    result, capture = run_console(tmp_path, "wrong-header")
    assert result.returncode == 0, result.stderr
    outcomes, statuses = replay_bfd.verify(capture.read_bytes())
    assert statuses["gi1-header"] == "rejected"
    assert all(
        statuses[row] == "parent-rejected"
        for row in ("gi1-address", "gi1-redirects", "gi1-interval", "gi1-echo")
    )
    assert statuses["gi2-header"] == "accepted"
    trace = (tmp_path / "trace.txt").read_text(encoding="utf-8")
    assert "ip address 192.0.2.2 255.255.255.252" not in trace
    assert "bfd interval 300 min_rx 300 multiplier 3" not in trace
    assert "PRIVATE-CANARY-NEVER-EXPORT" not in result.stdout + result.stderr


def test_gi2_echo_is_not_sent_after_redirect_prerequisite_rejection(tmp_path):
    result, capture = run_console(tmp_path, "redirect-rejected")
    assert result.returncode == 0, result.stderr
    outcomes, statuses = replay_bfd.verify(capture.read_bytes())
    assert statuses["gi2-redirects"] == "rejected"
    assert outcomes["gi2-echo"] == "blocked-prerequisite"
    trace = (tmp_path / "trace.txt").read_text(encoding="utf-8")
    assert " => bfd echo\n" not in trace


@pytest.mark.parametrize(
    ("scenario", "expected"), [("echo-rejected", "rejected"), ("echo-error", "error")]
)
def test_gi2_echo_cli_result_is_scoped_and_readback_stays_absent(tmp_path, scenario, expected):
    result, capture = run_console(tmp_path, scenario)
    assert result.returncode == 0, result.stderr
    outcomes, statuses = replay_bfd.verify(capture.read_bytes())
    assert statuses["gi2-echo"] == expected
    assert outcomes["gi2-echo"] == expected
    assert "Invalid input detected" not in result.stderr
    assert "Cannot configure this feature" not in result.stderr


def test_fake_console_wrong_parent_readback_never_counts_as_target(tmp_path):
    result, capture = run_console(tmp_path, "wrong-parent")
    assert result.returncode == 0, result.stderr
    outcomes, _ = replay_bfd.verify(capture.read_bytes())
    assert outcomes["gi1-interval"] == "accepted-unobserved"


def test_fake_console_rejects_malformed_or_trailing_readback(tmp_path):
    result, capture = run_console(tmp_path, "trailing-data")
    assert result.returncode != 0
    assert not capture.exists()
    assert "PRIVATE-CANARY-NEVER-EXPORT" not in result.stderr + result.stdout


def test_launcher_wires_bfd_runner_after_helpers():
    source = RUNNER.read_text(encoding="utf-8")
    # Other profiles import these same helpers in independent branches.
    branch = source.split('eq "bfd"} {', 1)[1].split("\n}", 1)[0]
    ordered = [
        "source [file join [file dirname [info script]] run-c8000v-te.exp]",
        "source [file join [file dirname [info script]] run-c8000v-eogre.exp]",
        "source [file join [file dirname [info script]] run-c8000v-handoff.exp]",
        "source [file join [file dirname [info script]] run-c8000v-bfd.exp]",
    ]
    positions = [branch.index(line) for line in [*ordered, "bfd_run", "exit 0"]]
    assert positions == sorted(positions)
