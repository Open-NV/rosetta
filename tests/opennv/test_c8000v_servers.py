from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError

HERE = Path(__file__).resolve().parents[2]
RUNNER = HERE / "lab/c8000v/run-c8000v.exp"
REPLAY_PATH = HERE / "lab/c8000v/replay_servers.py"
SPEC = importlib.util.spec_from_file_location("c8000v_replay_servers", REPLAY_PATH)
replay = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(replay)
EXPECT = shutil.which("expect")
pytestmark = pytest.mark.skipif(EXPECT is None, reason="requires Tcl Expect")

CONSOLE = r"""#!/usr/bin/env python3
import os

case = os.environ.get("SERVER_CASE", "success")
def ask(prompt):
    print(prompt, end="", flush=True)
    return input()

assert ask("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert ask("Would you like to terminate autoinstall? [yes]: ") == "yes"
if case == "initial_setup":
    setup = ask("Enter enable secret: ")
    assert len(setup) == 24
    assert ask("Confirm enable secret: ") == setup
    print("[0] Go to the IOS command prompt without saving this config")
    assert ask("Enter your selection [2]: ") == "0"
assert ask("Press RETURN to get started!") == ""
assert ask("Router>") == "enable"
if case == "initial_setup":
    assert ask("Password: ") == setup
state = "Router#"
hostname_seen = False
print(state, end="", flush=True)
dhcp = [
    "ip dhcp excluded-address 198.51.100.1 198.51.100.20",
    "ip dhcp pool LAB-CLIENTS",
    " network 198.51.100.0 255.255.255.0",
    " default-router 198.51.100.1",
    " dns-server 192.0.2.53 192.0.2.54",
    " option 150 ip 192.0.2.60",
    " lease 0 8",
]
lan = [
    "interface GigabitEthernet2",
    " description LAB-DHCP-SERVER-LAN",
    " ip address 198.51.100.1 255.255.255.0",
]
if case == "missing_pool_option":
    dhcp.remove(" option 150 ip 192.0.2.60")
if case == "extra_pool_line":
    dhcp.insert(-1, " domain-name unsafe.invalid")
if case == "duplicate_pool_line":
    dhcp.append(" lease 0 8")
if case == "missing_lan_address":
    lan.remove(" ip address 198.51.100.1 255.255.255.0")
if case == "extra_lan_line":
    lan.append(" ip access-group UNEXPECTED in")

def prompt_for(command):
    global state, hostname_seen
    if command == "configure terminal":
        state = "ROSETTA-C8000V(config)#" if hostname_seen else "Router(config)#"
    elif command == "hostname ROSETTA-C8000V":
        hostname_seen = True
        state = "ROSETTA-C8000V(config)#"
    elif command == "ip dhcp pool LAB-CLIENTS":
        state = "ROSETTA-C8000V(dhcp-config)#"
    elif command == "interface GigabitEthernet2":
        state = "ROSETTA-C8000V(config-if)#"
    elif command == "exit":
        state = "ROSETTA-C8000V(config)#"
    elif command == "router bgp 64512":
        state = "ROSETTA-C8000V(config-router)#"
    elif command == "end":
        state = "ROSETTA-C8000V#"
    return state

shows = 0
while True:
    command = input()
    if command == "show running-config":
        shows += 1
        lines = ["hostname ROSETTA-C8000V", *lan, *dhcp]
        if case == "interrupted_final_pool" and shows > 1:
            lines.insert(lines.index("ip dhcp pool LAB-CLIENTS")+1, "%LAB-5-EVENT: PRIVATE-CANARY")
        if case == "pool_first":
            lines = [*dhcp[:2], *["  " + line for line in reversed(dhcp[2:])], *lan]
        if case == "banner_private":
            lines = ["hostname ROSETTA-C8000V", "banner motd ^C", "username PRIVATE-CANARY secret 5 hidden", "^C", *lan, *dhcp]
        if shows > 1 and case not in {"rpki_rejected", "rpki_error", "final_missing_rpki"}:
            lines += ["router bgp 64512", " bgp rpki server tcp 192.0.2.200 port 3323 refresh 600"]
        if case == "final_extra_bgp" and shows > 1:
            lines += [" neighbor 192.0.2.1 remote-as 64513"]
        if case == "pagination":
            lines.append("--More--")
        if case == "final_missing_rpki" and shows > 1:
            lines = [line for line in lines if line != " bgp rpki server tcp 192.0.2.200 port 3323 refresh 600"]
        print("Building configuration...")
        for line in lines:
            print(line)
        print("end")
        print(state, end="", flush=True)
        continue
    if command == "show running-config | section router bgp":
        section = ["router bgp 64512", " bgp rpki server tcp 192.0.2.200 port 3323 refresh 600"]
        if case == "checkpoint_missing_rpki":
            section.pop()
        if case == "checkpoint_extra_bgp":
            section.append(" neighbor 192.0.2.1 remote-as 64513")
        if case == "checkpoint_ended_parent":
            section.insert(1, "!")
        if case == "checkpoint_wrong_context":
            section.insert(1, "address-family ipv4")
        if case == "checkpoint_private":
            section.append(" username PRIVATE-CANARY secret 5 hidden")
        if case == "checkpoint_duplicate":
            section.append(section[-1])
        for line in section:
            print(line)
        print(state, end="", flush=True)
        continue
    if command == "bgp rpki server tcp 192.0.2.200 port 3323 refresh 600" and case == "rpki_rejected":
        print("% Invalid input detected")
        print(state, end="", flush=True)
        continue
    if command == "bgp rpki server tcp 192.0.2.200 port 3323 refresh 600" and case == "rpki_error":
        print("% Error: synthetic unsupported command")
        print(state, end="", flush=True)
        continue
    state = prompt_for(command)
    print(state, end="", flush=True)
"""


