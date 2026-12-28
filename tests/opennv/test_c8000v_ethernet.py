"""Synthetic console integration tests for the C8000V Ethernet/uRPF mode."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from lab.c8000v.replay_ethernet import verify
from opennv_rosetta import ConfigError

RUNNER = Path(__file__).parents[2] / "lab/c8000v/run-c8000v.exp"
pytestmark = pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")

CONSOLE = r"""#!/usr/bin/env python3
import os
import sys

scenario = os.environ["ETHERNET_CASE"]

def prompt(value):
    print(value, end="", flush=True)
    return input()

print("Cisco IOS XE Software, Version synthetic")
assert prompt("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert prompt("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert prompt("Press RETURN to get started!") == ""
assert prompt("Router>") == "enable"
assert prompt("Router#") == "configure terminal"
assert prompt("Router(config)#") == "hostname ROSETTA-C8000V"

state = "ROSETTA-C8000V(config)#"
steps = [
    ("interface Loopback102", "ROSETTA-C8000V(config-if)#"),
    ("description LAB-MPLS-LDP-ID", "ROSETTA-C8000V(config-if)#"),
    ("ip address 198.51.100.102 255.255.255.255", "ROSETTA-C8000V(config-if)#"),
    ("no shutdown", "ROSETTA-C8000V(config-if)#"),
    ("exit", "ROSETTA-C8000V(config)#"),
    ("interface GigabitEthernet1", "ROSETTA-C8000V(config-if)#"),
    ("description LAB-MPLS-URPF-DOCUMENTATION-LINK", "ROSETTA-C8000V(config-if)#"),
    ("ip address 192.0.2.0 255.255.255.254", "ROSETTA-C8000V(config-if)#"),
    ("no shutdown", "ROSETTA-C8000V(config-if)#"),
    ("ip verify unicast source reachable-via rx", "ROSETTA-C8000V(config-if)#"),
    ("mpls ip", "ROSETTA-C8000V(config-if)#"),
    ("exit", "ROSETTA-C8000V(config)#"),
    ("mpls ldp router-id Loopback102", "ROSETTA-C8000V(config)#"),
    ("end", "ROSETTA-C8000V#"),
]
rejected = set()
prompt_emitted = False
for command, next_state in steps:
    if prompt_emitted:
        assert input() == command
        prompt_emitted = False
    else:
        assert prompt(state) == command
    optional = {
        "ip verify unicast source reachable-via rx": "urpf",
        "mpls ip": "mpls",
        "mpls ldp router-id Loopback102": "ldp",
    }
    key = optional.get(command)
    if key and scenario in {key + "_rejected", "all_rejected"} or (
        key == "urpf" and scenario == "rejected_probe_readback"
    ):
        rejected.add(key)
        print("% Invalid input detected")
        print(next_state, end="", flush=True)
        state = next_state
        prompt_emitted = True
        continue
    if key and scenario == key + "_error":
        print("% Error: synthetic parser failure")
        print(next_state, end="", flush=True)
        sys.exit(7)
    state = next_state

assert prompt(state) == "terminal length 0"
assert prompt(state) == "show running-config"

lines = [
    "Building configuration...",
    "Current configuration : 321 bytes",
    "username PRIVATE-CANARY secret 9 NEVER-EXPORT",
    "hostname ROSETTA-C8000V",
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
]
if "urpf" not in rejected:
    lines.append(" ip verify unicast source reachable-via rx")
if scenario == "rejected_probe_readback":
    lines.append(" ip verify unicast source reachable-via rx")
if "mpls" not in rejected:
    lines.append(" mpls ip")
lines.extend(["!", "mpls label protocol ldp"])
if "ldp" not in rejected:
    lines.append("mpls ldp router-id Loopback102")
lines.append("end")

if scenario == "missing_urpf":
    lines.remove(" ip verify unicast source reachable-via rx")
elif scenario == "duplicate_urpf":
    lines.insert(lines.index(" ip verify unicast source reachable-via rx") + 1,
                 " ip verify unicast source reachable-via rx")
elif scenario == "wrong_parent":
    lines.remove(" ip verify unicast source reachable-via rx")
    lines.insert(lines.index("interface Loopback102") + 1,
                 " ip verify unicast source reachable-via rx")
elif scenario == "unexpected_target_child":
    lines.insert(lines.index(" mpls ip"), " ip helper-address 192.0.2.9")
elif scenario == "duplicate_interface":
    lines.insert(lines.index("interface GigabitEthernet1") + 1, "interface GigabitEthernet1")
elif scenario == "missing_end":
    lines.remove("end")
elif scenario == "pagination":
    lines.insert(lines.index(" mpls ip"), "--More--")
elif scenario == "banner_spoof":
    lines = ["banner motd ^C", *lines, "^C", "end"]

for line in lines:
    print(line)
print("ROSETTA-C8000V#", end="", flush=True)
"""

CASES = [
    ("success", 0),
    ("urpf_rejected", 0),
    ("mpls_rejected", 0),
    ("ldp_rejected", 0),
    ("all_rejected", 0),
    ("rejected_probe_readback", 1),
    ("urpf_error", 1),
    ("missing_urpf", 1),
    ("duplicate_urpf", 1),
    ("wrong_parent", 1),
    ("unexpected_target_child", 1),
    ("duplicate_interface", 1),
    ("missing_end", 1),
    ("pagination", 1),
    ("banner_spoof", 1),
]


@pytest.mark.parametrize(("scenario", "code"), CASES)
def test_ethernet_console_projection_fails_closed(tmp_path, scenario, code):
    emulator = tmp_path / "qemu-system-x86_64"
    emulator.write_text(CONSOLE, encoding="utf-8")
    emulator.chmod(0o700)
    capture = tmp_path / "ethernet-readback.txt"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "ETHERNET_CASE": scenario,
            "ROSETTA_C8000V_READBACK": "ethernet",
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
        statuses, selected_body = verify(evidence)
        expected = {
            "urpf": "rejected" if scenario in {"urpf_rejected", "all_rejected"} else "confirmed",
            "mpls": "rejected" if scenario in {"mpls_rejected", "all_rejected"} else "confirmed",
            "ldp": "rejected" if scenario in {"ldp_rejected", "all_rejected"} else "confirmed",
        }
        assert statuses == expected
        assert "hostname ROSETTA-C8000V\n" in selected_body
        assert "interface Loopback102\n" in selected_body
        assert " ip address 198.51.100.102 255.255.255.255\n" in selected_body
        assert "interface GigabitEthernet1\n" in selected_body
        assert " ip address 192.0.2.0 255.255.255.254\n" in selected_body
        assert (" ip verify unicast source reachable-via rx\n" in selected_body) == (
            statuses["urpf"] == "confirmed"
        )
        assert (" mpls ip\n" in selected_body) == (statuses["mpls"] == "confirmed")
        assert ("mpls ldp router-id Loopback102\n" in selected_body) == (
            statuses["ldp"] == "confirmed"
        )
        assert "PRIVATE-CANARY" not in selected_body
        assert " negotiation auto" not in selected_body
        assert " no shutdown" not in selected_body
    else:
        assert "Allowlisted lines matched" not in result.stdout + result.stderr


def test_ethernet_replay_rejects_changed_input_and_projection():
    from lab.c8000v.replay_ethernet import INPUT, OUTPUT, input_commands

    commands = input_commands()
    body = (
        "hostname ROSETTA-C8000V\n"
        "mpls ldp router-id Loopback102\n"
        "interface Loopback102\n"
        " description LAB-MPLS-LDP-ID\n"
        " ip address 198.51.100.102 255.255.255.255\n"
        "interface GigabitEthernet1\n"
        " description LAB-MPLS-URPF-DOCUMENTATION-LINK\n"
        " ip address 192.0.2.0 255.255.255.254\n"
        " ip verify unicast source reachable-via rx\n"
        " mpls ip\n"
    )
    valid = (
        "\n".join(
            [
                "Probe urpf confirmed",
                "Probe mpls confirmed",
                "Probe ldp confirmed",
                INPUT,
                *commands,
                "terminal length 0",
                OUTPUT,
            ]
        )
        + "\n"
        + body
    )
    statuses, selected = verify(valid.encode("ascii"))
    assert statuses == {"urpf": "confirmed", "mpls": "confirmed", "ldp": "confirmed"}
    assert selected == body

    for changed in (
        valid.replace("192.0.2.0 255.255.255.254", "192.0.2.1 255.255.255.254"),
        valid.replace("reachable-via rx", "reachable-via any"),
        valid.replace("mpls ip\n", ""),
        valid + "username PRIVATE-CANARY secret 9 NEVER-EXPORT\n",
    ):
        with pytest.raises(ConfigError):
            verify(changed.encode("ascii"))
