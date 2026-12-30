"""Offline simulation of the isolated C8000V EVC phase and its saved reports."""

import hashlib
import os
import subprocess
from pathlib import Path

import pytest

from lab.c8000v import evc_report, replay_evc
from opennv_rosetta import ROOT, parse

REPO = Path(__file__).resolve().parents[2]
PLAN = REPO / "lab/c8000v/evc.psv"

STUB = r"""#!/usr/bin/env python3
import os

scenario = os.environ["SCENARIO"]
rows = [line.rstrip("\n").split("|") for line in open(os.environ["PLAN"])]
shown = {}
parent = "-"
state = "Router#"
reads = 0

def prompt(value):
    print(value, end="", flush=True)
    return input()

assert prompt("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert prompt("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert prompt("Press RETURN to get started!") == ""
assert prompt("Router>") == "enable"

def config_lines():
    output = ["hostname ROSETTA-C8000V"]
    if scenario == "baseline":
        output += ["ethernet evc evc1"]
    for row in rows:
        key, parent_id, kind, command, alias = row
        if key not in shown or key == "no-ip":
            continue
        p = parent_id
        while p != "-" and p != "interface":
            p = next(r[1] for r in rows if r[0] == p)
        if p == "interface":
            continue
        depth = 0
        p = parent_id
        while p != "-":
            depth += 1
            p = next(r[1] for r in rows if r[0] == p)
        output.append(" " * depth + (alias or command))
    output += ["interface GigabitEthernet1", " no ip address", " negotiation auto",
               " no mop enabled", " no mop sysid"]
    for row in rows:
        key, parent_id, kind, command, alias = row
        if key not in shown or key == "no-ip":
            continue
        p = parent_id
        while p != "-" and p != "interface":
            p = next(r[1] for r in rows if r[0] == p)
        if p != "interface":
            continue
        depth = 0
        p = parent_id
        while p != "-":
            depth += 1
            p = next(r[1] for r in rows if r[0] == p)
        output.append(" " * depth + (alias or command))
    output += ["interface GigabitEthernet2", " no ip address"]
    if scenario == "unsafe-ip":
        output.insert(3, " ip address 192.0.2.20 255.255.255.0")
    if scenario == "unsafe-service":
        output.insert(6, " service instance 333 ethernet other")
    if scenario == "unstable" and reads >= 3:
        output = [line for line in output if line != "  bridge-domain 1"]
    output.append("end")
    return output

while True:
    command = prompt(state)
    if command == "configure terminal":
        assert state.endswith("#") and "(" not in state
        state = state[:-1] + "(config)#"
    elif command == "hostname ROSETTA-C8000V":
        state = "ROSETTA-C8000V(config)#"
    elif command == "end":
        state = "ROSETTA-C8000V#"
        parent = "-"
    elif command == "terminal length 0" or command == "terminal width 200":
        state = "ROSETTA-C8000V#"
    elif command == "show running-config":
        reads += 1
        print("Current configuration : 4096 bytes")
        for line in config_lines(): print(line)
    else:
        match = next((r for r in rows if parent == r[1] and command == r[3]), None)
        assert match, (parent, command)
        key, _, kind, _, alias = match
        reject = ((key == "evc" and scenario == "reject-evc") or
                  (key == "police" and scenario == "reject-police") or
                  (key == "service-instance" and scenario == "reject-service"))
        if key == "service-instance" and "evc" not in shown:
            reject = True
        if reject:
            print("% Invalid input detected at '^' marker.")
            continue
        if key != "interface":
            shown[key] = True
        if kind == "mode" and not (key == "evc" and scenario == "no-evc-submode"):
            parent = key
            modes = {"evc":"evc", "class":"cmap", "policy":"pmap",
                     "policy-class":"pmap-c", "interface":"if", "service-instance":"if-srv","police":"pmap-c-police"}
            state = "ROSETTA-C8000V(config-" + modes[key] + ")#"
        elif key == "police" and scenario == "police-submode":
            state = "ROSETTA-C8000V(config-pmap-c-police)#"
"""


def run_console(tmp_path, scenario, phase="evc"):
    mock = tmp_path / "qemu-system-x86_64"
    mock.write_text(STUB)
    mock.chmod(0o700)
    target = tmp_path / "evc.psv"
    result = subprocess.run(
        ["expect", "-f", REPO / "lab/c8000v/run-c8000v.exp", "dummy.qcow2", target],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "SCENARIO": scenario,
            "PLAN": str(PLAN.with_name(phase + ".psv")),
            "ROSETTA_C8000V_READBACK": phase,
            "ROSETTA_C8000V_SETTLE": "0",
        },
        capture_output=True,
        text=True,
        timeout=8,
    )
    assert "192.0.2.20" not in result.stdout + result.stderr
    return result, target