def run_console(tmp_path: Path, case: str):
    binary = tmp_path / "qemu-system-x86_64"
    binary.write_text(CONSOLE, encoding="utf-8")
    binary.chmod(0o700)
    captures = tmp_path / "captures"
    result = subprocess.run(
        [EXPECT, "-f", str(RUNNER), "synthetic.qcow2", str(captures)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "SERVER_CASE": case,
            "ROSETTA_C8000V_SETTLE": "0",
            "ROSETTA_C8000V_READBACK": "servers",
        },
        text=True,
        capture_output=True,
        timeout=8,
    )
    return result, captures


@pytest.mark.parametrize("case", ["success", "banner_private", "initial_setup", "pool_first"])
def test_dhcp_checkpoint_and_final_readback_validate_through_package_api(tmp_path, case):
    result, captures = run_console(tmp_path, case)
    assert result.returncode == 0, result.stderr
    baseline = (captures / "c8000v-servers-dhcp-baseline.txt").read_bytes()
    final = (captures / "c8000v-servers-final.txt").read_bytes()
    assert replay.verify_dhcp(baseline)
    assert replay.verify_final(final)
    checkpoint = (captures / "c8000v-servers-rpki-checkpoint.txt").read_bytes()
    assert replay.verify_rpki_checkpoint(checkpoint)
    assert (
        replay.verify_checkpoint_status((captures / "c8000v-servers-rpki-status.txt").read_bytes())
        == "complete"
    )
    assert replay.verify_status((captures / "c8000v-servers-status.txt").read_bytes()) == "complete"
    assert b"PRIVATE-CANARY" not in baseline + final
    if case == "pool_first":
        assert replay.verify_final(final).startswith("ip dhcp excluded-address")
        assert b"   lease 0 8" in baseline and b"   lease 0 8" in final
    assert result.stdout == ""
    assert "PRIVATE-CANARY" not in result.stderr
    assert result.stderr.index(
        "DHCP baseline checkpoint saved before RPKI attempt"
    ) < result.stderr.index("confirmed enter BGP process")
    assert result.stderr.index("independent RPKI checkpoint matched") < result.stderr.index(
        "reading final allowlisted configuration"
    )
    for path, mode in (
        (captures / "c8000v-servers-dhcp-baseline.txt", "--baseline"),
        (captures / "c8000v-servers-rpki-checkpoint.txt", "--rpki-checkpoint"),
        (captures / "c8000v-servers-final.txt", ""),
        (captures / "c8000v-servers-status.txt", "--status"),
        (captures / "c8000v-servers-rpki-status.txt", "--checkpoint-status"),
    ):
        command = [sys.executable, str(REPLAY_PATH), str(path)]
        if mode:
            command.append(mode)
        replay_result = subprocess.run(command, text=True, capture_output=True, env=os.environ)
        assert replay_result.returncode == 0, replay_result.stderr


@pytest.mark.parametrize(
    ("case", "status"),
    [("rpki_rejected", "rpki-command-rejected"), ("rpki_error", "rpki-command-error")],
)
def test_rpki_rejection_keeps_a_package_validated_dhcp_checkpoint(tmp_path, case, status):
    result, captures = run_console(tmp_path, case)
    assert result.returncode != 0
    assert replay.verify_dhcp((captures / "c8000v-servers-dhcp-baseline.txt").read_bytes())
    assert replay.verify_status((captures / "c8000v-servers-status.txt").read_bytes()) == status
    assert not (captures / "c8000v-servers-final.txt").exists()
    assert not (captures / "c8000v-servers-rpki-checkpoint.txt").exists()


