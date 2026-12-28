from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from lab.c8000v.replay_fabric import BASELINE, verify, verify_base, verify_checkpoint
from opennv_rosetta import ConfigError

RUNNER = Path(__file__).parents[2] / "lab/c8000v/run-c8000v.exp"
pytestmark = pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")

CONSOLE = r"""#!/usr/bin/env python3
import os
import sys

scenario = os.environ["FABRIC_CASE"]
def ask(prompt):
    print(prompt, end="", flush=True)
    return input()

print("Cisco IOS XE Software, Version synthetic")
assert ask("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert ask("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert ask("Press RETURN to get started!") == ""
assert ask("Router>") == "enable"
state = "Router#"
hostname_seen = False
print(state, end="", flush=True)

baseline = [
    "hostname ROSETTA-C8000V",
    "interface GigabitEthernet1",
    " description LAB-EVPN-UNDERLAY",
    " ip address 192.0.2.0 255.255.255.254",
    " no shutdown",
    "!",
    "interface Loopback103",
    " description LAB-EVPN-VTEP",
    " ip address 198.51.100.103 255.255.255.255",
    " no shutdown",
    "!",
    "router bgp 64512",
    " bgp log-neighbor-changes",
    " bgp router-id 198.51.100.103",
    " neighbor 192.0.2.1 remote-as 64513",
    " neighbor 192.0.2.1 update-source GigabitEthernet1",
    " address-family l2vpn evpn",
    "  neighbor 192.0.2.1 activate",
    "  neighbor 192.0.2.1 send-community both",
    " exit-address-family",
    "!",
]
if scenario == "extra_bgp":
    baseline.insert(baseline.index(" address-family l2vpn evpn"), " neighbor 192.0.2.99 remote-as 64599")
if scenario == "missing_community":
    baseline.remove("  neighbor 192.0.2.1 send-community both")
if scenario == "duplicate_neighbor":
    baseline.insert(baseline.index(" neighbor 192.0.2.1 update-source GigabitEthernet1"), " neighbor 192.0.2.1 remote-as 64513")
if scenario == "changed_address":
    baseline[baseline.index(" ip address 192.0.2.0 255.255.255.254")] = " ip address 192.0.2.2 255.255.255.254"
if scenario == "banner_mimic":
    baseline = ["banner motd ^C", "router bgp 64512", "^C", *baseline]
if scenario in {"implicit_ipv4", "ipv4_unicast"}:
    header = " address-family ipv4" if scenario == "implicit_ipv4" else " address-family ipv4 unicast"
    insert_at = baseline.index(" address-family l2vpn evpn")
    baseline[insert_at:insert_at] = [header, "  neighbor 192.0.2.1 activate", " exit-address-family"]
if scenario == "reverse_evpn":
    activate = baseline.index("  neighbor 192.0.2.1 activate")
    community = baseline.index("  neighbor 192.0.2.1 send-community both")
    baseline[activate], baseline[community] = baseline[community], baseline[activate]
if scenario == "reordered_interfaces":
    gi = baseline.index("interface GigabitEthernet1")
    loop = baseline.index("interface Loopback103")
    router = baseline.index("router bgp 64512")
    baseline = [baseline[0], *baseline[loop:router], *baseline[gi:loop], *baseline[router:]]
if scenario == "base_missing_neighbor":
    baseline.remove(" neighbor 192.0.2.1 update-source GigabitEthernet1")

nve = []
if scenario != "nve_interface_rejected":
    nve = ["interface nve1", " no ip address"]
    if scenario != "nve_source_rejected":
        nve.append(" source-interface Loopback103")
    nve.append(" host-reachability protocol bgp")
    if scenario != "nve_member_rejected":
        nve.append(" member vni 39103 ingress-replication")
if scenario == "missing_nve_source" and " source-interface Loopback103" in nve:
    nve.remove(" source-interface Loopback103")
if scenario == "duplicate_nve_member" and " member vni 39103 ingress-replication" in nve:
    nve.append(" member vni 39103 ingress-replication")
if scenario == "unexpected_final_nve":
    nve.append(" ip helper-address 192.0.2.9")

def prompt_for(command, current):
    global state, hostname_seen
    if command == "configure terminal": state = "ROSETTA-C8000V(config)#" if hostname_seen else "Router(config)#"
    elif command == "hostname ROSETTA-C8000V":
        hostname_seen = True
        state = "ROSETTA-C8000V(config)#"
    elif command == "router bgp 64512": state = "ROSETTA-C8000V(config-router)#"
    elif command == "address-family l2vpn evpn":
        if scenario == "evpn_rejected": print("% Invalid input detected")
        elif scenario == "evpn_error": print("% Error: synthetic unsupported feature")
        elif scenario == "evpn_return_router": state = "ROSETTA-C8000V(config-router)#"
        else: state = "ROSETTA-C8000V(config-router-af)#"
    elif command == "exit-address-family": state = "ROSETTA-C8000V(config-router)#"
    elif command.startswith("interface "): state = "ROSETTA-C8000V(config-if)#"
    elif command == "exit": state = "ROSETTA-C8000V(config)#"
    elif command == "end": state = "ROSETTA-C8000V#"
    elif command == "terminal length 0": pass
    return state

command_count = 0
show_count = 0
while True:
    command = input()
    if command == "show running-config":
        show_count += 1
        output_lines = list(baseline)
        if show_count == 1:
            output_lines = output_lines[: output_lines.index(" address-family l2vpn evpn")]
        final_nve = nve if nve and show_count > 2 else []
        if scenario == "unexpected_final_nve" and show_count > 2:
            final_nve = ["interface nve1", " source-interface Loopback103"]
        if scenario == "nve_before_checkpoint" and show_count == 2:
            final_nve = ["interface nve1", " source-interface Loopback103"]
        if final_nve and scenario == "nve_before_bgp":
            router_index = output_lines.index("router bgp 64512")
            output_lines = [*output_lines[:router_index], *final_nve, *output_lines[router_index:]]
        else:
            output_lines.extend(final_nve)
        for line in output_lines:
            print(line)
        if scenario == "pagination": print("--More--")
        if scenario == "control": print("\x1b[2J")
        print("end")
        print(state, end="", flush=True)
        continue
    command_count = globals().get("command_count", 0) + 1
    if command.startswith("interface nve ") and scenario == "nve_interface_rejected":
        print("% Invalid input detected")
        state = "ROSETTA-C8000V(config)#"
        print(state, end="", flush=True)
        continue
    if command == "source-interface Loopback103" and scenario == "nve_source_rejected":
        print("% Invalid input detected")
        print(state, end="", flush=True)
        continue
    if command == "member vni 39103 ingress-replication" and scenario == "nve_member_rejected":
        print("% Invalid input detected")
        print(state, end="", flush=True)
        continue
    state = prompt_for(command, state)
    print(state, end="", flush=True)
"""


