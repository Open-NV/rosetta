"""Offline isolated IOS XE app-hosting management syntax and replay checks."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from lab.c8000v import replay_tuning as replay
from opennv_rosetta import ConfigError

ROOT = Path(__file__).parents[2]
RUNNER = ROOT / "lab/c8000v/run-c8000v.exp"
pytestmark = pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")

CONSOLE = r"""#!/usr/bin/env python3
import os
import sys

scenario = os.environ["HOSTING_SCENARIO"]
def ask(prompt):
    print(prompt, end="", flush=True)
    return input()

print("Cisco IOS XE Software, Version synthetic")
assert ask("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert ask("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert ask("Press RETURN to get started!") == ""
assert ask("Router>") == "enable"
state = "Router#"
accepted_parent = False
accepted_child = False
show = 0
commands = []
while True:
    line = ask(state)
    commands.append(line)
    if line == "configure terminal":
        state = state[:-1] + "(config)#"
    elif line == "hostname ROSETTA-C8000V":
        state = "ROSETTA-C8000V(config)#"
    elif line in ("end", "terminal length 0"):
        state = "ROSETTA-C8000V#"
    elif line == "show running-config":
        show += 1
        print("Building configuration...")
        print("Current configuration : 512 bytes")
        print("hostname ROSETTA-C8000V")
        print("!")
        if show == 1 and scenario == "preexisting":
            print("app-hosting appid OTHER")
            print("!")
        if show == 1 and scenario == "preexisting-iox":
            print("iox")
            print("!")
        if show == 2 and accepted_parent:
            print("app-hosting appid LAB-APP")
            if accepted_child:
                print(" app-vnic management guest-interface 0")
            if scenario == "unexpected-child":
                print(" app-resource profile CUSTOM")
            print("!")
        print("end")
    elif line == "app-hosting appid LAB-APP":
        if scenario == "reject-parent":
            print("% Invalid input detected")
            state = "ROSETTA-C8000V(config)#"
        elif scenario == "silent-global":
            print("Synthetic diagnostic must stay private")
            state = "ROSETTA-C8000V(config)#"
        elif scenario == "other-submode":
            state = "ROSETTA-C8000V(config-app-host)#"
        elif scenario == "ansi":
            accepted_parent = True
            state = "\x1b[0mROSETTA-C8000V(config-app-hosting)#\x1b[0m"
        elif scenario == "wrong-parent-prompt":
            accepted_parent = True
            state = "ROSETTA-C8000V(config)#"
            sys.exit(9)
        else:
            accepted_parent = True
            state = "ROSETTA-C8000V(config-app-hosting)#"
    elif line == "app-vnic management guest-interface 0":
        assert state.replace("\x1b[0m", "") == "ROSETTA-C8000V(config-app-hosting)#"
        if scenario == "silent-child":
            pass
        elif scenario == "reject-child":
            print("% Invalid input detected")
        else:
            accepted_child = True
            state = "ROSETTA-C8000V(config-app-hosting-mgmt-gateway)#"
    elif line == "exit":
        raise AssertionError("unexpected exit command")
    else:
        raise AssertionError("unexpected command: " + line)
"""


def run_trial(tmp_path: Path, scenario: str):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(CONSOLE, encoding="ascii")
    fake.chmod(0o700)
    capture = tmp_path / "readback.txt"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "ROSETTA_C8000V_READBACK": "hosting",
            "ROSETTA_C8000V_SETTLE": "0",
            "HOSTING_SCENARIO": scenario,
        },
        capture_output=True,
        text=True,
        timeout=12,
    )
    return result, capture, tmp_path / "c8000v-hosting-status.txt"


@pytest.mark.parametrize(
    ("scenario", "commands", "readbacks"),
    [
        ("success", ["accepted", "accepted"], ["matched", "matched"]),
        ("ansi", ["accepted", "accepted"], ["matched", "matched"]),
        (
            "silent-global",
            ["unconfirmed-global", "skipped-parent-unconfirmed"],
            ["not-present", "not-present"],
        ),
        (
            "other-submode",
            ["unconfirmed-submode", "skipped-parent-unconfirmed"],
            ["not-present", "not-present"],
        ),
        ("silent-child", ["accepted", "unconfirmed-submode"], ["matched", "not-present"]),
        (
            "reject-parent",
            ["rejected-invalid-input", "skipped-parent-rejected"],
            ["not-present", "not-present"],
        ),
        ("reject-child", ["accepted", "rejected-invalid-input"], ["matched", "not-present"]),
        ("unexpected-child", ["accepted", "accepted"], ["unavailable", "unavailable"]),
    ],
)
def test_hosting_runner_records_only_exact_command_and_readback_scopes(
    tmp_path, scenario, commands, readbacks
):
    result, capture, status = run_trial(tmp_path, scenario)
    assert result.returncode == 0, result.stderr
    assert replay.verify_status(status.read_bytes()) == "complete"
    raw = capture.read_bytes()
    evidence = replay.verify(raw, mode="hosting")
    assert evidence == {"commands": commands, "readbacks": readbacks}
    assert "Synthetic diagnostic" not in (result.stderr + result.stdout)
    assert b"Synthetic diagnostic" not in raw
    assert b"iox" not in raw.lower()
    assert b"install" not in raw.lower()
    assert b"startup" not in raw.lower()
    for mutation in (
        raw + b"extra\n",
        raw.replace(b"LAB-APP", b"OTHER-APP"),
        raw.replace(b"guest-interface 0", b"guest-interface 1"),
        raw[:-1],
        raw.replace(f"command 1 {commands[0]}".encode(), b"command 1 skipped-parent-rejected"),
        raw.replace(
            f"command 2 {commands[1]}".encode(),
            b"command 2 "
            + (b"skipped-parent-rejected" if commands[0] == "accepted" else b"accepted"),
        ),
    ):
        with pytest.raises(ConfigError):
            replay.verify(mutation, mode="hosting")


@pytest.mark.parametrize("scenario", ["preexisting", "preexisting-iox"])
def test_hosting_runner_rejects_any_preexisting_app_hosting_or_iox_scope(tmp_path, scenario):
    result, capture, status = run_trial(tmp_path, scenario)
    assert result.returncode != 0
    assert status.read_bytes() == b"preexisting-app-hosting\n"
    assert not capture.exists()


def test_hosting_runner_requires_exact_app_hosting_parent_prompt(tmp_path):
    result, capture, status = run_trial(tmp_path, "wrong-parent-prompt")
    assert result.returncode != 0
    assert status.read_bytes() in {b"command-error\n", b"command-timeout\n"}
    assert not capture.exists()


def test_hosting_candidate_is_exact_and_has_no_package_or_startup_commands():
    expected = (ROOT / "lab/c8000v/hosting.cfg").read_text(encoding="ascii")
    assert expected == "app-hosting appid LAB-APP\n app-vnic management guest-interface 0\n"
    assert replay.HOSTING_EXPECTED == expected.splitlines()
    assert all(token not in expected.lower() for token in ("iox", "install", "start", "package"))