@pytest.mark.parametrize(
    ("case", "category"),
    [
        ("missing_pool_option", "incomplete-target-pool"),
        ("extra_pool_line", "unexpected-or-duplicate-dhcp-pool-line"),
        ("duplicate_pool_line", "unexpected-or-duplicate-dhcp-pool-line"),
        ("missing_lan_address", "incomplete-ethernet-lan"),
        ("extra_lan_line", "unexpected-or-duplicate-ethernet-lan-line"),
        ("pagination", "cli-error-or-pagination"),
    ],
)
def test_bad_dhcp_scope_never_reaches_rpki_probe(tmp_path, case, category):
    result, captures = run_console(tmp_path, case)
    assert result.returncode != 0
    assert category in result.stderr
    assert "enter BGP process for RPKI" not in result.stderr
    assert not (captures / "c8000v-servers-dhcp-baseline.txt").exists()


@pytest.mark.parametrize("case", ["final_extra_bgp", "final_missing_rpki"])
def test_final_rpki_projection_rejects_unexpected_or_missing_bgp_lines(tmp_path, case):
    result, captures = run_console(tmp_path, case)
    assert result.returncode != 0
    assert replay.verify_dhcp((captures / "c8000v-servers-dhcp-baseline.txt").read_bytes())
    assert not (captures / "c8000v-servers-final.txt").exists()


@pytest.mark.parametrize(
    "case",
    [
        "checkpoint_missing_rpki",
        "checkpoint_extra_bgp",
        "checkpoint_ended_parent",
        "checkpoint_wrong_context",
        "checkpoint_private",
        "checkpoint_duplicate",
    ],
)
def test_bad_rpki_checkpoint_is_recorded_without_masking_combined_readback(tmp_path, case):
    result, captures = run_console(tmp_path, case)
    assert result.returncode == 0, result.stderr
    assert replay.verify_status((captures / "c8000v-servers-status.txt").read_bytes()) == "complete"
    assert (
        replay.verify_checkpoint_status((captures / "c8000v-servers-rpki-status.txt").read_bytes())
        == "readback-mismatch"
    )
    assert not (captures / "c8000v-servers-rpki-checkpoint.txt").exists()
    assert replay.verify_dhcp((captures / "c8000v-servers-dhcp-baseline.txt").read_bytes())
    assert replay.verify_final((captures / "c8000v-servers-final.txt").read_bytes())


def test_replay_tampering_fails_typed_dhcp_or_rpki_validation(tmp_path):
    result, captures = run_console(tmp_path, "success")
    assert result.returncode == 0
    baseline = (captures / "c8000v-servers-dhcp-baseline.txt").read_bytes()
    final = (captures / "c8000v-servers-final.txt").read_bytes()
    for bad in (
        baseline.replace(b"192.0.2.53 192.0.2.54", b"192.0.2.53 192.0.2.55"),
        final.replace(b"refresh 600", b"refresh 601"),
        final + b"username PRIVATE-CANARY secret x\n",
    ):
        with pytest.raises(ConfigError):
            if bad.startswith(replay.INPUT.encode("ascii")) and b"Allowlisted DHCP baseline" in bad:
                replay.verify_dhcp(bad)
            else:
                replay.verify_final(bad)
    checkpoint = (captures / "c8000v-servers-rpki-checkpoint.txt").read_bytes()
    with pytest.raises(ConfigError):
        replay.verify_rpki_checkpoint(checkpoint.replace(b"refresh 600", b"refresh 601"))


def _build_readback(lines):
    return ("\n".join([replay.INPUT, *replay.FINAL_COMMANDS, replay.FINAL, *lines]) + "\n").encode()


@pytest.mark.parametrize("index", range(12))
def test_every_server_line_is_required_once_under_its_parent(index):
    lines = replay.DHCP_LINES + replay.RPKI_LINES
    assert replay.verify_final(_build_readback(lines))
    changed = lines[:]
    changed[index], changed[-1] = changed[-1], changed[index]
    for mutation in (
        lines[:index] + lines[index + 1 :],
        lines[:index] + [lines[index]] + lines[index:],
        *([changed] if index != 11 else []),
    ):
        with pytest.raises(ConfigError):
            replay.verify_final(_build_readback(mutation))


@pytest.mark.parametrize("separator", [b"\v", b"\f", b"\r", b"\0", b"\r\n"])
def test_noncanonical_control_separators_are_not_verified(separator):
    data = _build_readback(replay.DHCP_LINES + replay.RPKI_LINES)
    with pytest.raises(ConfigError):
        replay.verify_final(data.replace(b"\n", separator, 1))
    with pytest.raises(ConfigError):
        replay.verify_final(data[:-1])


def test_interleaved_console_message_does_not_convert_to_an_rpki_result(tmp_path):
    result, captures = run_console(tmp_path, "interrupted_final_pool")
    assert result.returncode != 0
    assert (
        replay.verify_status((captures / "c8000v-servers-status.txt").read_bytes())
        == "final-incomplete-target-pool"
    )
    assert replay.verify_dhcp((captures / "c8000v-servers-dhcp-baseline.txt").read_bytes())
    assert not (captures / "c8000v-servers-final.txt").exists()
    assert "PRIVATE-CANARY" not in result.stdout + result.stderr
