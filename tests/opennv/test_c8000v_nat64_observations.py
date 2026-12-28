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
    for name, digest in TRIAL["input_sha256"].items():
        assert sha256((ROOT / name).read_bytes()).hexdigest() == digest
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
