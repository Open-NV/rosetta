from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.cisco_ethernet_capture import (
    model_to_plan,
    parse_capture_commands,
    parse_capture_plan,
    parse_classic_ios_commands,
    parse_classic_ios_plan,
    plan_to_model,
    render_capture_plan,
    render_classic_ios_plan,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "fixtures/operational/cisco-ethernet-capture.json"


def test_fixture_round_trips_as_bounded_offline_sequence():
    value = json.loads(FIXTURE.read_text())
    parsed = parse_capture_plan(value)
    commands = render_capture_plan(value)
    assert parsed.interface == "GigabitEthernet0/0/1"
    assert parse_capture_commands("\n".join(commands)) == parsed
    assert commands[-4:] == (
        "monitor capture DOC-CAP start",
        "monitor capture DOC-CAP stop",
        "monitor capture DOC-CAP clear",
        "no monitor capture DOC-CAP",
    )
    assert not any("export" in line or "buffer dump" in line for line in commands)


@pytest.mark.parametrize(
    "change",
    [
        {"source": "10.10.10.1"},
        {"destination": "2001:db8::1"},
        {"interface": "GigabitEthernet0/0/99"},
        {"interface": []},
        {"interface": {}},
        {"duration_seconds": 0},
        {"duration_seconds": 61},
        {"packet_limit": 501},
        {"packet_length": 257},
        {"buffer_mb": 11},
        {"packet_limit": True},
        {"arbitrary_cli": "reload"},
    ],
)
def test_plan_rejects_values_outside_documentation_bounds(change):
    value = json.loads(FIXTURE.read_text())
    value.update(change)
    with pytest.raises(ConfigError):
        parse_capture_plan(value)


@pytest.mark.parametrize(
    "mutation",
    [
        lambda lines: lines[:-1],
        lambda lines: lines + ["monitor capture DOC-CAP export bootflash:x.pcap"],
        lambda lines: ["monitor capture DOC-CAP match ipv4 any any"] + lines[1:],
        lambda lines: lines[:4] + ["monitor capture OTHER start"] + lines[5:],
        lambda lines: lines[:2] + ["monitor capture DOC-CAP limit duration 10"] + lines[3:],
        lambda lines: lines[:6] + ["show monitor capture DOC-CAP buffer dump"] + lines[7:],
        lambda lines: (
            lines[:1] + ["monitor capture DOC-CAP interface GigabitEthernet0/0/99 both"] + lines[1:]
        ),
        lambda lines: lines[:5] + [lines[6], lines[5]] + lines[7:],
    ],
)
def test_command_parser_rejects_incomplete_or_unsafe_sequences(mutation):
    value = json.loads(FIXTURE.read_text())
    lines = list(render_capture_plan(value))
    with pytest.raises(ConfigError):
        parse_capture_commands("\n".join(mutation(lines)))


def test_parser_rejects_noncanonical_and_extra_input():
    value = json.loads(FIXTURE.read_text())
    commands = list(render_capture_plan(value))
    with pytest.raises(ConfigError):
        parse_capture_commands("\n".join(commands) + "\n")
    commands[1] = commands[1].replace("192.0.2.10", "192.0.2.010")
    with pytest.raises(ConfigError):
        parse_capture_commands("\n".join(commands))


def test_classic_ios_fixture_round_trips_with_distinct_buffer_point_syntax():
    value = json.loads((ROOT / "fixtures/operational/cisco-ethernet-capture-ios.json").read_text())
    parsed = parse_classic_ios_plan(value)
    commands = render_classic_ios_plan(value)
    assert parse_classic_ios_commands("\n".join(commands)) == parsed
    assert "monitor capture point ip cef DOCPOINT GigabitEthernet 0/0/1 both" in commands
    assert "end" in commands[:7]
    assert "monitor capture buffer DOCBUF limit duration 10" in commands
    assert commands[-6:] == (
        "monitor capture point disassociate DOCPOINT",
        "no monitor capture point ip cef DOCPOINT GigabitEthernet 0/0/1 both",
        "no monitor capture buffer DOCBUF",
        "configure terminal",
        "no ip access-list extended DOC-CAP-FILTER",
        "end",
    )
    assert not any("export" in line or "dump" in line for line in commands)


@pytest.mark.parametrize(
    "change",
    [
        {"source": "10.0.0.1"},
        {"destination": "2001:db8::1"},
        {"interface": "GigabitEthernet0/0/9"},
        {"interface": []},
        {"interface": {}},
        {"duration_seconds": 0},
        {"duration_seconds": 61},
        {"buffer_kib": 245},
        {"packet_length": 257},
        {"packet_length": True},
        {"arbitrary_cli": "reload"},
    ],
)
def test_classic_ios_plan_rejects_unsafe_or_unbounded_values(change):
    value = json.loads((ROOT / "fixtures/operational/cisco-ethernet-capture-ios.json").read_text())
    value.update(change)
    with pytest.raises(ConfigError):
        parse_classic_ios_plan(value)


@pytest.mark.parametrize(
    "mutation",
    [
        lambda lines: lines[:-1],
        lambda lines: lines + ["monitor capture buffer DOCBUF export tftp://192.0.2.1/x"],
        lambda lines: lines[:2] + ["permit ip any any"] + lines[3:],
        lambda lines: (
            lines[:8]
            + ["monitor capture point ip cef DOCPOINT GigabitEthernet0/0/9 both"]
            + lines[9:]
        ),
        lambda lines: lines[:11] + ["show monitor capture buffer DOCBUF dump"] + lines[12:],
        lambda lines: lines[:12] + [lines[13], lines[12]] + lines[14:],
    ],
)
def test_classic_ios_command_parser_fails_closed(mutation):
    value = json.loads((ROOT / "fixtures/operational/cisco-ethernet-capture-ios.json").read_text())
    lines = list(render_classic_ios_plan(value))
    with pytest.raises(ConfigError):
        parse_classic_ios_commands("\n".join(mutation(lines)))


@pytest.mark.parametrize(
    "fixture",
    [
        FIXTURE,
        ROOT / "fixtures/operational/cisco-ethernet-capture-ios.json",
    ],
)
def test_yang_envelope_round_trips_typed_model(fixture):
    model = json.loads(fixture.read_text())
    yang_instance = model_to_plan(model)
    assert set(yang_instance) == {"cisco-ethernet-capture:cisco-ethernet-capture"}
    assert plan_to_model(yang_instance) == model


def test_yang_envelope_rejects_invalid_syntax_profile_and_interface():
    model = json.loads(FIXTURE.read_text())
    instance = model_to_plan(model)
    root = "cisco-ethernet-capture:cisco-ethernet-capture"
    instance[root]["autonomous-iosxe"]["interface"] = "GigabitEthernet0/0/99"
    with pytest.raises(ConfigError):
        plan_to_model(instance)


def test_yang_wrapper_rejects_wrong_python_types():
    model = json.loads(FIXTURE.read_text())
    model["interface"] = []
    with pytest.raises(ConfigError):
        model_to_plan(model)


@pytest.mark.parametrize(
    "field,value",
    [("packet-limit", True), ("duration-seconds", False), ("buffer-mb", "1")],
)
def test_yang_plan_rejects_values_that_could_be_coerced(field, value):
    model = json.loads(FIXTURE.read_text())
    instance = model_to_plan(model)
    root = "cisco-ethernet-capture:cisco-ethernet-capture"
    instance[root]["autonomous-iosxe"][field] = value
    with pytest.raises(ConfigError):
        plan_to_model(instance)