def run_console(tmp_path: Path, scenario: str):
    qemu = tmp_path / "qemu-system-x86_64"
    qemu.write_text(CONSOLE, encoding="utf-8")
    qemu.chmod(0o700)
    capture = tmp_path / "fabric-capture.txt"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "FABRIC_CASE": scenario,
            "ROSETTA_C8000V_READBACK": "fabric",
        },
        text=True,
        capture_output=True,
        timeout=8,
    )
    return result, capture


@pytest.mark.parametrize(
    ("scenario", "expected_status"),
    [
        ("success", "accepted"),
        ("nve_interface_rejected", "rejected"),
        ("nve_member_rejected", "accepted"),
        ("nve_source_rejected", "accepted"),
        ("banner_mimic", "accepted"),
        ("implicit_ipv4", "accepted"),
        ("ipv4_unicast", "accepted"),
        ("reverse_evpn", "accepted"),
        ("reordered_interfaces", "accepted"),
        ("nve_before_bgp", "accepted"),
    ],
)
def test_fabric_bgp_checkpoint_precedes_nve_and_replay_is_strict(
    tmp_path, scenario, expected_status
):
    result, capture = run_console(tmp_path, scenario)
    assert result.returncode == 0, result.stderr
    assert capture.exists()
    body = capture.read_bytes()
    base_capture = capture.parent / "c8000v-fabric-base.txt"
    assert base_capture.exists()
    assert verify_base(base_capture.read_bytes())
    projection = verify(body)
    assert all(line in projection.splitlines() for line in BASELINE)
    assert "BGP checkpoint matched before optional NVE probes:" in body.decode("ascii")
    if scenario == "nve_interface_rejected":
        assert (
            "interface rejected\nsource skipped\nreachability skipped\nmember skipped"
            in body.decode("ascii")
        )
    elif scenario == "nve_member_rejected":
        assert "member rejected" in body.decode("ascii")
    else:
        assert expected_status in body.decode("ascii")
    assert "PRIVATE-CANARY" not in body.decode("ascii")


