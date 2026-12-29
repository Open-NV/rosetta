"""Offline tests for autonomous IOS XE BGP tuning observations."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from lab.c8000v import replay_tuning
from opennv_rosetta import ConfigError

ROOT = Path(__file__).parents[2]
RUNNER = ROOT / "lab/c8000v/run-c8000v.exp"


def artifact(commands=None, readbacks=None):
    commands = commands or ["accepted"] * len(replay_tuning.EXPECTED)
    readbacks = readbacks or ["matched"] * len(replay_tuning.EXPECTED)
    lines = [replay_tuning.HEADER, *replay_tuning.EXPECTED, replay_tuning.COMMAND_RESULTS]
    lines.extend(f"command {index} {value}" for index, value in enumerate(commands, 1))
    lines.append(replay_tuning.READBACK_RESULTS)
    lines.extend(f"readback {index} {value}" for index, value in enumerate(readbacks, 1))
    return ("\n".join(lines) + "\n").encode("ascii")


def test_replay_preserves_command_and_readback_outcomes_independently():
    commands = ["accepted"] * len(replay_tuning.EXPECTED)
    commands[2] = "rejected-invalid-input"
    readbacks = ["matched"] * len(replay_tuning.EXPECTED)
    readbacks[2] = "not-present"
    assert replay_tuning.verify_status(b"complete\n") == "complete"
    assert replay_tuning.verify(artifact(commands, readbacks)) == {
        "commands": commands,
        "readbacks": readbacks,
    }


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"complete",
        b"complete\ncomplete\n",
        b"raw console output\n",
    ],
)
def test_replay_rejects_nonfixed_status(raw):
    with pytest.raises(ConfigError):
        replay_tuning.verify_status(raw)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda lines: lines.__setitem__(1, "router bgp 64513"),
        lambda lines: lines.__setitem__(10, "command 1 accepted extra"),
        lambda lines: lines.__setitem__(11, "command 2 raw-console-secret"),
        lambda lines: lines.__setitem__(20, "readback 2 canonical-secret"),
        lambda lines: lines.append("neighbor 192.0.2.11 password secret"),
    ],
)
def test_replay_rejects_changed_or_unsanitized_capture(mutate):
    lines = artifact().decode("ascii").splitlines()
    mutate(lines)
    raw = ("\n".join(lines) + "\n").encode("ascii")
    with pytest.raises(ConfigError):
        replay_tuning.verify(raw)


CONSOLE = r"""#!/usr/bin/env python3
import os
import sys

case = os.environ["TUNING_CASE"]
candidate = [
    "router bgp 64512",
    "bgp router-id 192.0.2.201",
    "timers bgp 30 90 45",
    "bgp graceful-restart",
    "bgp graceful-restart restart-time 130",
    "bgp graceful-restart stalepath-time 350",
    "neighbor 192.0.2.11 remote-as 64513",
    "neighbor 192.0.2.11 timers 15 45",
]
if os.environ.get("ROSETTA_C8000V_READBACK") in {"limits", "limitdefaults"}:
    candidate = os.environ["LIMITS_PLAN"].splitlines()
accepted = []
index = 0
show_count = 0
def prompt(value):
    print(value, end="", flush=True)
    return input()