def test_plan_is_pinned_in_replay_and_container():
    assert hashlib.sha256(PLAN.read_bytes()).hexdigest() == replay_evc.PLAN_SHA256
    assert replay_evc.PLAN_SHA256 in (REPO / "lab/c8000v/run-container.sh").read_text()
    assert "c8000v-$readback_mode.psv" in (REPO / "lab/c8000v/run.sh").read_text()
    assert replay_evc.EXPLICIT_SHA256 in (REPO / "lab/c8000v/run-container.sh").read_text()


def test_acceptance_projection_and_selected_candidate_round_trip(tmp_path):
    result, capture = run_console(tmp_path, "ok")
    assert result.returncode == 0, result.stderr
    rows = replay_evc.replay(capture)
    assert rows["no-ip"]["grade"] == "baseline-default"
    assert all(row["grade"] in {"readback", "baseline-default"} for row in rows.values())
    selected = evc_report.selected(capture)
    assert "police 3000" in selected
    assert "\n match cos 2\n" in selected
    assert "\n class WAN-VOICE\n" in selected
    assert "\n service instance 333 ethernet evc1\n" in selected
    model = parse("iosxe", selected)
    assert model[ROOT]["ethernet-services"]["evc"] == ["evc1"]
    assert model[ROOT]["qos"]["qos-policy-map"][0]["qos-policy-class"][0]["qos-action"][0] == {
        "kind": "police",
        "rate": "3000",
        "unit": "bps",
    }


def test_police_leaf_accepts_exact_nested_mode_prompt(tmp_path):
    result, capture = run_console(tmp_path, "police-submode")
    assert result.returncode == 0, result.stderr
    assert replay_evc.replay(capture)["police"]["grade"] == "readback"


@pytest.mark.parametrize(
    "scenario, expected",
    [
        ("reject-evc", "rejected"),
        ("reject-police", "rejected"),
        ("reject-service", "rejected"),
    ],
)
def test_rejected_modes_are_recorded_without_descending(tmp_path, scenario, expected):
    result, capture = run_console(tmp_path, scenario)
    assert result.returncode == 0, result.stderr
    rows = replay_evc.replay(capture)
    assert expected in {row["grade"] for row in rows.values()}
    if scenario == "reject-service":
        assert all(
            rows[key]["grade"] == "skipped"
            for key in ("encapsulation", "rewrite", "bridge-domain", "service-policy")
        )


@pytest.mark.parametrize("scenario", ["unsafe-ip", "unsafe-service", "baseline"])
def test_preexisting_port_or_evc_state_fails_closed(tmp_path, scenario):
    result, capture = run_console(tmp_path, scenario)
    assert result.returncode != 0
    assert not capture.exists()


def test_unstable_readback_is_not_promoted(tmp_path):
    result, capture = run_console(tmp_path, "unstable")
    assert result.returncode == 0, result.stderr
    assert replay_evc.replay(capture)["bridge-domain"]["grade"] == "unstable"
    assert "bridge-domain 1" not in evc_report.selected(capture)


def test_corrupt_capture_is_rejected(tmp_path):
    _, capture = run_console(tmp_path, "ok")
    original = capture.read_bytes()
    for bad in (
        original + b"\n",
        original[:-1],
        original.replace(b"evc|", b"bad|", 1),
        original.replace(
            b"policy|accepted|absent|present|present", b"policy|accepted|absent|absent|absent"
        ),
    ):
        capture.write_bytes(bad)
        with pytest.raises(ValueError):
            replay_evc.replay(capture)


def test_evc_global_command_may_retain_global_prompt_without_sending_children(tmp_path):
    result, capture = run_console(tmp_path, "no-evc-submode")
    assert result.returncode == 0, result.stderr
    assert replay_evc.replay(capture)["evc"]["grade"] == "readback"


@pytest.mark.parametrize("scenario", ["ok", "reject-police"])
def test_explicit_nested_policer_selection_and_rejection(scenario, tmp_path):
    phase = "evc-explicit"
    result, path = run_console(tmp_path, scenario, phase)
    assert result.returncode == 0, result.stderr
    rows = replay_evc.replay(path, phase)
    assert rows["match-cos"] == {"grade": "alternate", "observed": "match cos  2"}
    assert rows["police"]["grade"] == ("readback" if scenario == "ok" else "rejected")
    assert {rows[key]["grade"] for key in ("conform", "exceed")} == (
        {"readback"} if scenario == "ok" else {"skipped"}
    )
    subset = evc_report.selected(path, phase)
    assert (
        "  police cir 1000000 bc 32000\n   conform-action transmit\n   exceed-action drop\n"
        in subset
    ) == (scenario == "ok")
    with pytest.raises(ValueError):
        replay_evc.replay(path)
