"""Run the fixed IOS XE IPv6 filter trial against a fake serial console."""

import hashlib
import os
import subprocess
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[2] / "lab/c8000v"
CONSOLE = r"""#!/usr/bin/env python3
import os
import sys
assert "virtio-net-pci,netdev=isolated0,mac=52:54:00:12:34:56" in sys.argv
assert "virtio-net-pci,netdev=isolated1,mac=52:54:00:12:34:57" in sys.argv
assert "socket,id=isolated0,udp=127.0.0.1:21701,localaddr=127.0.0.1:21711" in sys.argv
assert "socket,id=isolated1,udp=127.0.0.1:21702,localaddr=127.0.0.1:21712" in sys.argv

def prompt(value):
    print(value, end="", flush=True)
    return input()

assert prompt("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert prompt("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert prompt("Press RETURN to get started!") == ""
assert prompt("Router>") == "enable"
assert prompt("Router#") == "configure terminal"
assert prompt("Router(config)#") == "hostname ROSETTA-C8000V"
scenario = os.environ["SCENARIO"]
state = "(config)"
acl = scenario == "preexisting"
attachment = None
while True:
    command = prompt("ROSETTA-C8000V" + state + "#")
    if command == "end":
        state = ""
    elif command == "configure terminal":
        state = "(config)"
    elif command.startswith("terminal "):
        assert not state
    elif command.startswith("show "):
        assert not state
        print("NEVER-EXPORT")
        full = command == "show running-config"
        display = command.startswith("show ipv6")
        if full:
            for n, direction in ((1,"in"),(2,"out")):
                print(f"interface GigabitEthernet{n}")
                print(" description NEVER-EXPORT")
                if direction == attachment:
                    print(f" ipv6 traffic-filter LAB6 {direction}")
        if acl:
            print("IPv6 access list LAB6" if display else "ipv6 access-list LAB6")
            if display:
                print("    deny udp any host 2001:DB8::80 range 5000 5100 (9 matches) sequence 10")
                print("    permit ipv6 any any sequence 30")
            else:
                print(" sequence 10 deny udp any host 2001:DB8::80 range 5000 5100")
                print(" sequence 30 permit ipv6 any any")
                if scenario == "extra":
                    print(" remark NEVER-EXPORT")
                if scenario == "banner":
                    print("banner motd ^C\nipv6 access-list LAB6\n sequence 30 permit ipv6 any any\n^C")
                print("ipv6 access-list LAB60")
                print(" permit ipv6 any any")
        if full and scenario != "truncated":
            print("end")
    elif command.startswith("interface "):
        state = "(config-if)"
    elif command == "ipv6 access-list EDGE-MSG":
        state = "(config-ipv6-acl)"
    elif command == "ipv6 access-list LAB6":
        state = "(config-ipv6-acl)"
        acl = True
    elif command.startswith("no ipv6 traffic-filter"):
        attachment = None
    elif command.startswith("ipv6 traffic-filter"):
        attachment = command.split()[-1]
    else:
        assert state
"""
PEER = r"""#!/bin/sh
test "$1" = 65 && test "$2" = python3 && test "$3" = -I && test "$4" = /lab/acl6_peer.py || exit 1
if [ "$SCENARIO" = "bad-peer" ]; then echo NEVER-EXPORT; exit 0; fi
echo "traffic|$5|1|3|0|0|0|3|0"
"""


@pytest.mark.parametrize(
    "case", ["normal", "extra", "bad-peer", "preexisting", "truncated", "banner"]
)
def test_acl6_runner(tmp_path, case):
    plan = (LAB / "acl6.psv").read_bytes()
    digest = hashlib.sha256(plan).hexdigest()
    assert f"{digest}  /lab/acl6.psv" in (LAB / "run-container.sh").read_text()
    msg = hashlib.sha256((LAB / "acl6-messages.psv").read_bytes()).hexdigest()
    assert f"{msg}  /lab/acl6-messages.psv" in (LAB / "run-container.sh").read_text()
    for name, content in (("qemu-system-x86_64", CONSOLE), ("timeout", PEER)):
        tool = tmp_path / name
        tool.write_text(content)
        tool.chmod(0o700)
    capture = tmp_path / "acl6.psv"
    result = subprocess.run(
        ["expect", "-f", str(LAB / "run-c8000v.exp"), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "ROSETTA_C8000V_READBACK": "acl6",
            "ROSETTA_C8000V_SETTLE": "0",
            "SCENARIO": case,
        },
        capture_output=True,
        text=True,
        timeout=10,
    )
    snapshot = capture.read_text()
    assert "NEVER-EXPORT" not in snapshot + result.stdout + result.stderr
    if case in ("preexisting", "truncated"):
        assert result.returncode == 1
        assert "cmd|" not in snapshot
        return
    assert result.returncode == 0, result.stderr
    assert snapshot.startswith("version|2\n")
    assert snapshot.count("cmd|") == 25
    assert snapshot.count("-late|full|") == 4
    assert "cmd|drop|accepted" in snapshot
    assert "read|messages|section|" in snapshot
    assert snapshot.count("traffic|") == 4
    assert "ace| permit ipv6 any any\n" not in snapshot
    assert "(9 matches)" not in snapshot
    assert snapshot.count("head|IPv6 access list LAB6") == 4
    if case == "bad-peer":
        assert snapshot.count("|incomplete") == 4
    if case == "banner":
        assert snapshot.count("|invalid") == 22
        assert "ace| sequence " not in snapshot
    else:
        assert snapshot.count("ace| sequence 30 permit ipv6 any any") == 12
        assert snapshot.count("bind|1| ipv6 traffic-filter LAB6 in") == 2
        assert snapshot.count("bind|2| ipv6 traffic-filter LAB6 out") == 2
        assert snapshot.count("|unknown") == (12 if case == "extra" else 0)
