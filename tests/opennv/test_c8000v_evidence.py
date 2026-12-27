"""Real C8000V prompt confirmations cannot substitute for configuration readbacks."""

import json
from pathlib import Path

from opennv_rosetta import ROOT, parse, translate

ROOT_DIR = Path(__file__).resolve().parents[2]
TRIAL = ROOT_DIR / "fixtures/captures/iosxe/c8000v-trial-2"


def test_confirmed_commands_remain_an_input_fixture():
    result = json.loads((TRIAL / "result.json").read_text())
    source = (TRIAL / "input.cfg").read_text()
    assert result["release"] == "17.18.5"
    assert result["image_sha512"] in (ROOT_DIR / "lab/c8000v/run-container.sh").read_text()
    assert len(result["commands"]) == 13
    assert [entry["command"] for entry in result["commands"]] == [
        "configure terminal",
        *(line.strip() for line in source.splitlines()),
        "end",
    ]
    assert result["evidence"] == "incomplete"
    assert result["readback"] == {
        "command": "show running-config | include ^hostname",
        "outcome": "timeout",
        "timeout_seconds": 60,
        "verified_lines": [],
    }
    candidate = parse("iosxe", source)
    device = candidate[ROOT]
    assert device["system"]["config"]["hostname"] == "ROSETTA-C8000V"
    assert device["routing"]["vrf-static-route"] == [
        {"vrf": "LAB-RED", "prefix": "198.51.100.0/24", "next-hop": "Null0"}
    ]
    (loopback,) = device["interfaces"]["interface"]
    assert loopback["name"] == "Loopback101"
    assert loopback["config"]["enabled"] is True
    assert "vrf" not in loopback["config"]
    assert parse("iosxe", translate("iosxe", candidate)) == candidate
