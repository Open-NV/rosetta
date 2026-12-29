"""Exercise the actual Expect reader with a simulated IOS XE serial console."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from lab.c8000v import replay_bgp

ROOT = Path(__file__).parents[2]
RUNNER = ROOT / "lab/c8000v/run-c8000v.exp"
CANDIDATE = ROOT / "lab/c8000v/bgp.cfg"
pytestmark = pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")

COMMANDS = [
    "router bgp 64512",
    " bgp router-id 192.0.2.201",
    " neighbor 192.0.2.11 remote-as 64513",
    " neighbor 192.0.2.11 ttl-security hops 2",
    " neighbor 192.0.2.12 remote-as 64513",
    " neighbor 192.0.2.12 ttl-security hops 1",
    " neighbor 192.0.2.12 default-originate",
    " neighbor 192.0.2.13 remote-as 64513",
    " neighbor 192.0.2.13 ttl-security hops 254",
    " neighbor 192.0.2.13 soft-reconfiguration inbound",
]

FINAL = [
    "router bgp 64512",
    " bgp log-neighbor-changes",
    " bgp router-id 192.0.2.201",
    " neighbor 192.0.2.11 remote-as 64513",
    " neighbor 192.0.2.11 ttl-security hops 2",
    " neighbor 192.0.2.12 remote-as 64513",
    " neighbor 192.0.2.12 ttl-security hops 1",
    " neighbor 192.0.2.12 default-originate",
    " neighbor 192.0.2.13 remote-as 64513",
    " neighbor 192.0.2.13 ttl-security hops 254",
    " neighbor 192.0.2.13 soft-reconfiguration inbound",
]

CONSOLE = r"""#!/usr/bin/env python3
import os
import sys

scenario = os.environ["BGP_CASE"]
def prompt(value):
    print(value, end="", flush=True)
    return input()

