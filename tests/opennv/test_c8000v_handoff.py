"""Serial-only tests for bounded IOS XE config handoff."""

import os
import subprocess
from pathlib import Path

import pytest

from lab.c8000v import replay_handoff as handoff

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "lab/c8000v/run-c8000v.exp"
PLAN = ROOT / "lab/c8000v/handoff.psv"

CONSOLE = r"""#!/usr/bin/env python3
import os

scenario = os.environ["HANDOFF_SCENARIO"]
rows = [line.rstrip("\n").split("|", 3) for line in open(os.environ["HANDOFF_PLAN"], encoding="utf-8")]
base = ["hostname ROSETTA-C8000V", "interface GigabitEthernet1", "interface GigabitEthernet2"]
if scenario in {"baseline-present", "existing-rejected", "existing-invalid"}:
    base.append("ip name-server 192.0.2.53")
blocks = {}
parent = ""
reads = 0
hostname_set = False


def prompt(value):
    print(value, end="", flush=True)
    answer = input()
    with open(os.environ["HANDOFF_TRACE"], "a", encoding="utf-8") as trace:
        trace.write(value + " => " + answer + "\n")
    return answer


assert prompt("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert prompt("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert prompt("Press RETURN to get started!") == ""
assert prompt("Router>") == "enable"
state = "Router#"
while True:
    command = prompt(state)
    if command == "configure terminal":
        state = "ROSETTA-C8000V(config)#" if hostname_set else "Router(config)#"
    elif command == "hostname ROSETTA-C8000V":
        hostname_set = True
        state = "ROSETTA-C8000V(config)#"
    elif command in {"terminal length 0", "terminal width 200"}:
        state = "ROSETTA-C8000V#"
    elif command == "end":
        parent = ""
        state = "ROSETTA-C8000V#"
    elif command == "exit":
        parent = ""
        state = "ROSETTA-C8000V(config)#"
    elif command == "show running-config":
        reads += 1
        lines = []
        for header in base:
            lines.append(header)
            lines.extend(" " + child for child in blocks.get(header, []))
        for header, children in blocks.items():
            if header not in base:
                lines.append(header)
                lines.extend(" " + child for child in children)
        if scenario == "banner":
            lines.insert(0, "banner motd ^CNEVER-EXPORT^C")
        if scenario == "wrong-parent" and reads > 1:
            index = lines.index("interface Tunnel210")
            lines.remove(" ip address 10.50.0.1 255.255.255.0")
            lines.extend(["interface Loopback99", " ip address 10.50.0.1 255.255.255.0"])
        if scenario == "nested" and reads > 1:
            lines.remove(" ip address 10.50.0.1 255.255.255.0")
            index = lines.index("interface Tunnel210")
            lines[index + 1:index + 1] = [" interface Tunnel211", "  ip address 10.50.0.1 255.255.255.0"]
        if scenario == "incomplete-baseline" and reads == 1:
            lines.remove("interface GigabitEthernet2")

        if scenario == "incomplete-target" and reads == 2 and blocks:
            lines.remove("interface GigabitEthernet2")
        if scenario == "after-end":
            print("Current configuration : 4096 bytes")
            for line in lines:
                print(line)
            print("end")
            print("unrelated trailing NEVER-EXPORT")
            state = "ROSETTA-C8000V#"
            continue
        print("Current configuration : 4096 bytes")
        for line in lines:
            print(line)
        print("end")
        state = "ROSETTA-C8000V#"
    elif any(command == row[1] for row in rows if row[1]):
        if scenario == "parent-rejected" and command == "archive":
            print("% Invalid input detected")
            parent = ""
            state = "ROSETTA-C8000V(config)#"
            continue
        parent = command
        blocks.setdefault(parent, [])
        state = "ROSETTA-C8000V(config-child)#"
    else:
        row = next((row for row in rows if (parent, command) == (row[1],row[2])), None)
        if row is None:
            raise AssertionError("unexpected command " + command)
        if scenario in {"command-invalid","existing-invalid"} and row[0] == "resolver":
            print("% Invalid command: NEVER-EXPORT")
            continue
        if scenario in {"command-rejected","existing-rejected"} and row[0] == "resolver":
            print("% Command rejected: NEVER-EXPORT")
            continue
        if scenario == "drift" and row[0] == "hub-mode":
            state = "ROSETTA-C8000V(config)#"
        if scenario=="duplicate" and row[0]=="ntp":
            base.extend([command,command])
        if scenario == "rejected" and row[0] == "hub-map":
            print("% Invalid input detected")
            continue
        if scenario == "error" and row[0] == "hub-map":
            print("% Cannot configure this feature")
            continue
        shown = row[3] or command
        if parent:
            blocks[parent].append(shown)
        else:
            if shown not in base:
                base.append(shown)
"""