@pytest.mark.parametrize(
    "scenario",
    [
        "extra_bgp",
        "missing_community",
        "duplicate_neighbor",
        "changed_address",
        "missing_nve_source",
        "duplicate_nve_member",
        "nve_before_checkpoint",
        "unexpected_final_nve",
        "pagination",
        "control",
    ],
)
def test_fabric_readback_rejects_unexpected_or_incomplete_target_config(tmp_path, scenario):
    result, capture = run_console(tmp_path, scenario)
    assert result.returncode != 0, result.stderr
    assert "PRIVATE-CANARY" not in result.stdout + result.stderr
    if scenario == "unexpected_final_nve":
        checkpoint = capture.parent / "c8000v-fabric-bgp-checkpoint.txt"
        assert checkpoint.exists()
        assert verify_checkpoint(checkpoint.read_bytes()) == "".join(
            line + "\n" for line in BASELINE
        )
    else:
        assert not capture.exists()


@pytest.mark.parametrize(
    ("scenario", "category"),
    [
        ("evpn_return_router", "EVPN address family not entered"),
        ("evpn_rejected", "EVPN address-family command explicitly rejected"),
        ("evpn_error", "IOS XE reported an explicit EVPN address-family error"),
    ],
)
def test_unavailable_evpn_preserves_verified_base_and_skips_nve(tmp_path, scenario, category):
    result, capture = run_console(tmp_path, scenario)
    assert result.returncode != 0
    assert category in result.stderr
    assert "optional NVE" not in result.stderr
    base_capture = capture.parent / "c8000v-fabric-base.txt"
    assert verify_base(base_capture.read_bytes())
    assert not capture.exists()


def test_base_readback_rejects_incomplete_global_baseline(tmp_path):
    result, capture = run_console(tmp_path, "base_missing_neighbor")
    assert result.returncode != 0
    assert "incomplete-bgp-global-baseline" in result.stderr
    assert not (capture.parent / "c8000v-fabric-base.txt").exists()
    assert not capture.exists()


def test_replay_rejects_changed_checkpoint_probe_status_or_private_data(tmp_path):
    result, capture = run_console(tmp_path, "success")
    assert result.returncode == 0, result.stderr
    valid = capture.read_bytes()
    for changed in (
        valid.replace(b"192.0.2.0 255.255.255.254", b"192.0.2.2 255.255.255.254"),
        valid.replace(b"member accepted", b"member rejected"),
        valid + b"username PRIVATE-CANARY secret 9 no-export\n",
    ):
        with pytest.raises(ConfigError):
            verify(changed)


def test_base_replay_rejects_mutation_and_extra_sections(tmp_path):
    result, _ = run_console(tmp_path, "evpn_return_router")
    assert result.returncode != 0
    base = (tmp_path / "c8000v-fabric-base.txt").read_bytes()
    assert verify_base(base)
    for changed in (
        base.replace(b"192.0.2.0 255.255.255.254", b"192.0.2.2 255.255.255.254"),
        base + b"username PRIVATE-CANARY secret 9\n",
        base + b"interface nve1\n source-interface Loopback103\n",
        base.replace(
            b" neighbor 192.0.2.1 update-source GigabitEthernet1\n",
            b" neighbor 192.0.2.1 update-source GigabitEthernet1\n neighbor 192.0.2.9 remote-as 64599\n",
        ),
    ):
        with pytest.raises(ConfigError):
            verify_base(changed)


def test_old_command_order_is_accepted_only_in_explicit_replay_mode(tmp_path):
    result, capture = run_console(tmp_path, "success")
    assert result.returncode == 0
    current = capture.read_bytes()
    checkpoint = b"exit\nend\nterminal length 0\nconfigure terminal\nrouter bgp 64512\naddress-family l2vpn evpn"
    assert current.count(checkpoint) == 1
    previous = current.replace(checkpoint, b"address-family l2vpn evpn")
    assert verify(previous, prior_runner=True) == verify(current)
    with pytest.raises(ConfigError):
        verify(previous)
    with pytest.raises(ConfigError):
        verify(current, prior_runner=True)