print("Cisco IOS XE Software, Version synthetic")
print("SYNTHETIC-PRIVATE-CANARY-DO-NOT-EXPORT")
assert prompt("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert prompt("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert prompt("Press RETURN to get started!") == ""
assert prompt("Router>") == "enable"
state = "Router#"
print(state, end="", flush=True)
show_count = 0
hostname_seen = False
configured = []
expected = [
    "router bgp 64512",
    "bgp router-id 192.0.2.201",
    "neighbor 192.0.2.11 remote-as 64513",
    "neighbor 192.0.2.11 ttl-security hops 2",
    "neighbor 192.0.2.12 remote-as 64513",
    "neighbor 192.0.2.12 ttl-security hops 1",
    "neighbor 192.0.2.12 default-originate",
    "neighbor 192.0.2.13 remote-as 64513",
    "neighbor 192.0.2.13 ttl-security hops 254",
    "neighbor 192.0.2.13 soft-reconfiguration inbound",
]
while True:
    command = input()
    if command.startswith("show running-config"):
        assert command == "show running-config"
        show_count += 1
        header = ["Building configuration...", "Current configuration : 7000 bytes",
                  "!", "version 17.18", "hostname ROSETTA-C8000V", "!",
                  "interface GigabitEthernet1", " description SYNTHETIC-PRIVATE-CANARY-DO-NOT-EXPORT", "!"]
        if scenario == "duplicate_echo" and show_count == 1:
            print(command)
        if scenario == "show_rejected" and show_count == 1:
            print("% Invalid input detected")
        elif show_count == 1:
            lines = []
            if scenario == "preexisting":
                lines = ["router bgp 64500", " neighbor 198.51.100.9 remote-as 64501"]
            if scenario == "wrong_hostname":
                header[4] = "hostname OTHER"
            if scenario == "missing_header":
                header.pop(1)
            if scenario == "duplicate_header":
                header.insert(1, header[1])
            if scenario == "banner":
                header += ["banner motd ^C", "router bgp 65000", "^C"]
            print("\n".join(header + lines + (["end"] if scenario != "truncated_pre" else [])))
        else:
            lines = [
                *[line for line in [
                    "router bgp 64512",
                    " bgp log-neighbor-changes",
                    " bgp router-id 192.0.2.201",
                    " neighbor 192.0.2.11 remote-as 64513",
                    " neighbor 192.0.2.11 ttl-security hops 2",
                    " neighbor 192.0.2.12 remote-as 64513",
                    " neighbor 192.0.2.12 ttl-security hops 1",
                    " neighbor 192.0.2.12 default-originate",
                    " neighbor 192.0.2.13 remote-as 64513",
                    " neighbor 192.0.2.13 ttl-security hops 254",
                    " neighbor 192.0.2.13 soft-reconfiguration inbound",
                ]],
                "end",
            ]
            if scenario == "missing_setting":
                lines.remove(" neighbor 192.0.2.12 default-originate")
            elif scenario == "duplicate_setting":
                lines.insert(lines.index(" neighbor 192.0.2.12 default-originate") + 1,
                             " neighbor 192.0.2.12 default-originate")
            elif scenario == "unexpected_setting":
                lines.insert(lines.index("router bgp 64512") + 1,
                             " neighbor 192.0.2.99 remote-as 64599")
            elif scenario == "unscoped_child":
                lines.insert(0, " neighbor 192.0.2.13 remote-as 64513")
            elif scenario == "closed_scope":
                lines.insert(lines.index(" neighbor 192.0.2.12 default-originate"),"!")
            elif scenario == "unexpected_process":
                lines.insert(lines.index("router bgp 64512"), "router bgp 64500")
            elif scenario == "final_cli_error":
                lines = ["% Invalid input detected"]
            if scenario == "truncated_post":
                lines.remove("end")
            elif scenario == "trailing_data":
                lines.append("hostname OTHER")
            elif scenario == "wrong_block":
                lines.insert(lines.index(" neighbor 192.0.2.12 default-originate"), "interface GigabitEthernet2")
            print("\n".join(header + lines))
        print(state, end="", flush=True)
        continue

    normalized = command.strip()
    if scenario == "command_rejected" and normalized == "neighbor 192.0.2.13 soft-reconfiguration inbound":
        print("% Invalid input detected")
        print(state, end="", flush=True)
        continue
    if normalized == "configure terminal":
        state = "ROSETTA-C8000V(config)#" if hostname_seen else "Router(config)#"
    elif normalized == "hostname ROSETTA-C8000V":
        hostname_seen = True
        state = "ROSETTA-C8000V(config)#"
    elif normalized == "router bgp 64512":
        configured.append(normalized)
        state = "ROSETTA-C8000V(config-router)#"
    elif normalized == "end":
        state = "ROSETTA-C8000V#"
    elif normalized == "terminal length 0":
        pass
    else:
        configured.append(normalized)
    print(state, end="", flush=True)
"""


def run_console(tmp_path: Path, scenario: str):
    emulator = tmp_path / "qemu-system-x86_64"
    emulator.write_text(CONSOLE, encoding="utf-8")
    emulator.chmod(0o700)
    capture = tmp_path / "bgp-readback.txt"
    status = tmp_path / "c8000v-bgp-status.txt"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "BGP_CASE": scenario,
            "ROSETTA_C8000V_SETTLE": "0",
            "ROSETTA_C8000V_READBACK": "bgp",
        },
        text=True,
        capture_output=True,
        timeout=8,
    )
    return result, capture, status


def test_bgp_candidate_is_fixed_and_scoped_to_three_global_ipv4_peers():
    assert CANDIDATE.read_text(encoding="ascii").splitlines() == COMMANDS
    assert [line.strip() for line in COMMANDS if line.strip().startswith("neighbor ")] == [
        "neighbor 192.0.2.11 remote-as 64513",
        "neighbor 192.0.2.11 ttl-security hops 2",
        "neighbor 192.0.2.12 remote-as 64513",
        "neighbor 192.0.2.12 ttl-security hops 1",
        "neighbor 192.0.2.12 default-originate",
        "neighbor 192.0.2.13 remote-as 64513",
        "neighbor 192.0.2.13 ttl-security hops 254",
        "neighbor 192.0.2.13 soft-reconfiguration inbound",
    ]


@pytest.mark.parametrize(
    ("scenario", "expected_status"),
    [
        ("success", b"complete\n"),
        ("preexisting", b"readback-mismatch preexisting-bgp\n"),
        ("truncated_pre", b"readback-mismatch incomplete-framing\n"),
        ("truncated_post", b"readback-mismatch incomplete-framing\n"),
        ("trailing_data", b"readback-mismatch unexpected-framing\n"),
        ("wrong_block", b"readback-mismatch unscoped-process-child\n"),
        ("wrong_hostname", b"readback-mismatch unexpected-hostname\n"),
        ("duplicate_header", b"readback-mismatch unexpected-framing\n"),
        ("missing_header", b"readback-mismatch unexpected-framing\n"),
        ("banner", b"readback-mismatch unexpected-framing\n"),
        ("duplicate_echo", b"readback-mismatch duplicate-query-echo\n"),
        ("closed_scope", b"readback-mismatch unscoped-process-child\n"),
        ("command_rejected", b"rejected 10 invalid-input\n"),
        ("show_rejected", b"readback-mismatch cli-error\n"),
        ("final_cli_error", b"readback-mismatch cli-error\n"),
        ("missing_setting", b"readback-mismatch incomplete-bgp-block\n"),
        ("duplicate_setting", b"readback-mismatch duplicate-setting\n"),
        ("unexpected_setting", b"readback-mismatch unexpected-setting\n"),
        ("unscoped_child", b"readback-mismatch unscoped-process-child\n"),
        ("unexpected_process", b"readback-mismatch unexpected-process\n"),
    ],
)
def test_bgp_fake_console_requires_exact_global_neighbor_readback(
    tmp_path, scenario, expected_status
):
    result, capture, status = run_console(tmp_path, scenario)
    assert status.read_bytes() == expected_status, result.stderr
    assert replay_bgp.verify_status(status.read_bytes()) == expected_status.decode().strip()
    assert "SYNTHETIC-PRIVATE-CANARY-DO-NOT-EXPORT" not in result.stdout + result.stderr
    if scenario == "success":
        assert result.returncode == 0, result.stderr
        assert capture.exists()
        assert replay_bgp.verify(capture.read_bytes()).splitlines() == COMMANDS
        evidence = capture.read_text(encoding="ascii")
        assert "Synthetic IOS XE BGP candidate:" in evidence
        assert "Pre-configuration readback: no BGP process exists" in evidence
        assert "Allowlisted global BGP lines matched in final running-config:" in evidence
        assert "bgp log-neighbor-changes" not in evidence
        assert "SYNTHETIC-PRIVATE-CANARY-DO-NOT-EXPORT" not in evidence
        for line in FINAL:
            if line != " bgp log-neighbor-changes":
                assert line in evidence
    else:
        assert result.returncode != 0
        assert not capture.exists()
