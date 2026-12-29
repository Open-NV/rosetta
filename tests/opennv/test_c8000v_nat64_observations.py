"""Regress observed Cisco console results without retaining the device transcript."""

import json
from datetime import datetime
from hashlib import sha256
from pathlib import Path

import pytest

from lab.c8000v import replay_nat64
from opennv_rosetta import ConfigError, parse, translate

ROOT = Path(__file__).parents[2]
BASE = ROOT / "fixtures/captures/iosxe/c8000v-nat64"
TRIAL = json.loads((BASE / "trial-1.json").read_text())

# The shared launcher gained a BGP mode after the NAT64 trials.
# Pin the versions that actually ran, archived at Open-NV/rosetta adcaa3cdf908.
LAUNCHER_DIGESTS = {
    "lab/c8000v/Dockerfile": "0d7e3951c741f1660eb01b22c62ccb589a0f00be583258d4fe2cbb4424c9a9f0",
    "lab/c8000v/run.sh": "4d122a76bc8a674eae7c43d55e49f5ea2cb1aa04d249928ee19d42afbb63ab20",
    "lab/c8000v/run-container.sh": "9ba249f0774a78e56e1852e7b6a013a7f98ced1238498a5c678a8c68395ad1f7",
    "lab/c8000v/run-c8000v.exp": "e99f358dc43e464e0cbf84038edce22177eb1d8229edc1a77a291c7b19b3460a",
}


def input_digest(path):
    if path in LAUNCHER_DIGESTS:
        return LAUNCHER_DIGESTS[path]
    return sha256((ROOT / path).read_bytes()).hexdigest()


def test_guest_build_and_allowlisted_projection():
    assert datetime.fromisoformat(TRIAL["started_utc"]) < datetime.fromisoformat(
        TRIAL["finished_utc"]
    )
    source = json.loads((BASE.parent / "c8000v-aaa/trial-3.json").read_text())
    for key in ("release", "platform", "image", "image_sha512", "resources", "emulator"):
        assert TRIAL[key] == source[key]
    assert TRIAL["resources"]["network"] == "none" and TRIAL["resources"]["cpus"] == 1
    assert not any(
        TRIAL[k] for k in ("peer_tested", "forwarding_tested", "dns64_tested", "persistence_tested")
    )
    assert set(TRIAL["input_sha256"]) == {
        "lab/c8000v/" + name
        for name in (
            "Dockerfile",
            "run.sh",
            "run-container.sh",
            "run-c8000v.exp",
            "run-c8000v-nat64.exp",
            "nat64.cfg",
            "nat64-pool-variant.cfg",
            "replay_nat64.py",
        )
    }
    # Shared launch and replay files at 2c5ba5e45230e494921d11092e6562c285f8bac3. Keep the
    # original hashes when introducing the numbered trial in the same runner.
    historic = {
        "lab/c8000v/Dockerfile": "5366b97759aba551109128c2901931179309653397d51bf35be6fdb9590c2b32",
        "lab/c8000v/replay_nat64.py": "abd9268294c09ba424235e51519274f45f979e6f003c1a3424dd34353b2d9c25",
        "lab/c8000v/run.sh": "a12c10530eef9e6f7133d59e65badedb27f0046aac7636d55b47b31c3ce47a5f",
        "lab/c8000v/run-c8000v-nat64.exp": "b58b237056d1bbde6113041778da12331f347935778bb87e86713c9dde1578e6",
    }
    for name, digest in TRIAL["input_sha256"].items():
        assert historic.get(name, input_digest(name)) == digest
    raw = (BASE / "readback.txt").read_bytes()
    assert sha256(raw).hexdigest() == TRIAL["readback_sha256"]
    result = replay_nat64.verify(raw)
    assert result["before"] == "01001000000000"
    assert result["after"] == "11111111011110"
    assert result["unmodeled"] == TRIAL["unmodeled"] == 1
    assert result["outcomes"] == ["accepted"] * 10 + ["diagnostic"] + ["accepted"] * 5 + ["invalid"]
    assert TRIAL["accepted"] == [n for n in range(1, 17) if n != 11]
    assert TRIAL["diagnostic"] == [11] and TRIAL["rejected"] == [17] and TRIAL["skipped"] == []
    assert tuple(TRIAL["matched_command_order"]) == replay_nat64.MATCHED_COMMANDS
    old = {
        n
        for n, bit in zip(replay_nat64.MATCHED_COMMANDS, result["before"], strict=True)
        if bit == "1"
    }
    new = {
        n
        for n, bit in zip(replay_nat64.MATCHED_COMMANDS, result["after"], strict=True)
        if bit == "1"
    }
    assert TRIAL["present_at_start"] == sorted(old)
    assert TRIAL["new_matches"] == sorted(new - old)
    assert TRIAL["unmatched"] == sorted(set(replay_nat64.MATCHED_COMMANDS) - new)
    assert 17 not in new and {13, 14, 15, 16} <= new - old


