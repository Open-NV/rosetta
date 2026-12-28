"""Offline console and artifact checks for the C8000V MPLS/uRPF mode."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from lab.c8000v.replay_mpls import EXPECTED, verify
from opennv_rosetta import ConfigError

RUNNER = Path(__file__).parents[2] / "lab/c8000v/run-c8000v.exp"
pytestmark = pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")

CONSOLE = r"""#!/usr/bin/env python3
import os
import sys

scenario = os.environ["MPLS_CASE"]

def prompt(value):
    print(value, end="", flush=True)
    return input()

print("Cisco IOS XE Software, Version synthetic")
assert prompt("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert prompt("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert prompt("Press RETURN to get started!") == ""
assert prompt("Router>") == "enable"
state = "Router#"
steps = [
    ("configure terminal", "Router(config)#"),
    ("hostname ROSETTA-C8000V", "ROSETTA-C8000V(config)#"),
    ("interface Loopback102", "ROSETTA-C8000V(config-if)#"),
    ("description LAB-MPLS-LDP-ID", "ROSETTA-C8000V(config-if)#"),
    ("ip address 198.51.100.102 255.255.255.255", "ROSETTA-C8000V(config-if)#"),
    ("no shutdown", "ROSETTA-C8000V(config-if)#"),
    ("exit", "ROSETTA-C8000V(config)#"),
    ("mpls ldp router-id Loopback102", "ROSETTA-C8000V(config)#"),
    ("interface GigabitEthernet1", "ROSETTA-C8000V(config-if)#"),
    ("description LAB-MPLS-URPF-DOCUMENTATION-LINK", "ROSETTA-C8000V(config-if)#"),
    ("ip address 192.0.2.0 255.255.255.254", "ROSETTA-C8000V(config-if)#"),
    ("ip verify unicast source reachable-via rx", "ROSETTA-C8000V(config-if)#"),
    ("mpls ip", "ROSETTA-C8000V(config-if)#"),
    ("no shutdown", "ROSETTA-C8000V(config-if)#"),
    ("exit", "ROSETTA-C8000V(config)#"),
    ("end", "ROSETTA-C8000V#"),
]
for command, next_state in steps:
    assert prompt(state) == command
    state = next_state
    if scenario == "command_reject" and command == "ip verify unicast source reachable-via rx":
        print("% Invalid input detected")
        sys.exit(8)

assert prompt(state) == "terminal length 0"
assert prompt(state) == "show running-config"

lines = [
    "Building configuration...",
    "Current configuration : 321 bytes",
    "username PRIVATE-CANARY secret 9 NEVER-EXPORT",
    "hostname ROSETTA-C8000V",
    "mpls label protocol ldp",
    "mpls ldp router-id Loopback102",
    "interface Loopback102",
    " description LAB-MPLS-LDP-ID",
    " ip address 198.51.100.102 255.255.255.255",
    " no shutdown",
    "!",
    "interface GigabitEthernet1",
    " negotiation auto",
    " speed auto",
    " duplex auto",
    " mop disabled",
    " no mop enabled",
    " no mop sysid",
    " description LAB-MPLS-URPF-DOCUMENTATION-LINK",
    " ip address 192.0.2.0 255.255.255.254",
    " ip verify unicast source reachable-via rx",
    " mpls ip",
    " no shutdown",
    "!",
    "end",
]
if scenario not in {"ethernet_defaults", "duplicate_default"}:
    for default in (
        " negotiation auto",
        " speed auto",
        " duplex auto",
        " mop disabled",
        " no mop enabled",
        " no mop sysid",
    ):
        lines.remove(default)
if scenario == "missing_urpf":
    lines.remove(" ip verify unicast source reachable-via rx")
elif scenario == "duplicate_urpf":
    lines.insert(lines.index(" ip verify unicast source reachable-via rx") + 1,
                 " ip verify unicast source reachable-via rx")
elif scenario == "wrong_context":
    lines.remove(" ip verify unicast source reachable-via rx")
    lines.insert(lines.index("interface Loopback102") + 1,
                 " ip verify unicast source reachable-via rx")
elif scenario == "unexpected_target_child":
    lines.insert(lines.index(" mpls ip"), " ip helper-address 192.0.2.9")
elif scenario == "banner_spoof":
    lines = ["banner motd ^C", *lines, "^C", "end"]
elif scenario == "duplicate_interface":
    lines.insert(lines.index("interface GigabitEthernet1") + 1, "interface GigabitEthernet1")
elif scenario == "missing_end":
    lines.remove("end")
elif scenario == "pagination":
    lines.insert(lines.index("mpls ip"), "--More--")
elif scenario == "duplicate_default":
    lines.insert(lines.index(" negotiation auto") + 1, " negotiation auto")
elif scenario == "duplicate_protocol_default":
    lines.insert(lines.index("mpls label protocol ldp") + 1, "mpls label protocol ldp")
elif scenario == "reordered":
    router_id = "mpls ldp router-id Loopback102"
    lines.remove(router_id)
    lines.insert(lines.index("end"), router_id)
    urpf = " ip verify unicast source reachable-via rx"
    mpls = " mpls ip"
    lines.remove(urpf)
    lines.insert(lines.index(mpls), urpf)

for line in lines:
    print(line)
print("ROSETTA-C8000V#", end="", flush=True)
"""

CASES = [
    ("success", 0),
    ("reordered", 0),
    ("ethernet_defaults", 0),
    ("duplicate_default", 1),
    ("duplicate_protocol_default", 1),
    ("command_reject", 1),
    ("missing_urpf", 1),
    ("duplicate_urpf", 1),
    ("wrong_context", 1),
    ("unexpected_target_child", 1),
    ("banner_spoof", 1),
    ("duplicate_interface", 1),
    ("missing_end", 1),
    ("pagination", 1),
]


@pytest.mark.parametrize(("scenario", "code"), CASES)
def test_mpls_urpf_console_projection_fails_closed(tmp_path, scenario, code):
    emulator = tmp_path / "qemu-system-x86_64"
    emulator.write_text(CONSOLE, encoding="utf-8")
    emulator.chmod(0o700)
    capture = tmp_path / "mpls-readback.txt"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "MPLS_CASE": scenario,
            "ROSETTA_C8000V_READBACK": "mpls",
        },
        text=True,
        capture_output=True,
        timeout=6,
    )
    assert result.returncode == code, result.stderr
    assert capture.exists() == (code == 0)
    assert "NEVER-EXPORT" not in result.stdout + result.stderr
    if code == 0:
        evidence = capture.read_bytes()
        assert verify(evidence) == "".join(f"{line}\n" for line in EXPECTED)
        assert b"PRIVATE-CANARY" not in evidence
        assert (
            b"Allowlisted lines matched while streaming full show running-config output:\n"
            + b"".join(f"{line}\n".encode("ascii") for line in EXPECTED)
            in evidence
        )
        assert (
            b"\n no shutdown\n"
            not in evidence.split(
                b"Allowlisted lines matched while streaming full show running-config output:\n", 1
            )[1]
        )
        projection = evidence.split(
            b"Allowlisted lines matched while streaming full show running-config output:\n", 1
        )[1]
        assert b"mpls label protocol ldp" not in projection
        assert b" negotiation auto" not in projection
        assert b" speed auto" not in projection
        assert b" duplex auto" not in projection
        assert b"mop" not in projection
    else:
        assert "Allowlisted lines matched" not in result.stdout + result.stderr


def test_mpls_replay_rejects_changed_or_extra_evidence():
    from lab.c8000v.replay_mpls import INPUT, OUTPUT, input_commands

    valid = "\n".join([INPUT, *input_commands(), "terminal length 0", OUTPUT, *EXPECTED]) + "\n"
    assert verify(valid.encode("ascii")) == "".join(f"{line}\n" for line in EXPECTED)
    for changed in (
        valid.replace("192.0.2.0 255.255.255.254", "192.0.2.1 255.255.255.254"),
        valid.replace(
            "ip verify unicast source reachable-via rx",
            "ip verify unicast source reachable-via any",
        ),
        valid + "username PRIVATE-CANARY secret 9 NEVER-EXPORT\n",
    ):
        with pytest.raises(ConfigError):
            verify(changed.encode("ascii"))
