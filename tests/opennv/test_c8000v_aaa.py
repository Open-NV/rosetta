"""Offline guard, replay, and fake-console tests for the endpoint-only AAA phase."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from lab.c8000v import replay_aaa
from opennv_rosetta import ConfigError, parse, translate

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab/c8000v"
RUNNER = LAB / "run-c8000v.exp"


def artifact(command_status="accepted", match="1", unmodeled=0):
    rows = [
        replay_aaa.INPUT,
        f"plan {replay_aaa.PLAN}",
        "baseline clear",
        f"unmodeled {unmodeled}",
        *[f"command-{i:02d} {command_status}" for i in range(1, len(replay_aaa.COMMANDS) + 1)],
        *[f"match-{i:02d} {match}" for i in range(1, len(replay_aaa.EXPECTED) + 1)],
    ]
    return ("\n".join(rows) + "\n").encode("ascii")


def test_plan_is_sealed_nonsecret_and_has_reverse_order_groups():
    plan = (LAB / "aaa.cfg").read_text("ascii")
    assert replay_aaa.PLAN == "82c565d14d64b8b9e2e7c0a7820dab566ffbd31dee5ce8f607283168ff7e5676"
    assert "aaa new-model" not in plan
    assert " key " not in plan
    model = parse("iosxe", plan)
    aaa = model["opennv-rosetta:device"]["aaa-servers"]
    assert [row["server-name"] for row in aaa["xe-tacacs"]["server-group"]] == [
        ["LAB-TAC2", "LAB-TAC1"]
    ]
    assert aaa["group"][0]["member"] == ["LAB-RAD2", "LAB-RAD1"]
    assert parse("iosxe", translate("iosxe", model)) == model


def test_replay_accepts_complete_and_records_rejections_or_omissions():
    assert "groups-complete matched-20-of-20 rejected-0 unmodeled-0" in replay_aaa.verify(
        artifact()
    )
    rows = artifact().decode().splitlines()
    commands = replay_aaa.COMMANDS
    rejected_groups = 0
    for group_name in ("aaa group server tacacs+ LAB-TAC", "aaa group server radius LAB-RAD"):
        group_parent = commands.index(group_name)
        rows[4 + group_parent] = f"command-{group_parent + 1:02d} rejected-invalid-input"
        rejected_groups += 1
        exit_index = next(
            i for i in range(group_parent + 1, len(commands)) if commands[i].strip() == "exit"
        )
        for offset in range(group_parent + 1, exit_index):
            rows[4 + offset] = f"command-{offset + 1:02d} skipped-parent-rejected"
        rows[4 + exit_index] = f"command-{exit_index + 1:02d} skipped-parent-rejected"
    for i in range(15, 21):
        rows[4 + len(commands) + i - 1] = f"match-{i:02d} 0"
    rejected = ("\n".join(rows) + "\n").encode()
    summary = replay_aaa.verify(rejected)
    assert "groups-partial-or-rejected" in summary
    assert f"rejected-{rejected_groups}" in summary
    rows = artifact().decode().splitlines()
    rows[4 + 2] = "command-03 rejected-invalid-input"
    rows[4 + len(replay_aaa.COMMANDS) + 2] = "match-03 0"
    assert "endpoint-readback-partial matched-13-of-14 rejected-1" in replay_aaa.verify(
        ("\n".join(rows) + "\n").encode()
    )
    assert "endpoint-readback-partial matched-13-of-14" in replay_aaa.verify(
        artifact(match="1", unmodeled=2).replace(b"match-14 1", b"match-14 0")
    )


@pytest.mark.parametrize(
    "raw",
    [
        artifact().replace(b"baseline clear", b"baseline maybe"),
        artifact().replace(b"command-01 accepted", b"command-01 accepted raw-secret"),
        artifact().replace(b"match-01 1", b"match-01 true"),
        artifact().replace(b"match-01 1", b"match-01 0"),
        artifact().replace(b"match-16 1", b"match-16 0"),
        artifact().replace(b"unmodeled 0", b"unmodeled +0"),
        artifact().replace(b"unmodeled 0", b"unmodeled 000"),
        artifact().replace(b"unmodeled 0", b"unmodeled 1_2"),
        artifact().replace(b"command-01 accepted", b"command-01 skipped-parent-rejected"),
        artifact().replace(b"\n", b"\v"),
        artifact() + b"raw-running-config-line\n",
        b"C8000V AAA endpoint projection v1\r\n",
    ],
)
def test_replay_rejects_unbounded_or_malformed_artifacts(raw):
    with pytest.raises(ConfigError):
        replay_aaa.verify(raw)


@pytest.mark.parametrize(
    "status",
    [b"complete\n", b"groups-rejected\n", b"preexisting-target\n", b"endpoint-readback-partial\n"],
)
def test_status_replay_accepts_only_fixed_categories(status):
    assert replay_aaa.verify_status(status) == status.decode().strip()
    with pytest.raises(ConfigError):
        replay_aaa.verify_status(b"raw CLI rejection\n")


FAKE_CONSOLE = r"""#!/usr/bin/env python3
import os
import sys

