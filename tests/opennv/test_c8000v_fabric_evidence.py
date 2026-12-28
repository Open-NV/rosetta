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
