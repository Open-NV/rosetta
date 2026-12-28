"""Incomplete CLI input must not contribute successful EVPN readback."""

import json
from pathlib import Path

ROOT = Path(__file__).parents[2]
TRIAL = ROOT / "fixtures/captures/iosxe/c8000v-trial-10"


def test_evpn_prompt_timeout_preserves_only_confirmed_inputs():
    result = json.loads((TRIAL / "result.json").read_text())
    planned = (TRIAL / "planned-input.cfg").read_text()
    assert planned == (ROOT / result["planned_input"]).read_text()
    assert result["runner_commit"] == "f6551ed50f8d476a8aec3401ec2070564e1679fd"
    assert result["evidence"] == "incomplete"
    assert result["failure"] == "evpn-address-family-prompt-timeout"
    assert result["unconfirmed_command"] == {"index": 17, "command": "address-family l2vpn evpn"}
    inputs = ["configure terminal", "hostname ROSETTA-C8000V"]
    inputs.extend("exit" if line == "!" else line.strip() for line in planned.splitlines())
    assert result["commands"] == [
        {"command": command, "index": i, "confirmation": "prompt-confirmed"}
        for i, command in enumerate(inputs[:17])
    ]
    assert inputs[17] == result["unconfirmed_command"]["command"]
    assert result["readback"] == {"outcome": "not-attempted", "verified_lines": []}
    assert not (TRIAL / "running-readback.cfg").exists()


def test_pre_evpn_baseline_is_verified_without_promoting_the_address_family():
    import pytest

    from lab.c8000v import replay_fabric
    from opennv_rosetta import ConfigError, parse, translate

    trial = TRIAL.with_name("c8000v-trial-11")
    result = json.loads((trial / "result.json").read_text())
    assert result["runner_commit"] == "ea2f771f9bc0fd7a651513811dce7125c1d5502c"
    assert (trial / "planned-input.cfg").read_bytes() == (
        ROOT / result["planned_input"]
    ).read_bytes()
    assert result["evidence"] == "partial-readback"
    raw = (trial / "checkpoint.txt").read_bytes()
    text = replay_fabric.verify_base(raw)
    assert text == (trial / "running-readback.cfg").read_text()
    assert len(text.splitlines()) == result["baseline"]["verified_lines"] == 11
    assert result["baseline"]["outcome"] == "matched"
    assert result["evpn"] == {
        "command": "address-family l2vpn evpn",
        "outcome": "returned-to-router",
        "explicit_cli_rejection": False,
        "readback": "not-attempted",
    }
    assert result["nve"] == "skipped"
    with pytest.raises(ConfigError):
        replay_fabric.verify_checkpoint(raw)
    with pytest.raises(ConfigError):
        replay_fabric.verify(raw)
    model = parse("iosxe", text)
    assert parse("iosxe", translate("iosxe", model)) == model
