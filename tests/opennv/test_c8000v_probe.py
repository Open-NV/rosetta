"""Exercise the IOS XE comparison on a fake serial console, without a guest."""

import hashlib
import os
import subprocess
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[2] / "lab/c8000v"
PLAN = LAB / "probe.psv"
CONSOLE = r"""#!/usr/bin/env python3
import os

scenario = os.environ["SCENARIO"]
parent = ""
changed = False
applied = False

def prompt(value):
    print(value, end="", flush=True)
    return input()

assert prompt("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert prompt("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert prompt("Press RETURN to get started!") == ""
assert prompt("Router>") == "enable"
assert prompt("Router#") == "configure terminal"
assert prompt("Router(config)#") == "hostname ROSETTA-C8000V"
state = "(config)"
while True:
    command = prompt("ROSETTA-C8000V" + state + "#")
    if command == "end":
        parent = ""
        state = ""
    elif command == "configure terminal":
        state = "(config)"
    elif command.startswith("terminal "):
        assert not state
    elif command.startswith("show "):
        assert not state
        print("EXCLUDED-CONSOLE-VALUE")
        if " all |" in command:
            print("ip routing\nip ssh version 2")
        elif " include " in command and applied:
            print("ip ssh time-out 60" if changed else "ip ssh time-out 45")
        elif "interface GigabitEthernet1" in command:
            print("interface GigabitEthernet1")
            if applied:
                print(" ipv6 nd ra lifetime 601" if changed else " ipv6 nd ra lifetime 600")
                if scenario == "duplicate":
                    print(" ipv6 nd ra lifetime 601" if changed else " ipv6 nd ra lifetime 600")
            if not applied or changed:
                print(" shutdown")
            print("interface GigabitEthernet10\n vrrp 1 ip 192.0.2.1")
        elif "line con" in command and applied:
            print("line con 0")
            print(" exec-timeout 5 30" if changed else " exec-timeout 15 30")
        elif "access-list LAB6" in command and applied:
            print("IPv6 access list LAB6" if command.startswith("show ipv6") else "ipv6 access-list LAB6")
            if scenario == "leading":
                print(" sequence 10 deny udp any host 2001:DB8::80 range 5000 5100")
                print(" sequence 30 permit ipv6 any any")
            else:
                print(" deny udp any host 2001:DB8::80 range 5000 5100")
            if scenario == "bad":
                print("% Invalid input")
            if scenario == "banner":
                print("banner motd ^C\nipv6 access-list LAB6\n permit ipv6 any any\n^C")
    elif command.startswith(("line console ", "interface ", "ipv6 access-list ", "vrf definition ")):
        assert state == "(config)"
        if scenario == "reject" and command == "ipv6 access-list LAB6":
            print("% Invalid input")
        else:
            parent = command
            state = "(config-if)"
    elif command.startswith(("deny ", "permit ")):
        assert parent == "ipv6 access-list LAB6"
    elif command == "address-family ipv4":
        assert parent == "vrf definition Mgmt-vrf"
        state = "(config-vrf-af)"
    elif command == "ip ssh version 2":
        applied = True
    elif command == "ip ssh time-out 60":
        changed = True
    elif command.startswith("vrrp "):
        print("% Command rejected")
"""


def test_plan_pinned():
    digest = hashlib.sha256(PLAN.read_bytes()).hexdigest()
    assert f"{digest}  /lab/probe.psv" in (LAB / "run-container.sh").read_text()


@pytest.mark.parametrize("scenario", ["normal", "bad", "banner", "duplicate", "reject", "leading"])
def test_probe(tmp_path, scenario):
    mock = tmp_path / "qemu-system-x86_64"
    mock.write_text(CONSOLE)
    mock.chmod(0o700)
    capture = tmp_path / "projection.txt"
    result = subprocess.run(
        ["expect", "-f", str(LAB / "run-c8000v.exp"), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "ROSETTA_C8000V_READBACK": "probe",
            "ROSETTA_C8000V_SETTLE": "0",
            "SCENARIO": scenario,
        },
        capture_output=True,
        text=True,
        timeout=8,
    )
    assert result.returncode == 0, result.stderr
    snapshot = capture.read_text()
    assert "EXCLUDED-CONSOLE-VALUE" not in snapshot + result.stdout + result.stderr
    assert "cmd|vrrp|rejected" in snapshot
    assert "cmd|mgmt-af|accepted" in snapshot
    assert "cmd|ext6|" + ("parent-rejected" if scenario == "reject" else "accepted") in snapshot
    assert "seen|before|defaults||ip ssh version 2" in snapshot
    assert "seen|before|normal||ip ssh version 2" not in snapshot
    assert "vrrp 1 ip" not in snapshot
    assert "seen|change-2|console|line con 0| exec-timeout 5 30" in snapshot
    if scenario in {"bad", "banner"}:
        assert "read|apply-1|acl|invalid" in snapshot
        assert "seen|apply-1|acl|" not in snapshot
    elif scenario == "leading":
        assert (
            "seen|apply-1|acl|ipv6 access-list LAB6| sequence 10 deny udp any host 2001:DB8::80 range 5000 5100"
            in snapshot
        )
        assert "seen|apply-1|acl|ipv6 access-list LAB6| sequence 30 permit ipv6 any any" in snapshot
    else:
        assert (
            "seen|apply-1|acl|ipv6 access-list LAB6| deny udp any host 2001:DB8::80 range 5000 5100"
            in snapshot
        )
    if scenario == "duplicate":
        assert "read|change-2|port1|invalid" in snapshot
        assert "seen|change-2|port1|" not in snapshot
    else:
        assert "seen|apply-2|port1|interface GigabitEthernet1| ipv6 nd ra lifetime 600" in snapshot
        assert "seen|change-2|port1|interface GigabitEthernet1| ipv6 nd ra lifetime 601" in snapshot
