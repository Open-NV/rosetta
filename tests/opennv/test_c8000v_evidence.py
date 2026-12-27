"""Real C8000V prompt confirmations cannot substitute for configuration readbacks."""

import json
from pathlib import Path

from opennv_rosetta import ROOT, parse, translate

ROOT_DIR = Path(__file__).resolve().parents[2]
TRIAL = ROOT_DIR / "fixtures/captures/iosxe/c8000v-trial-2"
TRIAL_3 = ROOT_DIR / "fixtures/captures/iosxe/c8000v-trial-3"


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


def test_trial_3_records_hostname_readback_miss_without_raw_serial_output():
    result = json.loads((TRIAL_3 / "result.json").read_text())
    source = (TRIAL_3 / "input.cfg").read_text()
    assert result["release"] == "17.18.5"
    assert result["image_sha512"] in (ROOT_DIR / "lab/c8000v/run-container.sh").read_text()
    assert result["runner_commit"] == "bd8dde88cd4f1461e950c9c396672ad21d85dfcc"
    assert len(result["commands"]) == 13
    assert [entry["command"] for entry in result["commands"]] == [
        "configure terminal",
        *(line.strip() for line in source.splitlines()),
        "end",
    ]
    assert result["evidence"] == "incomplete"
    assert result["readback"] == {
        "command": "show running-config | include ^hostname",
        "outcome": "required_line_missing",
        "timeout_seconds": 300,
        "serial_response_received": True,
        "verified_lines": [],
    }
    assert result["failure"] == "IOS XE omitted a required running-config line: hostname"
    assert "raw serial output" in result["method"]
    assert "No running-config line" in result["limitations"]
    candidate = parse("iosxe", source)
    assert parse("iosxe", translate("iosxe", candidate)) == candidate


def test_trial_4_unexpected_line_is_not_a_verified_readback():
    trial = TRIAL.with_name("c8000v-trial-4")
    result = json.loads((trial / "result.json").read_text())
    prior = json.loads((TRIAL_3 / "result.json").read_text())
    assert result["image_sha512"] == prior["image_sha512"]
    assert result["runner_commit"] == "806bd82ee1991cb22cd7096e4b978a7dc888f63a"
    assert (trial / "input.cfg").read_bytes() == (TRIAL_3 / "input.cfg").read_bytes()
    assert result["commands"] == prior["commands"]
    assert result["evidence"] == "incomplete"
    assert result["readback"] == {
        "command": "show running-config | include hostname",
        "outcome": "unexpected-response-line",
        "timeout_seconds": 300,
        "serial_response_received": True,
        "echo_lines": 1,
        "response_lines": 1,
        "matched_lines": 0,
        "required_lines": 1,
        "verified_lines": [],
    }
    assert not (trial / "running-readback.cfg").exists()


def test_full_readback_is_an_eight_line_projection_and_keeps_admin_state_open():
    import pytest

    from lab.c8000v.replay import INPUT, OUTPUT, verify
    from lab.c8000v.replay import TRIAL as latest
    from opennv_rosetta import ConfigError, check_device

    result = json.loads((latest / "result.json").read_text())
    source = (latest / "input.cfg").read_text()
    observed = (latest / "running-readback.cfg").read_text()
    earlier = json.loads((TRIAL / "result.json").read_text())
    assert result["image_sha512"] == earlier["image_sha512"]
    assert result["commands"] == earlier["commands"]
    assert result["runner_commit"] == "f929af439b1e5eeb53c21940e36d9cd36ca5e048"
    assert result["evidence"] == "local-readback"
    assert result["readback"] == {
        "command": "show running-config",
        "outcome": "matched-projection",
        "timeout_seconds": 300,
        "verified_lines": observed.splitlines(),
    }
    assert source == (TRIAL / "input.cfg").read_text()
    assert observed.splitlines() == [
        s for s in source.splitlines() if s.strip() not in ("exit", "no shutdown")
    ]
    assert check_device("iosxe", source, readback=observed).comparison == "different"
    capture = "\n".join(
        [
            INPUT,
            *(row["command"] for row in result["commands"]),
            "terminal length 0",
            OUTPUT,
            observed,
        ]
    ).encode()
    assert verify(capture) == observed
    for invalid in [
        capture + b"private-value\n",
        capture[:-1],
        capture.replace(b"terminal length 0", b""),
        capture.replace(b"192.0.2.101", b"192.0.2.102"),
        capture.replace(b"Null0\n", b"Null0\n no shutdown\n"),
        b"x" * 2049,
    ]:
        with pytest.raises(ConfigError) as exc:
            verify(invalid)
        assert "private-value" not in str(exc.value)
