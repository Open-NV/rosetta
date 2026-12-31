"""Exercise the UTD runner and replay the captured Catalyst 8000V trial."""

import hashlib
import json
import os
import subprocess
from pathlib import Path

import pytest

from lab.c8000v.utd_report import replay

LAB = Path(__file__).resolve().parents[2] / "lab/c8000v"
CONSOLE = r"""#!/usr/bin/env python3
import os
scenario = os.environ["SCENARIO"]
def ask(prompt):
    print(prompt, end="", flush=True)
    return input()

assert ask("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert ask("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert ask("Press RETURN to get started!") == ""
assert ask("Router>") == "enable"
assert ask("Router#") == "configure terminal"
assert ask("Router(config)#") == "hostname ROSETTA-C8000V"
mode = "config"
enabled = global_scope = fail = configured = False
while True:
    cmd = ask("ROSETTA-C8000V" + ("("+mode+")" if mode else "") + "#")
    if cmd == "end":
        mode = ""
    elif cmd == "configure terminal":
        mode = "config"
    elif cmd.startswith("terminal "):
        assert not mode
    elif cmd.startswith("show running-config"):
        assert not mode
        if "section" in cmd:
            if configured:
                print("utd engine standard\n threat-inspection\n  threat detection\n  policy security")
                if scenario != "no-service":
                    print("utd\n redirect interface VirtualPortGroup1")
                    if global_scope: print(" all-interfaces")
                    print(" engine standard")
                    if fail: print("  fail close")
            print("unrelated PRIVATE-DEVICE-VALUE\n all-interfaces")
            if scenario == "invalid": print("% Invalid input")
        else:
            name = cmd.split()[-1]
            print("interface "+name)
            if enabled and name == "GigabitEthernet2": print(" utd enable")
            print(" description PRIVATE-DEVICE-VALUE")
    elif cmd.startswith("interface "):
        assert mode == "config"
        mode = "config-if"
    elif cmd == "utd engine standard":
        assert mode == "config"
        if scenario == "no-policy": print("% Invalid input")
        else: mode = "config-utd-eng-std"
    elif cmd == "threat-inspection":
        assert mode == "config-utd-eng-std"
        mode = "config-utd-eng-std-insp"
    elif cmd in ("threat detection", "policy security"):
        assert mode == "config-utd-eng-std-insp"
        configured = True
    elif cmd == "utd":
        assert mode == "config"
        if scenario == "no-service": print("% Invalid input")
        else: mode = "config-utd"
    elif cmd == "engine standard":
        assert mode == "config-utd"
        if scenario == "no-engine": print("% Invalid input")
        else: mode = "config-engine-std"
    elif cmd.startswith("redirect interface"):
        assert mode == "config-utd"
    elif cmd == "all-interfaces":
        assert mode == "config-utd"
        global_scope = True
    elif cmd in ("no fail close", "fail close"):
        assert mode == "config-engine-std"
        fail = cmd == "fail close"
    elif cmd in ("utd enable", "no utd enable"):
        assert mode == "config-if"
        enabled = cmd == "utd enable"
    else:
        assert mode == "config-if" and cmd == "ip address 192.0.2.1 255.255.255.252"
"""


@pytest.mark.parametrize("scenario", ["normal", "no-service", "no-policy", "no-engine", "invalid"])
def test_saved_utd_projection_and_rejections(tmp_path, scenario):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(CONSOLE)
    fake.chmod(0o700)
    capture = tmp_path / "observations.psv"
    result = subprocess.run(
        ["expect", "-f", str(LAB / "run-c8000v.exp"), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "SCENARIO": scenario,
            "ROSETTA_C8000V_READBACK": "utd",
            "ROSETTA_C8000V_SETTLE": "0",
        },
        capture_output=True,
        text=True,
        timeout=9,
    )
    assert result.returncode == 0, result.stderr
    saved = capture.read_text()
    assert "PRIVATE-DEVICE-VALUE" not in saved + result.stdout + result.stderr
    assert saved.endswith("complete|utd\n") and saved.count("complete|utd") == 1
    report, views = replay(saved)
    assert len(report["commands"]) == 18
    assert report["baseline_empty"] == (scenario != "invalid")
    assert set(views) == {"before", "selected-1", "selected-2", "global-1", "global-2"}
    lines = saved.splitlines()
    assert len([line for line in lines if line.startswith("read|")]) == 15
    assert "seen|before|" not in saved and "seen|selected-1|port1|" not in saved
    assert "seen|selected-1|port2|interface GigabitEthernet2| utd enable" in lines
    assert "seen|global-1|port2|" not in saved
    if scenario == "normal":
        assert all(stage["matches_requested_settings"] for stage in report["stages"].values())
        for broken in (
            saved.replace("complete|utd", ""),
            saved + "complete|utd\n",
            saved.replace("cmd|handoff-vpg|accepted", "cmd|handoff-vpg|unexpected"),
            saved.replace("seen|selected-2", "seen|selected-1", 1),
            saved.replace("port2|interface GigabitEthernet2", "port2|interface GigabitEthernet1"),
            saved.replace("policy security", "policy PRIVATE"),
        ):
            with pytest.raises(ValueError):
                replay(broken)
        changed = saved.replace("seen|selected-2|policy|utd|  fail close\n", "")
        partial, _ = replay(changed)
        assert partial["stages"]["selected"] == {
            "stable": False,
            "matches_requested_settings": False,
        }
        assert "seen|selected-2|policy|utd|  fail close" in lines
        assert "seen|global-1|policy|utd| all-interfaces" in lines
        assert "seen|global-2|policy|utd|  fail close" not in lines
    if scenario == "no-policy":
        assert "cmd|policy-inspection|skipped" in lines and "cmd|policy-signature|skipped" in lines
    if scenario == "no-service":
        assert "cmd|service-utd|rejected" in lines and "cmd|service-redirect|skipped" in lines
    if scenario == "no-engine":
        assert "cmd|service-standard|rejected" in lines and "cmd|service-failure|skipped" in lines
    if scenario == "invalid":
        assert not any(stage["stable"] for stage in report["stages"].values())
        assert "read|selected-1|policy|invalid" in lines and "seen|selected-1|policy|" not in saved


def test_captured_17_18_5_rejection_does_not_count_as_a_match():
    trial = LAB.parents[1] / "fixtures/captures/iosxe/c8000v-utd/trial-1"
    meta = json.loads((trial / "provenance.json").read_bytes())
    raw = (trial / "projection.txt").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == meta["artifact_sha256"]["projection.txt"]
    report, reads = replay(raw.decode("ascii"))
    assert meta["status"] == "local-rejection"
    assert meta["owned_container_removed"] and not meta["forwarding_tested"]
    assert report["commands"] == meta["command_outcomes"]
    assert {key for key, result in report["commands"].items() if result == "rejected"} == {
        "policy-standard",
        "service-utd",
        "selected-enable",
        "remove-enable",
        "global-utd",
    }
    assert list(report["commands"].values()).count("skipped") == 9
    assert sum(line.startswith(b"read|") for line in raw.splitlines()) == meta["query_count"] == 15
    assert not report["invalid_queries"] and report["baseline_empty"]
    assert set(reads) == {"before", "selected-1", "selected-2", "global-1", "global-2"}
    assert not any(reads.values())
    assert report["stages"] == {
        stage: {"stable": True, "matches_requested_settings": False}
        for stage in ("selected", "global")
    }
