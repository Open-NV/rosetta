"""Exercise the serial state machine with a fake console. No image is run."""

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


def prompt(value):
    print(value, end="", flush=True)
    return input()


scenario = os.environ["TEST_CONSOLE"]
if scenario == "setup-out-of-order":
    prompt("Enter enable secret: ")
    sys.exit(8)
if scenario == "terms":
    prompt("Do you accept the license terms? [yes/no]: ")
    sys.exit(8)
if scenario == "password":
    prompt("Password: ")
    sys.exit(8)
print("Cisco IOS XE Software, Version test")
print("Use of this software implies acceptance of license terms.")
assert prompt("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
if scenario in {"setup","setup-repeat"}:
    secret = prompt("Enter enable secret: ")
    assert len(secret)==24
    assert all(a!=b for a,b in zip(secret,secret[1:]))
    if scenario=="setup-repeat":
        prompt("Enter enable secret: ")
        sys.exit(8)
    assert prompt("Confirm enable secret: ") == secret
    print("[0] Go to the IOS command prompt without saving this config.")
    assert prompt("Enter your selection [2]: ") == "0"
else:
    assert prompt("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert prompt("Press RETURN to get started!") == ""
assert prompt("Router>") == "enable"
if scenario == "setup":
    assert prompt("Password: ") == secret
state = "Router#"
for mode in ["config","config","config-vrf","config-vrf-af","config-vrf","config","config-if","config-if","config-if","config-if","config","config",""]:
    command = prompt(state)
    if scenario == "invalid" and command.startswith("ip address"):
        print("% Invalid input detected")
        prompt(state)
        sys.exit(8)
    name = "Router" if command=="configure terminal" else "ROSETTA-C8000V"
    state = name + ("("+mode+")" if mode else "") + "#"
for n in range(4):
    command = prompt(state)
    assert command.startswith("show running-config | ")
    assert "^" not in command
    if "hostname" in command:
        assert command == "show running-config | include hostname"
        if scenario == "missing_hostname":
            pass
        elif scenario == "noise":
            print("NOTICE: REDACTME")
            print("noise hostname ROSETTA-C8000V")
        elif scenario == "console_log":
            print("*Dec 27 12:00:00.000: %SYS-5-CONFIG_I: configured from console")
            print("hostname ROSETTA-C8000V")
        elif scenario == "echo_only":
            print("ROSETTA-C8000V#show running-config | include hostname")
        elif scenario == "ansi_control":
            print("\033[2Jhostname ROSETTA-C8000V")
        elif scenario == "ansi_trailing":
            print("\033[32mhostname ROSETTA-C8000V \t\033[0m")
        else:
            print("hostname ROSETTA-C8000V")
        if scenario == "repeated":
            print("hostname ROSETTA-C8000V")
    elif "interface" in command:
        parent = "interface Loopback102" if scenario == "other_parent" else "interface Loopback101"
        if scenario == "wrong_context":
            print("interface Loopback101")
            parent = "interface Loopback102"
        lines = [parent, " description LAB-ROSETTA-LOOPBACK", " ip address 192.0.2.101 255.255.255.255"]
        if scenario == "ansi_trailing":
            print("\n".join("\033[36m" + line + "  \033[0m" for line in lines))
        elif scenario == "out_of_order":
            print("\n".join([lines[1], lines[0], lines[2]]))
        else:
            print("\n".join(lines))
    elif "ip route" in command:
        if scenario != "missing":
            print("ip route vrf LAB-RED 198.51.100.0 255.255.255.0 Null0")
    else:
        lines = ["vrf definition LAB-RED", " !", " address-family ipv4", " exit-address-family"]
        if scenario == "vrf_no_separator":
            lines = ["vrf definition LAB-RED", " address-family ipv4", " exit-address-family"]
        elif scenario == "vrf_missing_footer":
            lines = ["vrf definition LAB-RED", " !", " address-family ipv4"]
        elif scenario == "vrf_footer_early":
            lines = ["vrf definition LAB-RED", " exit-address-family", " address-family ipv4"]
        elif scenario == "vrf_duplicate_footer":
            lines = ["vrf definition LAB-RED", " !", " address-family ipv4", " exit-address-family", " exit-address-family"]
        elif scenario == "vrf_other_family":
            lines = ["vrf definition LAB-RED", " !", " address-family ipv4", " address-family ipv6", " exit-address-family"]
        elif scenario == "vrf_extra_separator":
            lines = ["vrf definition LAB-RED", " !", " !", " address-family ipv4", " exit-address-family"]
        if scenario == "ansi_trailing":
            print("\n".join("\033[33m" + line + " \t\033[0m" for line in lines))
        else:
            print("\n".join(lines))
if scenario == "prompt_suffix":
    print("noise ROSETTA-C8000V#", end="", flush=True)
    sys.exit(8)
if scenario == "ansi_trailing":
    print("\033[32m" + state + "\033[0m", end="", flush=True)
else:
    print(state, end="", flush=True)
"""


@pytest.mark.parametrize(
    "scenario,code",
    [
        ("setup", 0),
        ("setup-repeat", 2),
        ("setup-out-of-order", 2),
        ("classic", 0),
        ("terms", 2),
        ("password", 2),
        ("invalid", 1),
        ("missing", 1),
        ("other_parent", 1),
        ("wrong_context", 1),
        ("noise", 1),
        ("repeated", 1),
        ("missing_hostname", 1),
        ("console_log", 1),
        ("echo_only", 1),
        ("ansi_control", 1),
        ("out_of_order", 1),
        ("ansi_trailing", 0),
        ("vrf_no_separator", 0),
        ("vrf_missing_footer", 1),
        ("vrf_footer_early", 1),
        ("vrf_duplicate_footer", 1),
        ("vrf_other_family", 1),
        ("vrf_extra_separator", 1),
        ("prompt_suffix", 1),
    ],
)
def test_fresh_console_responses(tmp_path, scenario, code):
    emulator = tmp_path / "qemu-system-x86_64"
    emulator.write_text(CONSOLE)
    emulator.chmod(0o700)
    capture = tmp_path / "readback.txt"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "TEST_CONSOLE": scenario,
        },
        text=True,
        capture_output=True,
        timeout=5,
    )
    assert result.returncode == code, result.stderr
    if scenario == "setup-repeat":
        assert "repeated setup prompt" in result.stderr
    if scenario == "setup-out-of-order":
        assert "out-of-order setup prompt" in result.stderr
    assert "Aa1!" not in result.stdout + result.stderr
    assert "REDACTME" not in result.stdout + result.stderr
    assert capture.exists() == (code == 0)
    if scenario == "missing_hostname":
        assert (
            "reason=incomplete-response response_lines=0 matched_lines=0 required_lines=1"
            in result.stderr
        )
        assert "hostname ROSETTA-C8000V" not in result.stderr
    if scenario in {"noise", "console_log", "ansi_control", "out_of_order", "echo_only"}:
        assert "C8000V stage: readback mismatch" in result.stderr
        assert "hostname ROSETTA-C8000V" not in result.stderr
    if scenario == "echo_only":
        assert "echo_lines=2" in result.stderr
        assert "response_lines=0" in result.stderr
    if code == 0:
        evidence = capture.read_text()
        assert all(
            marker not in evidence + result.stdout + result.stderr
            for marker in ("Aa1!", "Confirm enable secret")
        )
        observed = evidence.split("Matched lines from actual show running-config serial output:\n")[
            1
        ]
        assert len(observed.splitlines()) == 8
        assert "no shutdown" not in observed
        assert observed.count("interface Loopback101") == 1
        assert " address-family ipv4" in observed
        assert " exit-address-family" in observed
        assert " description LAB-ROSETTA-LOOPBACK" in observed


def test_overall_deadline_expiry_is_immediate_with_fake_clock(tmp_path):
    emulator = tmp_path / "qemu-system-x86_64"
    emulator.write_text(CONSOLE)
    emulator.chmod(0o700)
    capture = tmp_path / "readback.txt"
    wrapper = tmp_path / "fake-clock.exp"
    wrapper.write_text(
        r"""rename ::clock ::real_clock
set ::clock_call 0
proc ::clock {subcommand args} {
    if {$subcommand eq "milliseconds"} {
        incr ::clock_call
        if {$::clock_call == 1} { return 100000 }
        return [expr {100000 + (50 * 60 * 1000) - 30000 + 1000}]
    }
    return [uplevel 1 [list ::real_clock $subcommand {*}$args]]
}
set runner [lindex $::argv 2]
set ::argv [lrange $::argv 0 1]
source $runner
"""
    )
    result = subprocess.run(
        ["expect", "-f", str(wrapper), "dummy.qcow2", str(capture), str(RUNNER)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "TEST_CONSOLE": "classic",
        },
        text=True,
        capture_output=True,
        timeout=5,
    )
    assert result.returncode == 124, result.stderr
    assert (
        "C8000V stage: timed out during boot: waiting for the privileged IOS XE prompt (overall deadline)"
        in result.stderr
    )
    assert not capture.exists()