print("Cisco IOS XE Software, Version synthetic")
assert prompt("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert prompt("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert prompt("Press RETURN to get started!") == ""
assert prompt("Router>") == "enable"
state = "Router#"
while True:
    print(state, end="", flush=True)
    command = input()
    if command == "configure terminal":
        state = "Router(config)#" if state == "Router#" else "ROSETTA-C8000V(config)#"
    elif command == "hostname ROSETTA-C8000V":
        state = "ROSETTA-C8000V(config)#"
    elif command == "end":
        state = "ROSETTA-C8000V#"
    elif command == "terminal length 0":
        state = "ROSETTA-C8000V#" if state == "ROSETTA-C8000V#" else state
    elif command == "show running-config":
        show_count += 1
        print("Building configuration...")
        print("Current configuration : 900 bytes")
        print("hostname ROSETTA-C8000V")
        print("!")
        if case == "preexisting" and show_count == 1:
            print("router bgp 64500")
            print(" neighbor 192.0.2.99 remote-as 64500")
        elif show_count > 1:
            for line in accepted:
                if case == "delayed-neighbors" and show_count == 2 and line.startswith("neighbor "):
                    continue
                if os.environ.get("ROSETTA_C8000V_READBACK") == "limitdefaults" and "maximum-prefix" in line:
                    if case == "omitted-default" and "192.0.2.21" in line:
                        continue
                    if case == "canonical-defaults" and ("192.0.2.21" in line or "192.0.2.23" in line):
                        print(" " + line.replace(" 75 ", " "))
                        continue
                    if case in ("conflict-default", "repeat-default") and "192.0.2.19" in line:
                        print(" " + line)
                        print(" neighbor 192.0.2.19 maximum-prefix 180" if case == "conflict-default" else " " + line)
                        continue
                    if case == "canonical-defaults" and "192.0.2.19" in line:
                        print(" neighbor 192.0.2.19 maximum-prefix 180")
                        continue
                    if case == "canonical-defaults" and "192.0.2.20" in line:
                        print(" neighbor 192.0.2.20 maximum-prefix 180 75")
                        continue
                    if case == "unsafe-default" and "192.0.2.21" in line:
                        print(" neighbor 192.0.2.21 maximum-prefix 190 70 warning-only")
                        continue
                if case == "submode" and " maximum-prefix " in line:
                    print(" address-family ipv4")
                if case == "omitted" and " maximum-prefix 110 " in line:
                    continue
                if case == "duplicate" and " maximum-prefix 110 " in line:
                    print(" " + line)
                if case == "default-difference" and line == "bgp graceful-restart":
                    continue
                print(line if line == "router bgp 64512" else " " + line)
            if case == "secret":
                print(" neighbor 192.0.2.11 password PRIVATE-CANARY")
        print("!")
        print("end")
        state = "ROSETTA-C8000V#"
    elif command == "" and show_count == 2 and os.environ.get("ROSETTA_C8000V_READBACK") == "limitdefaults":
        if case == "pending-log":
            print("*Dec 29 12:30:00.123: %SYS-5-CONFIG_I: PRIVATE-CANARY")
        if case == "wrong-prompt":
            state = "ROSETTA-C8000V(config)#"
        if case == "unexpected-line":
            print("router bgp 64512")
        if case == "login":
            state = "Username:"
    elif command == "router bgp 64512":
        index += 1
        if case == "wrong-context":
            continue
        if case == "reject-timer" and index == 3:
            print("% Invalid input detected")
        else:
            accepted.append(command)
            state = "ROSETTA-C8000V(config-router)#"
    elif command in candidate:
        index += 1
        if (case == "reject-timer" and index == 3) or (case == "reject-discard" and "discard-extra" in command):
            print("% Invalid input detected")
        else:
            accepted.append(command)
    else:
        raise AssertionError("unexpected synthetic command")
"""


@pytest.mark.parametrize("scenario", ["success", "reject-timer", "default-difference", "secret"])
def test_expect_runner_keeps_per_command_acceptance_and_readback(tmp_path, scenario):
    if not shutil.which("expect"):
        pytest.skip("requires Tcl Expect")
    emulator = tmp_path / "qemu-system-x86_64"
    emulator.write_text(CONSOLE, encoding="utf-8")
    emulator.chmod(0o700)
    capture = tmp_path / "readback.txt"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "ROSETTA_C8000V_READBACK": "tuning",
            "ROSETTA_C8000V_SETTLE": "0",
            "TUNING_CASE": scenario,
        },
        capture_output=True,
        text=True,
        timeout=10,
    )
    status_path = tmp_path / "c8000v-tuning-status.txt"
    assert status_path.exists(), result.stderr + result.stdout
    assert replay_tuning.verify_status(status_path.read_bytes()) == "complete"
    assert result.returncode == 0, result.stderr + result.stdout
    evidence = replay_tuning.verify(capture.read_bytes())
    assert "PRIVATE-CANARY" not in capture.read_text(encoding="ascii")
    if scenario == "reject-timer":
        assert evidence["commands"][2] == "rejected-invalid-input"
        assert evidence["readbacks"][2] == "not-present"
    elif scenario == "default-difference":
        assert evidence["commands"][3] == "accepted"
        assert evidence["readbacks"][3] == "not-present"
    else:
        assert evidence["commands"] == ["accepted"] * len(replay_tuning.EXPECTED)


def test_expect_runner_refuses_a_preexisting_process(tmp_path):
    if not shutil.which("expect"):
        pytest.skip("requires Tcl Expect")
    emulator = tmp_path / "qemu-system-x86_64"
    emulator.write_text(CONSOLE, encoding="utf-8")
    emulator.chmod(0o700)
    capture = tmp_path / "readback.txt"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "ROSETTA_C8000V_READBACK": "tuning",
            "ROSETTA_C8000V_SETTLE": "0",
            "TUNING_CASE": "preexisting",
        },
        capture_output=True,
        text=True,
        timeout=10,
    )
    status_path = tmp_path / "c8000v-tuning-status.txt"
    assert result.returncode != 0
    assert status_path.read_text(encoding="ascii") == "preexisting-bgp\n"
    assert not capture.exists()


def test_17185_tuning_capture_and_independent_candidate():
    import json
    from datetime import datetime
    from hashlib import sha256

    from opennv_rosetta import check_device

    root = Path(__file__).resolve().parents[2]
    out = root / "fixtures/captures/iosxe/c8000v-tuning"
    assert {p.name for p in out.iterdir()} == {"trial-1.json", "readback.txt"}
    trial = json.loads((out / "trial-1.json").read_bytes())
    previous = json.loads((out.parent / "c8000v-bgp/trial-2.json").read_bytes())
    for field in (
        "platform",
        "release",
        "image",
        "image_sha512",
        "source",
        "emulator",
        "resources",
    ):
        assert trial[field] == previous[field]
    assert trial["release"] == "17.18.5"
    assert datetime.fromisoformat(trial["started_utc"]) < datetime.fromisoformat(
        trial["finished_utc"]
    )
    assert trial["status"] == "complete" and trial["evidence"] == "local-readback"
    assert trial["readback_verified"] is True
    assert not any(
        trial[k]
        for k in ("peer_tested", "forwarding_tested", "persistence_tested", "restart_tested")
    )
    assert set(trial["runner_sha256"]) == {
        "lab/c8000v/" + name
        for name in (
            "run.sh",
            "run-container.sh",
            "Dockerfile",
            "run-c8000v.exp",
            "run-c8000v-tuning.exp",
            "run-c8000v-full-readback.exp",
            "bgp-tuning.cfg",
            "replay_tuning.py",
        )
    }
    # At 07545e4 these files only handled the original BGP tuning trial.
    historical = {
        "lab/c8000v/run.sh": "186520757eda10465205841a48b77c779de79e3e2fbccc2af24a0a149e4f5a73",
        "lab/c8000v/run-container.sh": "fd335459ef76e590c5494a0bf71a16f12a692e608912a5b22efd899282f9c09f",
        "lab/c8000v/Dockerfile": "ca7f0e81a7a448b9b7dfb3798da3c8b9c1b6464a96a67721bbe66c4ca1148846",
        "lab/c8000v/run-c8000v.exp": "56dbcae06273b941cb6fd824cba40a8bcd0f16e80d50b9808baf8c2b616630b3",
        "lab/c8000v/run-c8000v-tuning.exp": "e16d6d47a26a8f921c9f7a1256b1abd136cdf89af40af9f05207163152bf4778",
        "lab/c8000v/replay_tuning.py": "51527cd910344a623b7f859f8c804457e317a8561922db63a9f4563af03284b7",
    }
    for path, digest in trial["runner_sha256"].items():
        if path in historical:
            assert digest == historical[path]
        else:
            assert sha256((root / path).read_bytes()).hexdigest() == digest
    raw = (out / "readback.txt").read_bytes()
    assert sha256(raw).hexdigest() == trial["readback_sha256"]
    results = replay_tuning.verify(raw)
    assert results["commands"] == trial["command_results"] == ["accepted"] * 8
    assert results["readbacks"] == trial["readback_results"] == ["matched"] * 8
    assert trial["candidate"] == "lab/c8000v/bgp-tuning.cfg"
    cases = json.loads((root / "fixtures/research/iosxe.json").read_bytes())
    original = next(r for r in cases if r["id"] == trial["research_id"])["native"]
    assert original == (root / trial["candidate"]).read_text()
    assert original.splitlines() == replay_tuning.EXPECTED and trial["candidate_lines"] == 8
    offline = check_device("iosxe", original).candidate
    assert (
        offline.round_trip
        and "bgp-global-session-timers-and-restart-review-required" in offline.issues
    )


@pytest.mark.parametrize(
    "scenario",
    [
        "success",
        "wrong-context",
        "preexisting",
        "reject-discard",
        "secret",
        "duplicate",
        "omitted",
        "submode",
    ],
)
def test_prefix_limit_runner_confirms_context_and_counts_global_commands(tmp_path, scenario):
    if not shutil.which("expect"):
        pytest.skip("requires Tcl Expect")
    emulator = tmp_path / "qemu-system-x86_64"
    emulator.write_text(CONSOLE, encoding="utf-8")
    emulator.chmod(0o700)
    capture = tmp_path / "readback.txt"
    candidate = replay_tuning.LIMITS_EXPECTED
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "ROSETTA_C8000V_READBACK": "limits",
            "ROSETTA_C8000V_SETTLE": "0",
            "LIMITS_PLAN": "\n".join(s.strip() for s in candidate),
            "TUNING_CASE": scenario,
        },
        capture_output=True,
        text=True,
        timeout=12,
    )
    status = (tmp_path / "c8000v-limits-status.txt").read_text().strip()
    if scenario in {"wrong-context", "preexisting"}:
        assert result.returncode != 0 and not capture.exists()
        assert status == (
            "preexisting-bgp" if scenario == "preexisting" else "unconfirmed-bgp-context"
        )
        return
    assert status == "complete" and result.returncode == 0, result.stderr
    artifact_bytes = capture.read_bytes()
    evidence = replay_tuning.verify(artifact_bytes, mode="limits")
    assert b"PRIVATE-CANARY" not in artifact_bytes
    for i, line in enumerate(candidate):
        rejected = scenario == "reject-discard" and "discard-extra" in line
        assert evidence["commands"][i] == ("rejected-invalid-input" if rejected else "accepted")
        missing = (
            rejected or (scenario == "omitted" and i == 5) or (scenario == "submode" and i >= 3)
        )
        expected = (
            "not-present"
            if missing
            else "duplicate"
            if scenario == "duplicate" and i == 5
            else "matched"
        )
        assert evidence["readbacks"][i] == expected
    for bad in (
        artifact_bytes.replace(b"command 1 accepted", b"command 1 rejected-invalid-input"),
        artifact_bytes + b"extra\n",
    ):
        with pytest.raises(ConfigError):
            replay_tuning.verify(bad, mode="limits")


@pytest.mark.parametrize(
    "scenario",
    [
        "success",
        "canonical-defaults",
        "delayed-neighbors",
        "pending-log",
        "wrong-prompt",
        "unexpected-line",
        "login",
        "omitted-default",
        "conflict-default",
        "repeat-default",
        "unsafe-default",
    ],
)
def test_prefix_limitdefaults_classifies_only_exact_scoped_canonical_lines(tmp_path, scenario):
    if not shutil.which("expect"):
        pytest.skip("requires Tcl Expect")
    emulator = tmp_path / "qemu-system-x86_64"
    emulator.write_text(CONSOLE, encoding="utf-8")
    emulator.chmod(0o700)
    capture = tmp_path / "readback.txt"
    candidate = replay_tuning.LIMITDEFAULTS_EXPECTED
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "ROSETTA_C8000V_READBACK": "limitdefaults",
            "ROSETTA_C8000V_SETTLE": "0",
            "LIMITS_PLAN": "\n".join(s.strip() for s in candidate),
            "TUNING_CASE": scenario,
        },
        capture_output=True,
        text=True,
        timeout=12,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    status = (tmp_path / "c8000v-limitdefaults-status.txt").read_text().strip()
    assert status == "complete"
    artifact_bytes = capture.read_bytes()
    evidence = replay_tuning.verify(artifact_bytes, mode="limitdefaults")
    initial_bytes = (tmp_path / "c8000v-limitdefaults-initial.txt").read_bytes()
    initial = replay_tuning.verify(initial_bytes, mode="limitdefaults")
    assert b"PRIVATE-CANARY" not in initial_bytes
    assert initial["commands"] == evidence["commands"]
    assert "PRIVATE-CANARY" not in result.stdout + result.stderr
    if scenario in {"wrong-prompt", "unexpected-line", "login"}:
        assert result.stderr.count("post result") == 1
        assert "no second query" in result.stderr
        assert set(evidence["readbacks"]) == {"unavailable"}
        assert "unavailable" not in initial["readbacks"]
        return
    if scenario == "delayed-neighbors":
        assert initial["readbacks"] == ["matched"] * 2 + ["not-present"] * 10
        assert "not-present" not in evidence["readbacks"]
    else:
        assert initial == evidence
    assert result.stderr.count("post result") == (1 if scenario == "unsafe-default" else 2)
    assert b"PRIVATE-CANARY" not in artifact_bytes
    if scenario in {"conflict-default", "repeat-default"}:
        assert evidence["readbacks"][3] == "duplicate"
        return
    if scenario == "unsafe-default":
        assert set(evidence["readbacks"]) == {"unavailable"}
        return
    assert evidence["readbacks"][3] == (
        "implicit-default" if scenario == "canonical-defaults" else "explicit-default"
    )
    assert evidence["readbacks"][5] == (
        "explicit-default" if scenario == "canonical-defaults" else "implicit-default"
    )
    compound = "implicit-default" if scenario == "canonical-defaults" else "explicit-default"
    assert evidence["readbacks"][7] == (
        "not-present" if scenario == "omitted-default" else compound
    )
    assert evidence["readbacks"][9] == "alternate-threshold"
    assert evidence["readbacks"][11] == compound
    for source, invalid in [
        (b"readback 1 matched", b"readback 1 explicit-default"),
        (b"readback 10 alternate-threshold", b"readback 10 implicit-default"),
        (b"readback 12 " + compound.encode(), b"readback 12 matched"),
    ]:
        assert source in artifact_bytes
        with pytest.raises(ConfigError):
            replay_tuning.verify(artifact_bytes.replace(source, invalid), mode="limitdefaults")
