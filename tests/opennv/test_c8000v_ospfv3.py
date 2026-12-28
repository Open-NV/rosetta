"""Offline regression coverage for the isolated C8000V OSPFv3 projection."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from lab.c8000v.replay_ospfv3 import (
    BASELINE,
    COMMANDS,
    EXPECTED,
    INPUT,
    OUTPUT,
    verify,
    verify_status,
)
from opennv_rosetta import ConfigError

ROOT = Path(__file__).parents[2]
RUNNER = ROOT / "lab/c8000v/run-c8000v.exp"

CONSOLE = r"""#!/usr/bin/env python3
import os
import json
import sys

scenario = os.environ["OSPFV3_CASE"]
def prompt(value):
    print(value, end="", flush=True)
    answer = input()
    with open(os.environ["OSPFV3_TRACE"], "a", encoding="utf-8") as trace:
        trace.write(value + " => " + answer + "\\n")
    return answer

print("Cisco IOS XE Software, Version synthetic")
assert prompt("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert prompt("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert prompt("Press RETURN to get started!") == ""
assert prompt("Router>") == "enable"
state = "Router#"
index = 0
show_count = 0
post_lines = json.loads(os.environ["OSPFV3_LINES"])
while True:
    command = prompt(state)
    if command == "configure terminal":
        state = "Router(config)#" if state == "Router#" else "ROSETTA-C8000V(config)#"
    elif command == "hostname ROSETTA-C8000V":
        state = "ROSETTA-C8000V(config)#"
    elif command == "end":
        state = "ROSETTA-C8000V#"
    elif command == "terminal length 0":
        state = "ROSETTA-C8000V#"
    elif command == "show running-config":
        show_count += 1
        if show_count == 1:
            lines = ["Building configuration...", "Current configuration : 90 bytes", "interface GigabitEthernet1","!", "interface GigabitEthernet2","!", "end"]
        else:
            lines = ["Building configuration...", "Current configuration : 900 bytes", *post_lines, "end"]
            if scenario == "banner":
                lines.insert(2,"banner motd @")
            if scenario == "after-end":
                lines.append("unrelated trailing message")
            if scenario in {"disjoint","settling"} and show_count == 2:
                lines.remove(" ipv6 ospf cost 35")
            if scenario == "disjoint" and show_count == 3:
                lines.remove(" ospfv3 203 priority 0")
            if scenario == "wrong-parent":
                lines.insert(lines.index("router ospfv3 203") + 1, "!")
            if scenario == "unexpected-child":
                lines.insert(lines.index("interface GigabitEthernet1") + 2, " ipv6 ospf dead-interval 999")
        print("unrelated NEVER-EXPORT")
        for line in lines:
            print(line)
        state = "ROSETTA-C8000V#"
    else:
        index += 1
        if scenario == "rejected" and command == "ipv6 ospf hello-interval 5":
            print("% Invalid input detected")
            sys.exit(8)
        if command in {"ipv6 router ospf 201", "router ospfv3 203"}:
            state = "ROSETTA-C8000V(config-rtr)#" if command.startswith("ipv6") else "ROSETTA-C8000V(config-router)#"
        elif command == "address-family ipv6 unicast":
            state = "ROSETTA-C8000V(config-router-af)#"
        elif command == "exit-address-family":
            state = "ROSETTA-C8000V(config-router)#"
        elif command.startswith("interface "):
            state = "ROSETTA-C8000V(config-if)#"
        elif command == "exit":
            state = "ROSETTA-C8000V(config)#"
        else:
            # Interface and router children retain their current prompt.
            pass
"""


def artifact(lines=EXPECTED):
    return (
        "\n".join(
            [INPUT, *COMMANDS, BASELINE, OUTPUT, *[f"{block}\t{line}" for block, line in lines]]
        )
        + "\n"
    )


@pytest.mark.parametrize(
    "scenario",
    [
        "success",
        "rejected",
        "unexpected-child",
        "wrong-parent",
        "settling",
        "disjoint",
        "banner",
        "after-end",
    ],
)
def test_fake_serial_console_projection(tmp_path, scenario):
    if not shutil.which("expect"):
        pytest.skip("requires Tcl Expect")
    emulator = tmp_path / "qemu-system-x86_64"
    emulator.write_text(CONSOLE, encoding="utf-8")
    emulator.chmod(0o700)
    capture = tmp_path / "readback.txt"
    trace = tmp_path / "console.txt"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "OSPFV3_CASE": scenario,
            "ROSETTA_C8000V_SETTLE": "0",
            "OSPFV3_TRACE": str(trace),
            "OSPFV3_LINES": json.dumps([line for _, line in EXPECTED]),
            "ROSETTA_C8000V_READBACK": "ospfv3",
        },
        capture_output=True,
        text=True,
        timeout=8,
    )
    status_path = tmp_path / "c8000v-ospfv3-status.txt"
    assert status_path.exists(), (
        result.stderr + result.stdout + (trace.read_text() if trace.exists() else "")
    )
    status = status_path.read_bytes()
    verify_status(status)
    assert "NEVER-EXPORT" not in result.stdout + result.stderr
    masks = [
        line.split()[-1] for line in result.stderr.splitlines() if "OSPFv3 scoped matches " in line
    ]
    full = "1" * len(COMMANDS)

    def missing(command):
        i = COMMANDS.index(command)
        return full[:i] + "0" + full[i + 1 :]

    if scenario in {"settling", "disjoint"}:
        assert masks == [
            missing("ipv6 ospf cost 35"),
            full if scenario == "settling" else missing("ospfv3 203 priority 0"),
        ]
    elif scenario == "success":
        assert masks == [full]
    if scenario in {"success", "settling"}:
        assert result.returncode == 0, result.stderr
        assert status == b"complete\n"
        assert verify(capture.read_bytes()) == "\n".join(line for _, line in EXPECTED) + "\n"
    elif scenario == "rejected":
        assert result.returncode == 1
        assert status == b"rejected 8 invalid-input\n"
        assert not capture.exists()
    else:
        assert result.returncode == 1
        assert status.startswith(b"readback-mismatch ")
        assert not capture.exists()


def test_replay_requires_parent_attachment_and_order():
    good = artifact().encode()
    assert len(verify(good).splitlines()) == len(EXPECTED)
    wrong_parent = list(EXPECTED)
    wrong_parent[2] = ("interface-classic", wrong_parent[2][1])
    with pytest.raises(ConfigError):
        verify(artifact(wrong_parent).encode())
    with pytest.raises(ConfigError):
        verify(artifact(EXPECTED[::-1]).encode())
    with pytest.raises(ConfigError):
        verify(good + b"raw NEVER-EXPORT\n")


@pytest.mark.parametrize(
    ("raw", "valid"),
    [
        (b"complete\n", True),
        (b"rejected 7 invalid-input\n", True),
        (b"readback-mismatch incomplete-target-block\n", True),
        (b"complete\nextra\n", False),
        (b"complete\r\n", False),
        (b" complete\n", False),
        (b"rejected 99 invalid-input\n", False),
        (b"readback-mismatch raw-command\n", False),
    ],
)
def test_status_categories_are_fixed(raw, valid):
    if valid:
        assert verify_status(raw)
    else:
        with pytest.raises(ConfigError):
            verify_status(raw)


def test_replay_accepts_native_order_and_ipv6_case():
    by_parent = {}
    for block, line in EXPECTED:
        by_parent.setdefault(block, []).append(line)
    native_order = (
        "global",
        "interface-classic",
        "interface-modern",
        "router-classic",
        "router-modern",
    )
    rows = [
        (parent, line.replace("db8", "DB8"))
        for parent in native_order
        for line in by_parent[parent]
    ]
    assert verify(artifact(rows).encode()) == "".join(f"{line}\n" for _, line in rows)


EVIDENCE = ROOT / "fixtures/captures/iosxe/c8000v-ospfv3"


def test_initial_readback_was_incomplete_despite_all_prompts():
    import hashlib

    result = json.loads((EVIDENCE / "trial-1.json").read_text())
    assert result["platform"] == "iosxe"
    assert result["release"] == "17.18.5"
    assert result["console_steps"] == result["confirmed_step_count"] == 31
    assert result["candidate_lines"] == len(COMMANDS) == 27
    assert result["resources"] == {
        "network": "none",
        "cpus": 1,
        "container_memory_gib": 6,
        "host_mounts": False,
    }
    assert (
        verify_status((result["status"] + "\n").encode())
        == "readback-mismatch incomplete-target-block"
    )
    assert result["evidence"] == "local-incomplete"
    assert not any(
        result[k]
        for k in ("readback_verified", "peer_tested", "forwarding_tested", "persistence_tested")
    )
    assert "readback_sha256" not in result
    candidate = result["candidate"]
    assert candidate == "lab/c8000v/ospfv3.cfg"
    assert (
        hashlib.sha256((ROOT / candidate).read_bytes()).hexdigest()
        == result["input_sha256"][candidate]
    )
    assert (ROOT / candidate).read_text().splitlines() == COMMANDS


def test_second_trial_complete_scoped_readback_and_provenance():
    import hashlib
    from datetime import datetime

    first, retry = [
        json.loads((EVIDENCE / f"trial-{number}.json").read_text()) for number in (1, 2)
    ]
    for key in (
        "platform",
        "release",
        "image",
        "image_sha512",
        "resources",
        "emulator",
        "candidate",
    ):
        assert retry[key] == first[key]
    assert (
        datetime.fromisoformat(first["finished_utc"])
        < datetime.fromisoformat(retry["started_utc"])
        < datetime.fromisoformat(retry["finished_utc"])
    )
    assert set(retry["input_sha256"]) == set(first["input_sha256"])
    for name, digest in retry["input_sha256"].items():
        # The shared dispatcher gained an AAA branch after this trial.
        # Pin the actual dispatcher in Open-NV/rosetta at 56e61bc, without
        # rewriting the capture to claim a later version ran in the guest.
        if name == "lab/c8000v/run-c8000v.exp":
            assert digest == "9f58209c13f9cefcdc998c37351218a5a7f44e7054b76b2326b094165e9ab62b"
        else:
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest
    assert retry["scoped_matches"] == ["1" * len(COMMANDS)]
    assert retry["candidate_lines"] == len(COMMANDS) == 27
    assert retry["console_steps"] == retry["confirmed_step_count"] == 31
    assert verify_status((retry["status"] + "\n").encode()) == "complete"
    assert retry["evidence"] == "local-readback" and retry["readback_verified"] is True
    assert not any(retry[k] for k in ("peer_tested", "forwarding_tested", "persistence_tested"))
    raw = (EVIDENCE / "readback.txt").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == retry["readback_sha256"]
    native = verify(raw)
    assert len(native.splitlines()) == len(COMMANDS)
    for cmd in (" ipv6 ospf priority 0", " ospfv3 203 priority 0"):
        assert native.splitlines().count(cmd) == 1