def run_console(tmp_path, scenario):
    mock = tmp_path / "qemu-system-x86_64"
    mock.write_text(CONSOLE, encoding="utf-8")
    mock.chmod(0o700)
    capture = tmp_path / "handoff.txt"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "HANDOFF_SCENARIO": scenario,
            "HANDOFF_PLAN": str(PLAN),
            "HANDOFF_TRACE": str(tmp_path / "trace.txt"),
            "ROSETTA_C8000V_READBACK": "handoff",
            "ROSETTA_C8000V_SETTLE": "0",
        },
        capture_output=True,
        text=True,
        timeout=6,
    )
    return result, capture


def parse_capture(path):
    lines = path.read_text(encoding="ascii").splitlines()
    expected_ids = [row[0] for row in handoff.rows()]
    assert len(lines) == len(expected_ids)
    records = [line.split("|") for line in lines]
    assert [row[0] for row in records] == expected_ids
    assert all(len(row) == 5 for row in records)
    assert all(flag in {"0", "1"} for row in records for flag in row[2:])
    return records


@pytest.mark.parametrize("scenario", ["accepted", "baseline-present"])
def test_fake_serial_handoff_records_three_presence_snapshots(tmp_path, scenario):
    result, capture = run_console(tmp_path, scenario)
    assert result.returncode == 0, result.stderr
    records = parse_capture(capture)
    for row in records:
        expected = (
            ["1", "1", "1"]
            if scenario == "baseline-present" and row[0] == "resolver"
            else ["0", "1", "1"]
        )
        assert row[1] == "accepted" and row[2:] == expected


@pytest.mark.parametrize(
    ("scenario", "status", "row_id"),
    [("rejected", "rejected", "hub-map"), ("error", "error", "hub-map")],
)
def test_command_rejection_and_error_are_reported_without_raw_cli_leaks(
    tmp_path, scenario, status, row_id
):
    result, capture = run_console(tmp_path, scenario)
    assert result.returncode == 0, result.stderr
    assert capture.exists()
    record = next(row for row in parse_capture(capture) if row[0] == row_id)
    assert record[1] == status and record[2:] == ["0", "0", "0"]
    output = result.stdout + result.stderr
    assert "% Invalid input detected" not in output
    assert "% Cannot configure this feature" not in output
    assert "NEVER-EXPORT" not in output


def test_rejected_parent_marks_children_without_sending_them(tmp_path):
    result, capture = run_console(tmp_path, "parent-rejected")
    assert result.returncode == 0, result.stderr
    records = parse_capture(capture)
    by_id = {row[0]: row for row in records}
    assert by_id["archive-path"][1:] == ["parent-rejected", "0", "0", "0"]
    assert by_id["archive-count"][1:] == ["parent-rejected", "0", "0", "0"]
    trace = (tmp_path / "trace.txt").read_text()
    assert "path bootflash" not in trace and "maximum 7" not in trace
    assert "% Invalid input detected" not in result.stdout + result.stderr


@pytest.mark.parametrize("scenario", ["banner", "after-end", "duplicate", "drift"])
def test_malformed_running_config_is_rejected(tmp_path, scenario):
    result, capture = run_console(tmp_path, scenario)
    assert result.returncode != 0
    assert not capture.exists()
    assert "NEVER-EXPORT" not in result.stdout + result.stderr
    assert "banner motd" not in result.stdout + result.stderr


@pytest.mark.parametrize("scenario", ["wrong-parent", "nested"])
def test_wrong_parent_readback_does_not_count_as_present(tmp_path, scenario):
    result, capture = run_console(tmp_path, scenario)
    assert result.returncode == 0, result.stderr
    record = next(row for row in parse_capture(capture) if row[0] == "hub-ip")
    assert record[1] == "accepted" and record[2:] == ["0", "0", "0"]


@pytest.mark.parametrize("scenario", ["incomplete-baseline", "incomplete-target"])
def test_incomplete_anchor_readback_retries_to_a_clean_capture(tmp_path, scenario):
    result, capture = run_console(tmp_path, scenario)
    assert result.returncode == 0, result.stderr
    assert result.stderr.count("discarded") == 1
    records = parse_capture(capture)
    assert all(row[1] == "accepted" for row in records)


@pytest.mark.parametrize(
    "scenario,bit",
    [
        ("command-rejected", "0"),
        ("existing-rejected", "1"),
        ("command-invalid", "0"),
        ("existing-invalid", "1"),
    ],
)
def test_explicit_rejection_is_not_prompt_acceptance(tmp_path, scenario, bit):
    result, capture = run_console(tmp_path, scenario)
    assert result.returncode == 0
    assert "NEVER-EXPORT" not in result.stderr + result.stdout + capture.read_text()
    assert parse_capture(capture)[0] == ["resolver", "rejected", bit, bit, bit]
    assert handoff.replay(capture.read_bytes())["by_id"]["resolver"] == "rejected"


def test_handoff_plan_uses_only_global_or_one_level_parents():
    allowed = (
        "interface ",
        "router ",
        "ip access-list ",
        "ipv6 access-list ",
        "route-map ",
        "archive",
        "telemetry",
    )
    for _, parent, command, expected in handoff.rows():
        assert command and "\n" not in command and "|" not in command
        assert expected == "" or ("\n" not in expected and "|" not in expected)
        assert not parent or parent.startswith(allowed)
        assert not parent or parent.strip() == parent
