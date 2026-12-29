"""Bounded dual-stack pool trial for the autonomous XE profile."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from lab.c8000v import replay_tuning as replay
from opennv_rosetta import ConfigError

ROOT = Path(__file__).parents[2]
RUNNER = ROOT / "lab/c8000v/run-c8000v.exp"
CONSOLE = r"""#!/usr/bin/env python3
import os
scenario = os.environ["FLEX_SCENARIO"]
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
    line = ask(state)
    if line == "configure terminal":
        state = state[:-1] + "(config)#"
    elif line == "hostname ROSETTA-C8000V":
        state = "ROSETTA-C8000V(config)#"
    elif line in ("end", "terminal length 0"):
        state = "ROSETTA-C8000V#"
    elif line == "show running-config":
        show += 1
        print("Building configuration...")
        print("Current configuration : 918 bytes")
        print("hostname ROSETTA-C8000V")
        print("!")
        if show == 1 and scenario == "dirty":
            print("ip local pool OTHER 192.0.2.1 192.0.2.6")
        if show == 2:
            for cmd in accepted:
                if cmd == "pool LAB-RA" and scenario == "other-policy":
                    print("crypto ikev2 authorization policy OTHER")
                if cmd == "pool LAB-RA" and scenario == "duplicate":
                    print(" pool LAB-RA")
                if cmd.startswith(("pool ", "ipv6 pool ")):
                    cmd = " " + cmd
                print(cmd.replace("db8", "DB8"))
            print("!")
            print("username LAB password PRIVATE-CANARY")
        print("!")
        print("end")
    elif line.startswith(("ip local pool ", "ipv6 local pool ", "crypto ikev2 authorization policy ", "pool ", "ipv6 pool ")):
        if line == "ipv6 pool LAB-V6" and scenario == "reject-v6":
            print("% Invalid input detected")
            continue
        if line.startswith("crypto ikev2"):
            state = "ROSETTA-C8000V(config-ikev2-author-policy)#"
        accepted.append(line)
    else:
        raise AssertionError("unexpected command")
"""


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
@pytest.mark.parametrize("scenario", ["success", "dirty", "reject-v6", "other-policy", "duplicate"])
def test_expect_flex_trial(tmp_path, scenario):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(CONSOLE, encoding="ascii")
    fake.chmod(0o700)
    capture = tmp_path / "readback.txt"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "ROSETTA_C8000V_READBACK": "flex",
            "ROSETTA_C8000V_SETTLE": "0",
            "FLEX_SCENARIO": scenario,
        },
        capture_output=True,
        text=True,
        timeout=12,
    )
    status = (tmp_path / "c8000v-flex-status.txt").read_bytes()
    if scenario == "dirty":
        assert result.returncode != 0
        assert status == b"preexisting-pool-or-policy\n"
        assert not capture.exists()
        return
    assert result.returncode == 0 and replay.verify_status(status) == "complete"
    raw = capture.read_bytes()
    assert b"PRIVATE-CANARY" not in raw
    evidence = replay.verify(raw, mode="flex")
    assert evidence["commands"] == ["accepted"] * 4 + [
        "rejected-invalid-input" if scenario == "reject-v6" else "accepted"
    ]
    assert (
        evidence["readbacks"]
        == ["matched"] * 3
        + {
            "success": ["matched", "matched"],
            "reject-v6": ["matched", "not-present"],
            "other-policy": ["not-present", "not-present"],
            "duplicate": ["duplicate", "matched"],
        }[scenario]
    )
    for mutation in (raw + b"extra\n", raw.replace(b"LAB-RA", b"LAB-XX"), raw[:-1]):
        with pytest.raises(ConfigError):
            replay.verify(mutation, mode="flex")
    with pytest.raises(ConfigError):
        replay.verify(raw)


def test_17185_flex_capture_and_independent_candidate():
    import json
    from datetime import datetime
    from hashlib import sha256

    from opennv_rosetta import check_device

    root = Path(__file__).resolve().parents[2]
    out = root / "fixtures/captures/iosxe/c8000v-flex"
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
    assert trial["status"] == "complete" and trial["evidence"] == "local-rejection"
    assert trial["readback_verified"] is False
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
            "flex.cfg",
            "replay_tuning.py",
        )
    }
    # Original FlexVPN runner before the hosting probe. The captured verifier
    # also predates the diagnostic wording corrections in 9c36294.
    historical = {
        "lab/c8000v/run.sh": "c399c3eb93065b10647f14be2396a42974466d2f8597ec620c4c17d7f011dab5",
        "lab/c8000v/run-container.sh": "13108bf6607439bdcc44a8728d4887631bebe428f23ab84884d476a4fa66b686",
        "lab/c8000v/Dockerfile": "901857b04c0ee18a2faed691cd818fecc6b17a63f5bba306642a61a90c424076",
        "lab/c8000v/run-c8000v.exp": "ed544d8e9264679b096df446316caefd2bbb592beaf62e7465bb2185b3a7384b",
        "lab/c8000v/run-c8000v-tuning.exp": "409b16fcb87694c3a3101570b9be8b049dc018d86ba6c641b4536932f39974da",
        "lab/c8000v/replay_tuning.py": "9acba89dbbf5d9e995e7a1bbac48a35d62c736d68a2229988f929b6c4b18957a",
    }
    for path, digest in trial["runner_sha256"].items():
        if path in historical:
            assert digest == historical[path]
        else:
            assert sha256((root / path).read_bytes()).hexdigest() == digest
    raw = (out / "readback.txt").read_bytes()
    assert sha256(raw).hexdigest() == trial["readback_sha256"]
    results = replay.verify(raw, mode="flex")
    assert (
        results["commands"]
        == trial["command_results"]
        == ["accepted"] * 2 + ["rejected-invalid-input"] * 3
    )
    assert (
        results["readbacks"] == trial["readback_results"] == ["matched"] * 2 + ["not-present"] * 3
    )
    assert trial["candidate"] == "lab/c8000v/flex.cfg"
    cases = json.loads((root / "fixtures/typed/iosxe.json").read_bytes())
    original = next(r for r in cases if r["id"] == trial["vector_id"])["native"]
    assert original == (root / trial["candidate"]).read_text()
    assert original.splitlines() == replay.FLEX_EXPECTED and trial["candidate_lines"] == 5
    offline = check_device("iosxe", original).candidate
    assert (
        offline.round_trip
        and "flexvpn-pool-allocation-identity-and-routing-review-required" in offline.issues
    )