def test_clean_plan_typed_and_suffix_negative():
    plan = (ROOT / TRIAL["candidate"]).read_text()
    model = parse("iosxe", plan)
    assert parse("iosxe", translate("iosxe", model)) == model
    variant = (ROOT / TRIAL["variant"]).read_text()
    assert variant.strip().endswith(" prefix-length 24")
    with pytest.raises(ConfigError):
        parse("iosxe", variant)


def test_numbered_probe_stopped_on_acl_exit_without_readback():
    second = json.loads((BASE / "trial-2.json").read_text())
    assert (
        datetime.fromisoformat(TRIAL["finished_utc"])
        < datetime.fromisoformat(second["started_utc"])
        < datetime.fromisoformat(second["finished_utc"])
    )
    assert second["status"] == "incomplete" and second["evidence"] == "local-incomplete"
    assert second["failure"] == "mode-12" and second["last_step_sent"] == 12
    assert second["accepted_prompts"] == list(range(1, 12))
    assert "readback_sha256" not in second and second["readback_verified"] is False
    for key in ("platform", "image", "image_sha512", "resources", "emulator", "variant"):
        assert second[key] == TRIAL[key]
    assert second["candidate"] == "lab/c8000v/nat64-numbered.cfg"
    assert set(second["input_sha256"]) == set(TRIAL["input_sha256"]) | {second["candidate"]}
    for f, dig in second["input_sha256"].items():
        if f == "lab/c8000v/run-c8000v-nat64.exp":
            # Console dialogue at e3f80760fa3723ca72f6d376b08083fc96a2c172.
            assert dig == "ce23d7d34d2b96101b5c4dc981e5f5c3adb144897750590a73aed4cfc96be448"
        else:
            assert input_digest(f) == dig


def test_third_trial_stopped_before_acl_or_translation_declarations():
    previous = json.loads((BASE / "trial-2.json").read_text())
    trial = json.loads((BASE / "trial-3.json").read_text())
    assert (
        datetime.fromisoformat(previous["finished_utc"])
        < datetime.fromisoformat(trial["started_utc"])
        < datetime.fromisoformat(trial["finished_utc"])
    )
    for key in (
        "platform",
        "image",
        "image_sha512",
        "release",
        "resources",
        "emulator",
        "candidate",
        "variant",
    ):
        assert trial[key] == previous[key]
    assert trial["failure"] == "ambiguous-mode-9"
    assert trial["accepted_prompts"] == list(range(1, 9))
    assert trial["last_step_sent"] == 9
    assert trial["status"] == "incomplete" and trial["evidence"] == "local-incomplete"
    assert "readback_sha256" not in trial
    assert not any(
        trial[key]
        for key in (
            "readback_verified",
            "peer_tested",
            "forwarding_tested",
            "dns64_tested",
            "persistence_tested",
        )
    )
    assert set(trial["input_sha256"]) == set(previous["input_sha256"])
    assert {
        p for p, digest in trial["input_sha256"].items() if digest != previous["input_sha256"][p]
    } == {"lab/c8000v/run-c8000v-nat64.exp"}
    for path, digest in trial["input_sha256"].items():
        assert input_digest(path) == digest
