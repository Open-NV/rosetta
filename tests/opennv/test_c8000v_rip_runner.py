"""Offline fake-Expect tests for the optional autonomous C8000V RIPv2 readback."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

RUNNER = Path(__file__).parents[2] / "lab/c8000v/run-c8000v.exp"
pytestmark = pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")

CONSOLE = r"""#!/usr/bin/env python3
import os
import sys

scenario = os.environ["RIP_CONFIG_CASE"]

def prompt(value):
    print(value, end="", flush=True)
    return input()

print("Cisco IOS XE Software, Version test")
assert prompt("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert prompt("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert prompt("Press RETURN to get started!") == ""
assert prompt("Router>") == "enable"
state = "Router#"
steps = [
    ("configure terminal", "Router(config)#"),
    ("hostname ROSETTA-C8000V", "ROSETTA-C8000V(config)#"),
    ("interface GigabitEthernet2", "ROSETTA-C8000V(config-if)#"),
    ("ip address 203.0.113.1 255.255.255.0", "ROSETTA-C8000V(config-if)#"),
    ("no shutdown", "ROSETTA-C8000V(config-if)#"),
    ("exit", "ROSETTA-C8000V(config)#"),
    ("ip prefix-list PARTNER-IN seq 10 permit 198.51.100.0/24", "ROSETTA-C8000V(config)#"),
    ("ip prefix-list PARTNER-OUT seq 10 permit 203.0.113.0/24", "ROSETTA-C8000V(config)#"),
    ("interface GigabitEthernet1", "ROSETTA-C8000V(config-if)#"),
    ("description Partner Ethernet handoff", "ROSETTA-C8000V(config-if)#"),
    ("ip address 192.0.2.2 255.255.255.252", "ROSETTA-C8000V(config-if)#"),
    ("ip rip send version 2", "ROSETTA-C8000V(config-if)#"),
    ("ip rip receive version 2", "ROSETTA-C8000V(config-if)#"),
    ("no shutdown", "ROSETTA-C8000V(config-if)#"),
    ("exit", "ROSETTA-C8000V(config)#"),
    ("router rip", "ROSETTA-C8000V(config-router)#"),
    ("version 2", "ROSETTA-C8000V(config-router)#"),
    ("no auto-summary", "ROSETTA-C8000V(config-router)#"),
    ("passive-interface default", "ROSETTA-C8000V(config-router)#"),
    ("no passive-interface GigabitEthernet1", "ROSETTA-C8000V(config-router)#"),
    ("network 192.0.2.0", "ROSETTA-C8000V(config-router)#"),
    ("network 203.0.113.0", "ROSETTA-C8000V(config-router)#"),
    ("distribute-list prefix PARTNER-IN in GigabitEthernet1", "ROSETTA-C8000V(config-router)#"),
    ("distribute-list prefix PARTNER-OUT out GigabitEthernet1", "ROSETTA-C8000V(config-router)#"),
    ("end", "ROSETTA-C8000V#"),
]
for command, next_state in steps:
    assert prompt(state) == command
    state = next_state
    if scenario == "command_reject" and command == "ip rip receive version 2":
        print("% Invalid input detected")
        sys.exit(8)

if scenario == "config_reject":
    assert prompt(state) == "terminal length 0"
    print("% Invalid input detected")
    sys.exit(8)
assert prompt(state) == "terminal length 0"
if scenario == "terminal_reject":
    print("% Invalid input detected")
    sys.exit(8)
assert prompt(state) == "show running-config"
if scenario == "show_reject":
    print("% Invalid input detected")
    sys.exit(8)
if os.environ.get("RIP_CONFIG_QUERY_MARKER"):
    open(os.environ["RIP_CONFIG_QUERY_MARKER"], "w").write("queried")

lines = [
    "Building configuration...",
    "Current configuration : 510 bytes",
    "version 17.18",
    "!",
    "username PRIVATE-CANARY privilege 15 secret 9 SHOULD-NEVER-LEAK",
    "!",
    "hostname ROSETTA-C8000V",
    "!",
    "interface GigabitEthernet2",
    " ip address 203.0.113.1 255.255.255.0",
    "!",
    "ip prefix-list PARTNER-IN seq 10 permit 198.51.100.0/24",
    "ip prefix-list PARTNER-OUT seq 10 permit 203.0.113.0/24",
    "!",
    "interface GigabitEthernet1",
    " description Partner Ethernet handoff",
    " ip address 192.0.2.2 255.255.255.252",
    " ip rip send version 2",
    " ip rip receive version 2",
    "!",
    "router rip",
    " version 2",
    " no auto-summary",
    " passive-interface default",
    " no passive-interface GigabitEthernet1",
    " network 192.0.2.0",
    " network 203.0.113.0",
    " distribute-list prefix PARTNER-IN in GigabitEthernet1",
    " distribute-list prefix PARTNER-OUT out GigabitEthernet1",
    "!",
    "end",
]

if scenario == "missing_hostname":
    lines.remove("hostname ROSETTA-C8000V")
elif scenario == "duplicate_hostname":
    lines.insert(lines.index("hostname ROSETTA-C8000V") + 1, "hostname ROSETTA-C8000V")
elif scenario == "missing_prefix":
    lines.remove("ip prefix-list PARTNER-IN seq 10 permit 198.51.100.0/24")
elif scenario == "duplicate_prefix":
    lines.insert(lines.index("ip prefix-list PARTNER-IN seq 10 permit 198.51.100.0/24") + 1,
                 "ip prefix-list PARTNER-IN seq 10 permit 198.51.100.0/24")
elif scenario == "prefix_bad_context":
    lines.remove("ip prefix-list PARTNER-IN seq 10 permit 198.51.100.0/24")
    lines.insert(lines.index("router rip") + 1,
                 " ip prefix-list PARTNER-IN seq 10 permit 198.51.100.0/24")
elif scenario == "missing_g2":
    lines.remove(" ip address 203.0.113.1 255.255.255.0")
elif scenario == "g2_bad_context":
    lines.remove(" ip address 203.0.113.1 255.255.255.0")
    lines.insert(lines.index("interface GigabitEthernet1") + 1,
                 " ip address 203.0.113.1 255.255.255.0")
elif scenario == "missing_interface":
    lines.remove("interface GigabitEthernet1")
elif scenario == "duplicate_interface":
    lines.insert(lines.index("interface GigabitEthernet1") + 1, "interface GigabitEthernet1")
elif scenario == "interface_bad_context":
    lines.remove(" ip rip receive version 2")
    lines.insert(lines.index("router rip") + 1, " ip rip receive version 2")
elif scenario == "missing_rip":
    lines.remove("router rip")
elif scenario == "missing_distribute":
    lines.remove(" distribute-list prefix PARTNER-OUT out GigabitEthernet1")
elif scenario == "duplicate_distribute":
    lines.insert(lines.index(" distribute-list prefix PARTNER-IN in GigabitEthernet1") + 1,
                 " distribute-list prefix PARTNER-IN in GigabitEthernet1")
elif scenario == "rip_bad_context":
    lines.remove(" network 203.0.113.0")
    lines.insert(lines.index("interface GigabitEthernet1") + 1, " network 203.0.113.0")
elif scenario == "missing_end":
    lines.remove("end")
elif scenario == "duplicate_end":
    lines.insert(lines.index("end"), "end")
elif scenario == "truncated":
    lines = lines[:lines.index(" distribute-list prefix PARTNER-OUT out GigabitEthernet1")]
elif scenario == "banner_spoof":
    lines = ["banner motd ^C"] + lines + ["^C", "end"]
elif scenario == "pagination":
    lines.insert(lines.index("router rip"), "--More--")
elif scenario == "control":
    lines.insert(lines.index("router rip"), "\033[2J")
elif scenario == "wrong_address":
    lines[lines.index(" ip address 192.0.2.2 255.255.255.252")] = \
        " ip address 192.0.2.3 255.255.255.252"
elif scenario == "order_flexible":
    in_line = "ip prefix-list PARTNER-IN seq 10 permit 198.51.100.0/24"
    out_line = "ip prefix-list PARTNER-OUT seq 10 permit 203.0.113.0/24"
    lines[lines.index(in_line)], lines[lines.index(out_line)] = out_line, in_line
    in_network = " network 192.0.2.0"
    out_network = " network 203.0.113.0"
    lines[lines.index(in_network)], lines[lines.index(out_network)] = out_network, in_network

for line in lines:
    print(line)
print("ROSETTA-C8000V#", end="", flush=True)
"""

CASES = [
    ("success", 0),
    ("order_flexible", 0),
    ("config_reject", 1),
    ("command_reject", 1),
    ("terminal_reject", 1),
    ("show_reject", 1),
    ("missing_hostname", 1),
    ("duplicate_hostname", 1),
    ("missing_prefix", 1),
    ("duplicate_prefix", 1),
    ("prefix_bad_context", 1),
    ("missing_g2", 1),
    ("g2_bad_context", 1),
    ("missing_interface", 1),
    ("duplicate_interface", 1),
    ("interface_bad_context", 1),
    ("missing_rip", 1),
    ("missing_distribute", 1),
    ("duplicate_distribute", 1),
    ("rip_bad_context", 1),
    ("missing_end", 1),
    ("duplicate_end", 1),
    ("truncated", 1),
    ("banner_spoof", 1),
    ("pagination", 1),
    ("control", 1),
    ("wrong_address", 1),
]


@pytest.mark.parametrize("scenario,code", CASES)
def test_rip_readback_is_exact_contextual_and_fails_closed(tmp_path, scenario, code):
    emulator = tmp_path / "qemu-system-x86_64"
    emulator.write_text(CONSOLE, encoding="utf-8")
    emulator.chmod(0o700)
    capture = tmp_path / "rip-readback.txt"
    query_marker = tmp_path / "show-command-seen"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "RIP_CONFIG_CASE": scenario,
            "RIP_CONFIG_QUERY_MARKER": str(query_marker),
            "ROSETTA_C8000V_READBACK": "rip",
        },
        text=True,
        capture_output=True,
        timeout=6,
    )
    assert result.returncode == code, result.stderr
    assert capture.exists() == (code == 0)
    if scenario in {"config_reject", "command_reject", "terminal_reject"}:
        assert not query_marker.exists()
    elif scenario != "show_reject":
        assert query_marker.exists()
    assert "SHOULD-NEVER-LEAK" not in result.stdout + result.stderr
    if code == 0:
        evidence = capture.read_text(encoding="utf-8")
        assert "SHOULD-NEVER-LEAK" not in evidence
        assert "PRIVATE-CANARY" not in evidence
        actual = evidence.split(
            "Allowlisted lines matched while streaming full show running-config output:\n", 1
        )[1].splitlines()
        assert len(actual) == 19
        assert set(actual) == {
            "hostname ROSETTA-C8000V",
            "interface GigabitEthernet2",
            " ip address 203.0.113.1 255.255.255.0",
            "ip prefix-list PARTNER-IN seq 10 permit 198.51.100.0/24",
            "ip prefix-list PARTNER-OUT seq 10 permit 203.0.113.0/24",
            "interface GigabitEthernet1",
            " description Partner Ethernet handoff",
            " ip address 192.0.2.2 255.255.255.252",
            " ip rip send version 2",
            " ip rip receive version 2",
            "router rip",
            " version 2",
            " no auto-summary",
            " passive-interface default",
            " no passive-interface GigabitEthernet1",
            " network 192.0.2.0",
            " network 203.0.113.0",
            " distribute-list prefix PARTNER-IN in GigabitEthernet1",
            " distribute-list prefix PARTNER-OUT out GigabitEthernet1",
        }
    else:
        assert "Allowlisted lines matched" not in result.stdout + result.stderr


def test_rip_readback_mode_is_opt_in_and_has_its_own_validation_branch():
    runner = RUNNER.read_text(encoding="utf-8")
    assert "ROSETTA_C8000V_READBACK" in runner
    assert '"rip"' in runner or "rip-readback" in runner


@pytest.mark.parametrize(
    "scenario,peer_status,expected",
    [("success", 0, 0), ("success", 1, 1), ("missing_hostname", 0, 1)],
)
def test_partner_is_opt_in_and_gated_by_projected_readback(
    tmp_path, scenario, peer_status, expected
):
    emulator = tmp_path / "qemu-system-x86_64"
    wiring = """
assert [arg for arg in sys.argv if arg.startswith("socket,")] == [
    "socket,id=isolated0,udp=127.0.0.1:21701,localaddr=127.0.0.1:21711",
    "socket,id=isolated1,udp=127.0.0.1:21702,localaddr=127.0.0.1:21712",
]
assert not any(arg.startswith(("hubport,", "tap,", "user,")) for arg in sys.argv)
"""
    emulator.write_text(CONSOLE.replace("import sys", "import sys\n" + wiring))
    emulator.chmod(0o700)
    marker = tmp_path / "invoked"
    stub = tmp_path / "timeout"
    stub.write_text(
        '#!/bin/sh\n[ "$*" = "430 python3 -I /lab/rip_peer.py" ] || exit 2\ntouch "$MARKER"\nexit "$RESULT"\n'
    )
    stub.chmod(0o700)
    capture = tmp_path / "selected.txt"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "RIP_CONFIG_CASE": scenario,
            "RIP_CONFIG_QUERY_MARKER": str(tmp_path / "query"),
            "ROSETTA_C8000V_READBACK": "rip-peer",
            "RESULT": str(peer_status),
            "MARKER": str(marker),
        },
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == expected, result.stderr
    assert capture.exists() == marker.exists() == (scenario == "success")
