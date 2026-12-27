"""Offline tests for the optional streaming full-running-config experiment."""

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

scenario = os.environ["FULL_CONFIG_CASE"]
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
    ("vrf definition LAB-RED", "ROSETTA-C8000V(config-vrf)#"),
    ("address-family ipv4", "ROSETTA-C8000V(config-vrf-af)#"),
    ("exit-address-family", "ROSETTA-C8000V(config-vrf)#"),
    ("exit", "ROSETTA-C8000V(config)#"),
    ("interface Loopback101", "ROSETTA-C8000V(config-if)#"),
    ("description LAB-ROSETTA-LOOPBACK", "ROSETTA-C8000V(config-if)#"),
    ("ip address 192.0.2.101 255.255.255.255", "ROSETTA-C8000V(config-if)#"),
    ("no shutdown", "ROSETTA-C8000V(config-if)#"),
    ("exit", "ROSETTA-C8000V(config)#"),
    ("ip route vrf LAB-RED 198.51.100.0 255.255.255.0 Null0", "ROSETTA-C8000V(config)#"),
    ("end", "ROSETTA-C8000V#"),
]
for command, next_state in steps:
    assert prompt(state) == command
    state = next_state
if scenario == "terminal_reject":
    assert prompt(state) == "terminal length 0"
    print("% Invalid input detected")
    sys.exit(8)
assert prompt(state) == "terminal length 0"
assert prompt(state) == "show running-config"
if os.environ.get("FULL_CONFIG_QUERY_MARKER"):
    open(os.environ["FULL_CONFIG_QUERY_MARKER"], "w").write("queried")
lines = [
    "Building configuration...",
    "Current configuration : 470 bytes",
    "version 17.18",
    "!",
    "service timestamps debug datetime msec",
    "!",
    "banner motd ^C",
    "hostname DECOY-MUST-NOT-COUNT",
    "interface Loopback101",
    "^C",
    "!",
    "hostname ROSETTA-C8000V",
    "!",
    "interface GigabitEthernet0/0/0",
    " description NON_TARGET_BLOCK",
    " ip address 192.0.2.9 255.255.255.0",
    "!",
    "ip route 203.0.113.0 255.255.255.0 Null0",
    "!",
    "vrf definition LAB-RED",
    " !",
    " address-family ipv4",
    " exit-address-family",
    "!",
    "interface Loopback101",
    " description LAB-ROSETTA-LOOPBACK",
    " ip address 192.0.2.101 255.255.255.255",
    " no shutdown",
    "!",
    "ip route vrf LAB-RED 198.51.100.0 255.255.255.0 Null0",
    "end",
]
if scenario == "no_vrf_separator":
    lines.remove(" !")
if scenario == "missing_hostname":
    lines.remove("hostname ROSETTA-C8000V")
elif scenario == "duplicate_hostname":
    lines.insert(lines.index("hostname ROSETTA-C8000V") + 1, "hostname ROSETTA-C8000V")
elif scenario == "wrong_hostname":
    lines[lines.index("hostname ROSETTA-C8000V")] = "hostname OTHER-DEVICE"
elif scenario == "vrf_extra":
    lines.insert(lines.index(" address-family ipv4") + 1, " rd 64512:101")
elif scenario == "vrf_wrong_af":
    lines[lines.index(" address-family ipv4")] = " address-family ipv6"
elif scenario == "vrf_missing_footer":
    lines.remove(" exit-address-family")
elif scenario == "vrf_duplicate_footer":
    lines.insert(lines.index(" exit-address-family") + 1, " exit-address-family")
elif scenario == "duplicate_vrf":
    start = lines.index("vrf definition LAB-RED")
    stop = lines.index("!", start + 1)
    lines[stop + 1:stop + 1] = ["vrf definition LAB-RED", " !", " address-family ipv4", " exit-address-family", "!"]
elif scenario == "loop_extra":
    lines.insert(lines.index(" description LAB-ROSETTA-LOOPBACK") + 1, " ip mtu 1400")
elif scenario == "loop_missing_ip":
    lines.remove(" ip address 192.0.2.101 255.255.255.255")
elif scenario == "duplicate_loop":
    start = lines.index("interface Loopback101")
    stop = lines.index("!", start + 1)
    lines[stop + 1:stop + 1] = ["interface Loopback101", " description LAB-ROSETTA-LOOPBACK", " ip address 192.0.2.101 255.255.255.255", "!"]
elif scenario == "missing_route":
    lines.remove("ip route vrf LAB-RED 198.51.100.0 255.255.255.0 Null0")
elif scenario == "duplicate_route":
    lines.insert(lines.index("end"), "ip route vrf LAB-RED 198.51.100.0 255.255.255.0 Null0")
elif scenario == "wrong_route":
    lines[lines.index("ip route vrf LAB-RED 198.51.100.0 255.255.255.0 Null0")] = "ip route vrf LAB-RED 198.51.100.0 255.255.255.0 192.0.2.2"
