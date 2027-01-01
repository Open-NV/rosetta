"""Exercise portable IPv4/IPv6 ACL readback with a fake IOS XE console."""

import hashlib
import os
import subprocess
from pathlib import Path

import pytest

from lab import acl_delivery as delivery

LAB = Path(__file__).resolve().parents[2] / "lab/c8000v"
RUNNER = LAB / "run-c8000v.exp"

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
attached = False
configured = False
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
        full = command == "show running-config"
        if full:
            if scenario == "preexisting":
                print("ip access-list extended WEB4\n 10 permit ip any any")
            elif configured:
                print("ip access-list extended WEB4")
                print(" 10 permit tcp 192.0.2.0 0.0.0.255 host 198.51.100.10 eq 443")
                print(" 20 permit udp host 192.0.2.53 any range 5300 5310")
                print(" 90 deny ip any any")
                if scenario == "extra":
                    print(" 50 permit tcp any any eq 23")
                print("!")
                print("ipv6 access-list WEB6")
                print(" permit tcp 2001:db8:1::/64 host 2001:db8:2::10 eq 443 sequence 10")
                print(" permit udp host 2001:db8:1::53 any range 5300 5310 sequence 20")
                print(" deny ipv6 any any sequence 90")
                print("!")
            if configured:
                print("interface GigabitEthernet1")
                print(" description ROSETTA-ACL")
                if attached:
                    print(" ip access-group WEB4 in")
                    print(" ipv6 traffic-filter WEB6 out")
                print("!")
                if scenario == "banner":
                    print("banner motd ^C\nNEVER-EXPORT\nip access-list extended WEB4\n^C")
            if scenario != "missing-end":
                print("end")
        elif command.startswith("show ipv6 access-list WEB6"):
            print("IPv6 access list WEB6")
            print("    permit tcp 2001:db8:1::/64 host 2001:db8:2::10 eq 443 sequence 10")
            print("    permit udp host 2001:db8:1::53 any range 5300 5310 sequence 20")
            print("    deny ipv6 any any sequence 90")
        elif command.startswith("show ip access-list WEB4"):
            print("Extended IP access list WEB4")
            print("    10 permit tcp 192.0.2.0 0.0.0.255 host 198.51.100.10 eq 443")
            print("    20 permit udp host 192.0.2.53 any range 5300 5310")
            print("    90 deny ip any any")
    elif command.startswith("interface "):
        state = "(config-if)"
    elif command.startswith("ip access-list extended WEB4") or command == "ipv6 access-list WEB6":
        state = "(config-acl)"
        configured = True
    elif command == "ip access-group WEB4 in" or command == "ipv6 traffic-filter WEB6 out":
        attached = True
    elif command.startswith("no ip access-group WEB4") or command.startswith("no ipv6 traffic-filter WEB6"):
        attached = False
    else:
        assert state
"""

PEER = r"""#!/bin/sh
test "$1" = 65 && test "$2" = python3 && test "$3" = -I && test "$4" = /lab/acl_portable_peer.py || exit 1
if [ "$SCENARIO" = bad-peer ]; then echo garbage; exit 0; fi
if [ "$SCENARIO" = peer-not-ready ]; then ready=0; else ready=1; fi
printf 'traffic|%s|%s' "$5" "$ready"
i=1
while [ "$i" -le 20 ]; do printf '|1'; i=$((i + 1)); done
echo '|0'
"""


@pytest.mark.parametrize(
    "case",
    ["normal", "extra", "bad-peer", "peer-not-ready", "preexisting", "missing-end", "banner"],
)
def test_acl_portable_runner(tmp_path, case):
    for name, content in (("qemu-system-x86_64", CONSOLE), ("timeout", PEER)):
        tool = tmp_path / name
        tool.write_text(content)
        tool.chmod(0o700)
    capture = tmp_path / "acl-portable.psv"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "ROSETTA_C8000V_READBACK": "acl-portable",
            "ROSETTA_C8000V_SETTLE": "0",
            "SCENARIO": case,
        },
        capture_output=True,
        text=True,
        timeout=10,
    )
    snapshot = capture.read_text() if capture.exists() else ""
    assert capture.exists(), (
        f"runner did not create its capture (rc={result.returncode}): {result.stderr}"
    )
    assert "NEVER-EXPORT" not in snapshot + result.stdout + result.stderr
    if case in ("preexisting", "missing-end"):
        assert result.returncode == 1
        assert "traffic|" not in snapshot
        return
    assert result.returncode == 0, result.stderr
    assert snapshot.startswith("version|1\nread|before|ok\n")
    assert snapshot.count("cmd|") == 26
    for phase in ("unbound", "attached", "detached", "reapplied"):
        if case == "bad-peer":
            assert f"traffic|{phase}|incomplete\n" in snapshot
        elif case == "peer-not-ready":
            assert f"traffic|{phase}|0|" in snapshot
        else:
            assert f"traffic|{phase}|1|" in snapshot
    if case == "bad-peer":
        assert snapshot.count("|incomplete") == 4
    elif case in ("banner", "extra"):
        assert snapshot.count("read|") == 9
        assert snapshot.count("|invalid\n") == 6
        assert "ace|" not in snapshot
    else:
        assert snapshot.count("read|") == 9
        assert snapshot.count("|ok\n") == 9
        assert snapshot.count("head|") == 12
        assert snapshot.count("ace|") == 36
        assert snapshot.count("bind|") == 8
    if case != "bad-peer":
        assert snapshot.count("traffic|") == 4
    if case in ("normal", "extra", "banner", "peer-not-ready"):
        ready = "0" if case == "peer-not-ready" else "1"
        counts = "|".join(["1"] * 20)
        for phase in ("unbound", "attached", "detached", "reapplied"):
            assert f"traffic|{phase}|{ready}|{counts}|0\n" in snapshot

    if case == "normal":
        observations = delivery.iosxe(snapshot)
        # This fake peer reports one copy per case, including forbidden traffic.
        assert len(delivery.compare(observations)["differences"]) == 80
        for before, after in (
            ("cmd|deny4|accepted", "cmd|deny4|rejected"),
            ("read|attached-late|ok", "read|attached-late|invalid"),
            ("ace| 90 deny ip any any", "ace| 90 permit ip any any"),
            ("sequence 20", "sequence 25"),
            ("bind|1|", "bind|2|"),
            ("traffic|reapplied|1", "traffic|attached|1"),
            ("traffic|detached|1|1", "traffic|detached|1|4"),
        ):
            assert before in snapshot
            with pytest.raises(ValueError):
                delivery.iosxe(snapshot.replace(before, after, 1))
        for other in (snapshot + "unexpected\n", snapshot.rsplit("read|", 1)[0]):
            with pytest.raises(ValueError):
                delivery.iosxe(other)
    elif case == "peer-not-ready":
        with pytest.raises(ValueError):
            delivery.compare(delivery.iosxe(snapshot))
    else:
        with pytest.raises(ValueError):
            delivery.iosxe(snapshot)


def test_runner_checks_the_entire_approved_plan_before_boot():
    digest = hashlib.sha256((LAB / "acl-portable.psv").read_bytes()).hexdigest()
    assert f"{digest}  /lab/acl-portable.psv" in (LAB / "run-container.sh").read_text()
