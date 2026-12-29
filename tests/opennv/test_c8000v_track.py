"""Offline guardrails for the opt-in C8000V IP SLA tracking readback path."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from lab.c8000v import replay_track
from opennv_rosetta import ConfigError

ROOT = Path(__file__).parents[2]
RUNNER = ROOT / "lab/c8000v/run-c8000v.exp"

CONSOLE = r"""#!/usr/bin/env python3
import os
scenario = os.environ["TRACK_SCENARIO"]
def ask(prompt):
    print(prompt, end="", flush=True)
    return input()
print("Cisco IOS XE Software, Version synthetic")
assert ask("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert ask("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert ask("Press RETURN to get started!") == ""
assert ask("Router>") == "enable"
state = "Router#"
accepted = []
show = 0
while True:
    command = ask(state)
    if command == "configure terminal":
        state = "Router(config)#" if state == "Router#" else "ROSETTA-C8000V(config)#"
    elif command == "hostname ROSETTA-C8000V":
        state = "ROSETTA-C8000V(config)#"
    elif command in ("end", "terminal length 0"):
        state = "ROSETTA-C8000V#"
    elif command == "show running-config":
        show += 1
        print("Building configuration...")
        print("Current configuration : 900 bytes")
        print("hostname ROSETTA-C8000V")
        print("!")
        if show == 1 and scenario == "preexisting":
            print("ip sla 101")
            print(" icmp-echo 192.0.2.2 source-interface GigabitEthernet1")
        elif show == 1 and scenario == "default-interfaces":
            print("interface GigabitEthernet1")
            print(" shutdown")
            print(" no ip address")
            print("interface GigabitEthernet2")
            print(" shutdown")
            print(" no ip address")
        elif show > 1:
            context = ""
            for line in accepted:
                if line.startswith("interface ") or line.startswith("ip sla "):
                    context = line
                    print(line)
                elif line.startswith(("track ", "ip route ")):
                    context = ""
                    print(line)
                elif context:
                    if scenario == "swapped-addresses" and line.startswith("ip address "):
                        line = line.replace("192.0.2.1", "198.51.100.1").replace("198.51.100.1", "192.0.2.1")
                    print(" " + line)
                    if scenario == "default-interfaces" and context.startswith("interface "):
                        print(" negotiation auto")
                        print(" shutdown")
            if scenario == "extra-scoped":
                print("ip sla 101")
                print(" icmp-echo 192.0.2.2 source-interface GigabitEthernet1")
                print(" threshold 500")
            if scenario == "secret":
                print("username LAB password PRIVATE-CANARY")
        print("!")
        print("end")
        state = "ROSETTA-C8000V#"
    elif command.startswith(("interface ", "description ", "ip address ", "ip sla ", "icmp-echo ", "frequency ", "timeout ", "track ", "ip route ")):
        if scenario == "reject-route" and command.startswith("ip route "):
            assert "198.51.100.2" not in command
            print("% Invalid input detected")
        elif scenario == "reject-second-parent" and command == "interface GigabitEthernet2":
            print("% Invalid input detected")
        elif scenario == "silent-parent" and command == "interface GigabitEthernet2":
            state = "ROSETTA-C8000V(config)#"
        elif scenario == "silent-echo" and command.startswith("icmp-echo "):
            state = "ROSETTA-C8000V(config-ip-sla)#"
        elif scenario in {"reject-second-parent", "silent-parent"} and "BACKUP" in command:
            raise AssertionError("unexpected child after parent failure")
        elif scenario == "silent-echo" and command.startswith("frequency "):
            raise AssertionError("unexpected child after echo context failure")
        else:
            accepted.append(command)
            if command.startswith("interface "):
                state = "ROSETTA-C8000V(config-if)#"
            elif command == "ip sla 101":
                state = "ROSETTA-C8000V(config-ip-sla)#"
            elif command.startswith("icmp-echo "):
                state = "ROSETTA-C8000V(config-ip-sla-echo)#"
            elif command.startswith("track 101 "):
                state = "ROSETTA-C8000V(config-track)#"
    else:
        raise AssertionError("unexpected command: " + command)
"""


def run_console(tmp_path: Path, scenario: str):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(CONSOLE, encoding="ascii")
    fake.chmod(0o700)
    capture = tmp_path / "readback.txt"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "ROSETTA_C8000V_READBACK": "track",
            "ROSETTA_C8000V_SETTLE": "0",
            "TRACK_SCENARIO": scenario,
        },
        capture_output=True,
        text=True,
        timeout=12,
    )
    return result, capture, tmp_path / "c8000v-track-status.txt"


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
@pytest.mark.parametrize(
    "scenario",
    [
        "success",
        "default-interfaces",
        "preexisting",
        "reject-route",
        "reject-second-parent",
        "silent-parent",
        "silent-echo",
        "extra-scoped",
        "secret",
        "swapped-addresses",
    ],
)
def test_track_expect_runner_is_bounded_and_sanitized(tmp_path, scenario):
    result, capture, status = run_console(tmp_path, scenario)
    assert status.exists(), result.stderr + result.stdout
    state = replay_track.verify_status(status.read_bytes())
    if scenario == "preexisting":
        assert state == "preexisting-track"
        assert result.returncode != 0
        assert not capture.exists()
        return
    assert state == "complete"
    assert result.returncode == 0, result.stderr + result.stdout
    raw = capture.read_bytes()
    assert b"PRIVATE-CANARY" not in raw
    evidence = replay_track.verify(raw)
    if scenario == "reject-route":
        assert evidence["commands"][-2:] == ["rejected-invalid-input", "skipped-after-failure"]
        assert evidence["readbacks"][-2:] == ["not-present", "not-present"]
    elif scenario in {"reject-second-parent", "silent-parent", "silent-echo"}:
        pos = 7 if scenario == "silent-echo" else 3
        error = (
            "rejected-invalid-input"
            if scenario == "reject-second-parent"
            else "unconfirmed-context"
        )
        assert evidence["commands"] == ["accepted"] * pos + [error] + ["skipped-after-failure"] * (
            12 - pos
        )
        assert evidence["readbacks"] == ["matched"] * pos + ["not-present"] * (13 - pos)
        altered = raw.replace(b"command 1 accepted", b"command 1 skipped-after-failure")
        with pytest.raises(ConfigError, match="skip sequence"):
            replay_track.verify(altered)
    elif scenario in {"extra-scoped", "swapped-addresses"}:
        assert evidence["readbacks"] == ["unavailable"] * len(replay_track.EXPECTED)
    else:
        assert evidence["commands"] == ["accepted"] * len(replay_track.EXPECTED)
        assert evidence["readbacks"] == ["matched"] * len(replay_track.EXPECTED)
    for mutation in (raw + b"extra\n", raw.replace(b"LAB-TRACK", b"LAB-ALTERED"), raw[:-1]):
        with pytest.raises(ConfigError):
            replay_track.verify(mutation)
    matched = scenario in {"success", "default-interfaces", "secret"}
    assert replay_track.matched(evidence) is matched
    checked = subprocess.run(
        [
            sys.executable,
            str(ROOT / "lab/c8000v/replay_track.py"),
            str(capture),
            "--status",
            str(status),
        ],
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert checked.returncode == (0 if matched else 2), checked.stderr
    assert ("All 13 commands and readbacks matched" in checked.stdout) is matched
    assert ("unconfirmed" in checked.stderr) is not matched


def test_tracking_replay_rejects_unfixed_candidate_and_status():
    with pytest.raises(ConfigError):
        replay_track.verify_status(b"complete\nraw output\n")
    with pytest.raises(ConfigError):
        replay_track.verify(b"hostname ROSETTA-C8000V\n")


def test_track_mode_is_opt_in_and_does_not_schedule_probe():
    candidate = (ROOT / "lab/c8000v/track.cfg").read_text(encoding="ascii")
    assert "ip sla schedule" not in candidate
    assert "track 101 ip sla 101 reachability" in candidate
    assert "203.0.113.0 255.255.255.0 192.0.2.2 track 101" in candidate
    assert "203.0.113.0 255.255.255.0 198.51.100.2 250" in candidate
    runner = (ROOT / "lab/c8000v/run-c8000v.exp").read_text(encoding="utf-8")
    assert 'eq "track"' in runner
    shell = (ROOT / "lab/c8000v/run.sh").read_text(encoding="utf-8")
    assert "track) start_container track ;;" in shell