elif scenario == "pagination":
    lines.insert(lines.index("!", lines.index("vrf definition LAB-RED")), "--More--")
elif scenario == "control":
    lines.insert(lines.index("version 17.18"), "\033[2J")
elif scenario == "missing_end":
    lines.remove("end")
elif scenario == "after_end":
    lines.insert(lines.index("end") + 1, "hostname ROSETTA-C8000V")
elif scenario == "banner_interrupts_vrf":
    pos = lines.index(" exit-address-family")
    lines[pos:pos+1] = ["banner motd ^C", " exit-address-family", "^C"]
elif scenario == "banner_forged_only":
    lines = [
        "banner motd ^C",
        "hostname ROSETTA-C8000V",
        "vrf definition LAB-RED",
        " address-family ipv4",
        " exit-address-family",
        "interface Loopback101",
        " description LAB-ROSETTA-LOOPBACK",
        " ip address 192.0.2.101 255.255.255.255",
        "ip route vrf LAB-RED 198.51.100.0 255.255.255.0 Null0",
        "^C",
        "end",
    ]
for line in lines:
    print(line)
print("ROSETTA-C8000V#", end="", flush=True)
"""

CASES = [
    ("success", 0),
    ("no_vrf_separator", 0),
    ("terminal_reject", 1),
    ("missing_hostname", 1),
    ("duplicate_hostname", 1),
    ("wrong_hostname", 1),
    ("vrf_extra", 1),
    ("vrf_wrong_af", 1),
    ("vrf_missing_footer", 1),
    ("vrf_duplicate_footer", 1),
    ("duplicate_vrf", 1),
    ("loop_extra", 1),
    ("loop_missing_ip", 1),
    ("duplicate_loop", 1),
    ("missing_route", 1),
    ("duplicate_route", 1),
    ("wrong_route", 1),
    ("pagination", 1),
    ("control", 1),
    ("missing_end", 1),
    ("after_end", 1),
    ("banner_forged_only", 1),
    ("banner_interrupts_vrf", 1),
]


@pytest.mark.parametrize("scenario,code", CASES)
def test_full_config_stream_is_allowlisted_and_fails_closed(tmp_path, scenario, code):
    emulator = tmp_path / "qemu-system-x86_64"
    emulator.write_text(CONSOLE, encoding="utf-8")
    emulator.chmod(0o700)
    capture = tmp_path / "full-readback.txt"
    query_marker = tmp_path / "show-command-seen"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "FULL_CONFIG_CASE": scenario,
            "FULL_CONFIG_QUERY_MARKER": str(query_marker),
            "ROSETTA_C8000V_READBACK": "full",
        },
        text=True,
        capture_output=True,
        timeout=6,
    )
    assert result.returncode == code, result.stderr
    assert capture.exists() == (code == 0)
    if scenario == "terminal_reject":
        assert not query_marker.exists()
        assert "confirmed disable terminal pagination for full readback" not in result.stderr
    else:
        assert query_marker.exists()
    if code == 0:
        evidence = capture.read_text(encoding="utf-8")
        assert "DECOY-MUST-NOT-COUNT" not in evidence
        assert "NON_TARGET_BLOCK" not in evidence
        actual = evidence.split(
            "Allowlisted lines matched while streaming full show running-config output:\n", 1
        )[1]
        assert actual.splitlines() == [
            "hostname ROSETTA-C8000V",
            "vrf definition LAB-RED",
            " address-family ipv4",
            " exit-address-family",
            "interface Loopback101",
            " description LAB-ROSETTA-LOOPBACK",
            " ip address 192.0.2.101 255.255.255.255",
            "ip route vrf LAB-RED 198.51.100.0 255.255.255.0 Null0",
        ]
    else:
        assert "Allowlisted lines matched" not in result.stdout + result.stderr
        assert "DECOY-MUST-NOT-COUNT" not in result.stdout + result.stderr


def test_full_mode_wiring_is_opt_in_and_scoped_mode_remains_default():
    lab_dir = Path(__file__).parents[2] / "lab/c8000v"
    run_script = (lab_dir / "run.sh").read_text(encoding="utf-8")
    runner = (lab_dir / "run-c8000v.exp").read_text(encoding="utf-8")
    container = (lab_dir / "run-container.sh").read_text(encoding="utf-8")
    dockerfile = (lab_dir / "Dockerfile").read_text(encoding="utf-8")
    assert "full) start_container full ;;" in run_script
    assert "-e ROSETTA_C8000V_READBACK=full" in run_script
    assert "source [file join [file dirname [info script]] run-c8000v-full-readback.exp]" in runner
    assert 'checked_command "terminal length 0"' in (
        lab_dir / "run-c8000v-full-readback.exp"
    ).read_text(encoding="utf-8")
    assert "ROSETTA_C8000V_READBACK:-scoped" in container
    assert "COPY run-c8000v-full-readback.exp" in dockerfile
