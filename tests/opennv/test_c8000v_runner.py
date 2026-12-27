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
if scenario == "terms":
    prompt("Do you accept the license terms? [yes/no]: ")
    sys.exit(8)
if scenario == "password":
    prompt("Password: ")
    sys.exit(8)
print("Cisco IOS XE Software, Version test")
print("Use of this software implies acceptance of license terms.")
assert prompt("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
if scenario == "setup":
    secret = prompt("Enter enable secret: ")
    assert len(secret) > 10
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
        else:
            print("hostname ROSETTA-C8000V")
        if scenario == "repeated":
            print("hostname ROSETTA-C8000V")
    elif "interface" in command:
        parent = "interface Loopback102" if scenario == "other_parent" else "interface Loopback101"
        if scenario == "wrong_context":
            print("interface Loopback101")
            parent = "interface Loopback102"
        print(parent+"\n description LAB-ROSETTA-LOOPBACK\n ip address 192.0.2.101 255.255.255.255")
    elif "ip route" in command:
        if scenario != "missing":
            print("ip route vrf LAB-RED 198.51.100.0 255.255.255.0 Null0")
    else:
        print("vrf definition LAB-RED\n address-family ipv4")
print(state, end="", flush=True)
"""


@pytest.mark.parametrize(
    "scenario,code",
    [
        ("setup", 0),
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
    assert "REDACTME" not in result.stdout + result.stderr
    assert capture.exists() == (code == 0)
    if scenario == "missing_hostname":
        assert "response_lines=0 matched_lines=0 required_lines=1" in result.stderr
        assert "hostname ROSETTA-C8000V" not in result.stderr
    if code == 0:
        evidence = capture.read_text()
        assert all(
            marker not in evidence + result.stdout + result.stderr
            for marker in ("Aa1!", "Confirm enable secret")
        )
        observed = evidence.split("Matched lines from actual show running-config serial output:\n")[
            1
        ]
        assert len(observed.splitlines()) == 7
        assert "no shutdown" not in observed
        assert observed.count("interface Loopback101") == 1
        assert " address-family ipv4" in observed
        assert " description LAB-ROSETTA-LOOPBACK" in observed
