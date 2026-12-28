"""Offline fake-console assertions for the bounded C8000V IKEv2 campaign."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from lab.c8000v.replay_ipsec import COMMANDS, EXPECTED, INPUT, OUTPUT, verify, verify_status
from opennv_rosetta import ConfigError

RUNNER = Path(__file__).parents[2] / "lab/c8000v/run-c8000v.exp"

CONSOLE = r"""#!/usr/bin/env python3
import os
import sys

scenario = os.environ["IPSEC_CASE"]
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
    ("crypto ikev2 proposal LAB-IKE-VERIFY", "ROSETTA-C8000V(config-ikev2-proposal)#"),
    ("encryption aes-cbc-256", "ROSETTA-C8000V(config-ikev2-proposal)#"),
    ("integrity sha256", "ROSETTA-C8000V(config-ikev2-proposal)#"),
    ("group 14", "ROSETTA-C8000V(config-ikev2-proposal)#"),
    ("exit", "ROSETTA-C8000V(config)#"),
    ("crypto ikev2 policy LAB-IKE-POLICY-VERIFY", "ROSETTA-C8000V(config-ikev2-policy)#"),
    ("proposal LAB-IKE-VERIFY", "ROSETTA-C8000V(config-ikev2-policy)#"),
    ("exit", "ROSETTA-C8000V(config)#"),
    ("end", "ROSETTA-C8000V#"),
]
for command, next_state in steps:
    assert prompt(state) == command
    state = next_state
    if scenario == "rejected" and command == "encryption aes-cbc-256":
        print("% Invalid input detected")
        sys.exit(8)

assert prompt(state) == "terminal length 0"
assert prompt(state) == "show running-config"

lines = [
    "Building configuration...",
    "Current configuration : 321 bytes",
    "unrelated-test-canary NEVER-EXPORT",
    "crypto ikev2 proposal LAB-IKE-VERIFY",
    " encryption aes-cbc-256",
    " integrity sha256",
    " group 14",
    "!",
    "crypto ikev2 policy LAB-IKE-POLICY-VERIFY",
    " proposal LAB-IKE-VERIFY",
    "!",
    "end",
]
if scenario == "duplicate":
    lines.insert(5, " integrity sha256")
elif scenario == "wrong-child":
    lines.insert(5, " unrelated-test-canary NEVER-EXPORT")
elif scenario == "missing":
    lines.remove(" integrity sha256")
elif scenario == "no-end":
    lines.remove("end")
elif scenario == "banner":
    lines = ["banner motd ^C", *lines, "^C", "end"]
elif scenario == "reordered":
    lines.remove(" group 14")
    lines.insert(lines.index(" encryption aes-cbc-256"), " group 14")
for line in lines:
    print(line)
print("ROSETTA-C8000V#", end="", flush=True)
"""


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
@pytest.mark.parametrize(
    ("scenario", "code", "status"),
    [
        ("success", 0, b"complete\n"),
        ("reordered", 0, b"complete\n"),
        ("rejected", 1, b"rejected 2 invalid-input\n"),
        ("duplicate", 1, b"readback-mismatch unexpected-target-child\n"),
        ("wrong-child", 1, b"readback-mismatch unexpected-target-child\n"),
        ("missing", 1, b"readback-mismatch incomplete-target-block\n"),
        ("no-end", 1, b"readback-mismatch missing-end-marker\n"),
        ("banner", 1, b"readback-mismatch missing-target-block\n"),
    ],
)
def test_projected_fake_console_outcome(tmp_path, scenario, code, status):
    emulator = tmp_path / "qemu-system-x86_64"
    emulator.write_text(CONSOLE, encoding="utf-8")
    emulator.chmod(0o700)
    capture = tmp_path / "readback.txt"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "IPSEC_CASE": scenario,
            "ROSETTA_C8000V_READBACK": "ipsec",
        },
        capture_output=True,
        text=True,
        timeout=8,
    )
    assert result.returncode == code, result.stderr
    status_path = tmp_path / "c8000v-ipsec-status.txt"
    assert status_path.read_bytes() == status
    verify_status(status)
    assert "NEVER-EXPORT" not in result.stdout + result.stderr
    assert capture.exists() == (code == 0)
    if code == 0:
        observed = EXPECTED.copy()
        if scenario == "reordered":
            observed.insert(1, observed.pop(3))
        assert verify(capture.read_bytes()) == "\n".join(observed) + "\n"
        assert b"NEVER-EXPORT" not in capture.read_bytes()


def test_replay_strict_allowlist():
    good = "\n".join([INPUT, *COMMANDS, OUTPUT, *EXPECTED]) + "\n"
    assert verify(good.encode()) == "\n".join(EXPECTED) + "\n"
    for raw in [good.replace("sha256", "sha1").encode(), good.encode() + b"extra\n"]:
        with pytest.raises(ConfigError):
            verify(raw)
    for raw in [
        b"rejected 0 invalid-input\n",
        b"rejected 1 invalid-input extra\n",
        b"complete\nextra\n",
    ]:
        with pytest.raises(ConfigError):
            verify_status(raw)


def test_first_proposal_rejection_is_independent_of_offline_round_trip():
    import hashlib
    import json

    from opennv_rosetta import parse, translate

    root = RUNNER.parents[2]
    trial = root / "fixtures/captures/iosxe/c8000v-trial-15"
    assert {p.name for p in trial.iterdir()} == {"status.txt", "result.json"}
    result = json.loads((trial / "result.json").read_text())
    raw = (trial / "status.txt").read_bytes()
    verify_status(raw)
    assert raw == b"rejected 1 invalid-input\n"
    assert result["status"] == "rejected" and result["category"] == "invalid-input"
    assert result["rejected_command_index"] == 1
    assert result["rejected_command"] == EXPECTED[0]
    assert result["release"] == "17.18.5"
    assert result["resources"] == {
        "network": "none",
        "container_memory_gib": 6,
        "cpus": 1,
        "host_mounts": False,
    }
    assert not result["readback_verified"] and not result["subsequent_commands_attempted"]
    assert not result["license_state_verified"]
    (path,) = result["planned_inputs"]
    data = (root / path).read_bytes()
    assert hashlib.sha256(data).hexdigest() == result["runner_sha256"][path]
    source = data.decode("ascii")
    assert [s for s in source.splitlines() if s != "!"] == EXPECTED
    rows = json.loads((root / "fixtures/research/iosxe.json").read_text())
    case = next(r for r in rows if r["id"] == result["candidate_id"])
    model = parse("iosxe", source)
    assert parse("iosxe", case["native"]) == model
    assert parse("iosxe", translate("iosxe", model)) == model
