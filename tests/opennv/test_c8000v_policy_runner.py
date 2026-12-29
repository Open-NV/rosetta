"""Offline guardrails for the opt-in C8000V policy readback path."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from lab.c8000v import replay_policy

ROOT = Path(__file__).parents[2]
RUNNER = ROOT / "lab/c8000v/run-c8000v.exp"
POLICY = ROOT / "lab/c8000v/policy.cfg"

CONSOLE = r"""#!/usr/bin/env python3
import os
from pathlib import Path

scenario = os.environ["POLICY_SCENARIO"]
commands = [line.strip() for line in Path(os.environ["POLICY_FILE"]).read_text().splitlines() if line.strip()]
assert len(commands) == 18

def ask(prompt):
    print(prompt, end="", flush=True)
    return input()

print("Cisco IOS XE Software, Version synthetic")
assert ask("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert ask("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert ask("Press RETURN to get started!") == ""
assert ask("Router>") == "enable"
assert ask("Router#") == "configure terminal"
state = "Router(config)#"
accepted = []
show = 0
failed = False
while True:
    command = ask(state)
    if command == "configure terminal":
        state = "ROSETTA-C8000V(config)#"
    elif command == "hostname ROSETTA-C8000V":
        state = "ROSETTA-C8000V(config)#"
    elif command in ("end", "terminal length 0"):
        state = "ROSETTA-C8000V#"
    elif command == "show running-config":
        show += 1
        print("Building configuration...")
        print("Current configuration : 1200 bytes")
        print("hostname ROSETTA-C8000V")
        if scenario in {"noisy-banner", "banner-injection"}:
            print("banner motd #")
            print("ip prefix-list LAB-V4 seq 10 permit 198.51.100.0/24 ge 26 le 30")
            print("route-map LAB-IN permit 10")
            print("#")
        print("!")
        if show == 1 and scenario == "preexisting":
            print(commands[0])
        elif show > 1:
            selected = list(accepted)
            if scenario in {"success", "noisy-banner", "banner-injection"}:
                selected[2] = selected[2].replace("db8", "DB8")
                selected[3] = selected[3].replace("db8", "DB8")
            if scenario == "swapped-subcommands":
                i, j = selected.index(" match ip address prefix-list LAB-V4"), selected.index(" match ipv6 address prefix-list LAB-V6")
                selected[i], selected[j] = selected[j], selected[i]
            if scenario == "duplicate":
                selected.append("ip community-list 20 permit 425984001")
            route = False
            for line in selected:
                if line.startswith("route-map "):
                    route = True
                    print(line)
                elif line.startswith(("ip prefix-list ", "ipv6 prefix-list ", "ip as-path access-list ", "ip community-list ", "ip large-community-list ")):
                    route = False
                    print(line)
                elif route and line.lstrip().startswith(("match ", "set ")):
                    print(" " + line.strip())
            if scenario == "extra-scoped":
                print("ip prefix-list LAB-V4 seq 99 permit 192.0.2.0/24")
        print("!")
        print("end")
        state = "ROSETTA-C8000V#"
    elif command in [row.strip() for row in commands]:
        if failed:
            raise AssertionError("command sent after policy failure: " + command)
        index = [row.strip() for row in commands].index(command)
        if scenario == "reject-command" and index == 10:
            failed = True
            print("% Invalid input detected")
            continue
        accepted.append(commands[index])
        if scenario == "wrong-submode" and command == "route-map LAB-IN permit 10":
            state = "ROSETTA-C8000V(config)#"
        elif command.startswith("route-map "):
            state = "ROSETTA-C8000V(config-route-map)#"
        elif command.startswith(("match ", "set ")):
            assert state == "ROSETTA-C8000V(config-route-map)#", "route-map child used wrong prompt"
        else:
            assert state == "ROSETTA-C8000V(config)#", "global policy command used wrong prompt"
    else:
        raise AssertionError("unexpected command: " + command)
"""


def run_console(tmp_path: Path, scenario: str, mode="policy"):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(CONSOLE, encoding="ascii")
    fake.chmod(0o700)
    capture = tmp_path / "readback.txt"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "ROSETTA_C8000V_READBACK": mode,
            "ROSETTA_C8000V_SETTLE": "0",
            "POLICY_SCENARIO": scenario,
            "POLICY_FILE": str(POLICY.with_name(mode + ".cfg")),
        },
        capture_output=True,
        text=True,
        timeout=12,
    )
    return result, capture


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
@pytest.mark.parametrize(
    "scenario",
    [
        "success",
        "noisy-banner",
        "banner-injection",
        "preexisting",
        "reject-command",
        "wrong-submode",
        "swapped-subcommands",
        "duplicate",
        "extra-scoped",
    ],
)
def test_policy_runner_is_bounded_and_sanitized(tmp_path, scenario):
    result, capture = run_console(tmp_path, scenario)
    if scenario == "preexisting":
        assert result.returncode == 1, result.stderr + result.stdout
        assert not capture.exists()
        return
    assert result.returncode == 0, result.stderr + result.stdout
    raw = capture.read_bytes()
    assert b"PRIVATE-CANARY" not in raw
    evidence = replay_policy.verify(raw)
    if scenario == "reject-command":
        assert b"command 11 rejected-invalid-input" in raw
        assert b"command 12 skipped-after-failure" in raw
        assert replay_policy.matched(evidence) is False
    elif scenario in {"wrong-submode", "swapped-subcommands", "duplicate", "extra-scoped"}:
        assert replay_policy.matched(evidence) is False
    else:
        assert replay_policy.matched(evidence) is True
    if scenario in {"success", "noisy-banner", "banner-injection"}:
        assert b"observed 3 uppercase" in raw
        assert b"observed 4 uppercase" in raw
        assert evidence["observed"][2:4] == [(3, "uppercase"), (4, "uppercase")]
        assert "2001:DB8:1200::/48" in replay_policy.selected_config(evidence)
    for mutation in (raw + b"extra\n", raw[:-1], raw.replace(b"policy-v1", b"policy-v2")):
        with pytest.raises(ValueError):
            replay_policy.verify(mutation)


def test_policy_runner_uses_only_the_fixed_policy_candidate():
    runner = RUNNER.read_text(encoding="utf-8")
    assert 'eq "policy"' in runner
    assert "run-c8000v-policy.exp" in runner
    policy_runner = (ROOT / "lab/c8000v/run-c8000v-policy.exp").read_text(encoding="utf-8")
    assert "policy.cfg" in policy_runner
    assert "config-route-map" in policy_runner
    assert "policy) start_container policy ;;" in (ROOT / "lab/c8000v/run.sh").read_text(
        encoding="utf-8"
    )
    candidate = POLICY.read_text(encoding="ascii").splitlines()
    assert len(candidate) == 18
    assert candidate[8] == "route-map LAB-IN permit 10"
    assert candidate[10] == " match as-path 20"


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
@pytest.mark.parametrize("scenario", ["success", "preexisting", "reject-command"])
def test_large_readback(tmp_path, scenario):
    mode = "largecomm"
    result, capture = run_console(tmp_path, scenario, mode)
    if scenario == "preexisting":
        assert result.returncode == 1 and not capture.exists()
        return
    assert result.returncode == 0, result.stderr
    raw = capture.read_bytes()
    with pytest.raises(ValueError):
        replay_policy.verify(raw)
    evidence = replay_policy.verify(raw, mode)
    if scenario == "reject-command":
        assert (
            evidence["commands"][10:] == ["rejected-invalid-input"] + ["skipped-after-failure"] * 7
        )
        assert not replay_policy.matched(evidence, mode)
        return
    assert replay_policy.selected_config(evidence, mode).splitlines() == replay_policy.candidate(
        mode
    )
    with pytest.raises(ValueError):
        replay_policy.verify(raw.replace(b"observed 3 exact", b"observed 3 uppercase"), mode)
    for i, j in ((0, 1), (6, 9), (11, 12)):
        rows = evidence["observed"].copy()
        rows[i], rows[j] = rows[j], rows[i]
        assert not replay_policy.matched({**evidence, "observed": rows}, mode)