scenario = os.environ["AAA_SCENARIO"]
state = "Router>"
parent = None
running = []
show_count = 0
def prompt(value):
    print(value, end="", flush=True)
    return input()
assert prompt("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert prompt("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert prompt("Press RETURN to get started!") == ""
assert prompt("Router>") == "enable"
state = "Router#"
while True:
    command = prompt(state)
    if command == "configure terminal": state = "Router(config)#" if state == "Router#" else "ROSETTA-C8000V(config)#"
    elif command == "hostname ROSETTA-C8000V": state = "ROSETTA-C8000V(config)#"
    elif command == "end": state = "ROSETTA-C8000V#"; parent = None
    elif command == "terminal length 0": state = "ROSETTA-C8000V#"
    elif command == "aaa new-model":
        assert scenario.startswith("model-")
        if scenario == "model-rejected": print("% Invalid input")
        elif scenario == "model-duplicate": running.extend([command,command])
        elif scenario != "model-absent": running.append(command)
    elif command == "show running-config":
        show_count += 1
        if scenario == "redraw":
            print("\x1b[2KBuilding configuration...\b")
        if scenario == "preamble":
            print("tacacs server LAB-TAC1")
        print("Building configuration...")
        print("Current configuration : 12345 bytes")
        if scenario in ("banner", "unterminated"):
            print("banner login ^C")
            print("tacacs server LAB-TAC1")
            print("end")
            if scenario == "banner": print("^C")
        if scenario == "controls":
            print("tacacs server LAB-\x08TAC1")
        if scenario == "escape":
            print("\x1b[2Khostname ROSETTA-C8000V")
        if scenario == "repeated":
            print("Current configuration : 12345 bytes")
        print("hostname ROSETTA-C8000V")
        print("description NEVER-EXPORT")
        if scenario == "missing-parent" and show_count > 1:
            running.remove(" port 149")
        if scenario == "wrong-order" and show_count > 1:
            i = running.index(" server name LAB-TAC2")
            running[i], running[i+1] = running[i+1], running[i]
        if scenario == "unmodeled" and show_count > 1:
            running.insert(2," unexpected NEVER-EXPORT")
        if scenario == "model-preexisting" and show_count == 1:
            print("aaa new-model")
        if scenario == "preexisting" and show_count == 1:
            print("tacacs server LAB-TAC1")
        elif show_count > 1:
            block = None
            for line in running:
                if not line.startswith(" ") and line != "!": block = line
                if scenario == "groups-rejected" and block and block.startswith("aaa group server"):
                    continue
                print(line)
        print("end")
        state = "ROSETTA-C8000V#"
    elif command == "exit": state = "ROSETTA-C8000V(config)#"; parent = None
    elif scenario == "groups-rejected" and command.startswith("aaa group server"):
        print("% AAA: group rejected")
        state = "ROSETTA-C8000V(config)#"
    elif command.startswith(("tacacs server ", "radius server ", "aaa group server ")):
        parent = command
        running.append(command)
        if command.startswith("tacacs server"): state = "ROSETTA-C8000V(config-server-tacacs)#"
        elif command.startswith("radius server"): state = "ROSETTA-C8000V(config-radius-server)#"
        elif "tacacs+" in command: state = "ROSETTA-C8000V(config-sg-tacacs+)#"
        else: state = "ROSETTA-C8000V(config-sg-radius)#"
    elif parent:
        running.append(" " + command)
    else:
        raise AssertionError(command)
"""


@pytest.mark.parametrize(
    "scenario",
    [
        "success",
        "groups-rejected",
        "preexisting",
        "missing-parent",
        "wrong-order",
        "unmodeled",
        "redraw",
        "banner",
        "unterminated",
        "controls",
        "escape",
        "repeated",
        "preamble",
        "model-success",
        "model-preexisting",
        "model-absent",
        "model-duplicate",
        "model-rejected",
    ],
)
def test_fake_serial_runner_stores_only_allowlisted_projection(tmp_path, scenario):
    if not shutil.which("expect"):
        pytest.skip("requires Tcl Expect")
    emulator = tmp_path / "qemu-system-x86_64"
    emulator.write_text(FAKE_CONSOLE, encoding="utf-8")
    emulator.chmod(0o700)
    capture = tmp_path / "aaa-projection.txt"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "AAA_SCENARIO": scenario,
            "ROSETTA_C8000V_AAA_MODEL": "1" if scenario.startswith("model-") else "0",
            "ROSETTA_C8000V_SETTLE": "0",
            "ROSETTA_C8000V_READBACK": "aaa",
        },
        capture_output=True,
        text=True,
        timeout=10,
    )
    if scenario == "model-rejected":
        assert result.returncode != 0 and not capture.exists()
        return
    status_path = tmp_path / "c8000v-aaa-status.txt"
    assert status_path.exists(), result.stderr + result.stdout
    status = replay_aaa.verify_status(status_path.read_bytes())
    assert "NEVER-EXPORT" not in result.stdout + result.stderr
    if scenario == "model-success":
        assert result.returncode == 0 and status == "complete"
        assert "groups-complete" in replay_aaa.verify(capture.read_bytes(), model=True)
        with pytest.raises(ConfigError):
            replay_aaa.verify(capture.read_bytes())
        with pytest.raises(ConfigError):
            replay_aaa.verify(artifact(), model=True)
    elif scenario in {
        "unterminated",
        "controls",
        "escape",
        "repeated",
        "preamble",
        "model-absent",
        "model-duplicate",
    }:
        assert result.returncode != 0
        assert status == "runner-failed"
        assert not capture.exists()
    elif scenario in {"preexisting", "model-preexisting"}:
        assert result.returncode != 0
        assert status == "preexisting-target"
        assert not capture.exists()
    else:
        assert result.returncode == 0, result.stderr
        assert b"NEVER-EXPORT" not in capture.read_bytes()
        summary = replay_aaa.verify(capture.read_bytes())
        observed = capture.read_text().splitlines()
        if scenario == "missing-parent":
            assert status == "endpoint-readback-partial" and "matched-13-of-14" in summary
            assert "match-03 0" in observed and "match-08 1" in observed
        elif scenario == "unmodeled":
            assert status == "endpoint-readback-partial" and "unmodeled-1" in summary
        else:
            assert status == (
                "complete" if scenario in {"success", "redraw", "banner"} else "groups-rejected"
            )
            assert "endpoint-readback-complete" in summary
            assert ("groups-complete" in summary) == (scenario in {"success", "redraw", "banner"})
            if scenario == "wrong-order":
                assert (
                    "match-15 1" in observed
                    and "match-16 0" in observed
                    and "match-17 0" in observed
                )
