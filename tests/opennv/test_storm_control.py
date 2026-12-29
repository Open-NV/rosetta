"""Offline checks for the narrow interface storm-control projection."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.storm_control import consume, lines, validate


def _project(profile: str, name: str, commands: list[str]) -> dict:
    config = {"name": name, "description": "synthetic lab port"}
    for command in commands:
        assert consume(profile, name, command, config)
    validate(name, config)
    return config


@pytest.mark.parametrize(
    ("profile", "case_id", "name"),
    [
        ("ios", "ios-storm-control", "GigabitEthernet1/0/10"),
        ("iosxe", "iosxe-storm-control", "GigabitEthernet1/0/15"),
        ("nxos", "nxos-storm-control-broadcast", "Ethernet1/15"),
        ("eos", "eos-storm-control-unknown-unicast", "Ethernet3"),
        ("eos", "eos-storm-control-broadcast", "Ethernet3"),
    ],
)
def test_existing_research_cases_round_trip(profile: str, case_id: str, name: str) -> None:
    path = Path(__file__).parents[2] / "fixtures" / "research" / f"{profile}.json"
    native = next(row["native"] for row in json.loads(path.read_text()) if row["id"] == case_id)
    heading, *body = native.splitlines()
    assert heading.lower().startswith("interface ")
    config = {"name": name}
    for command in body:
        if command.strip():
            assert consume(profile, name, command.strip(), config)
    validate(name, config)
    assert lines(profile, name, config) == [command.strip() for command in body if command.strip()]


def test_ios_preserves_two_percent_levels_and_interface_action() -> None:
    config = _project(
        "ios",
        "GigabitEthernet1/0/10",
        ["storm-control broadcast level 1.00 0.50", "storm-control action trap"],
    )
    assert config["storm-control"] == {
        "profile": "ios",
        "threshold": [
            {"kind": "broadcast", "unit": "percent", "rising": "1.00", "falling": "0.50"}
        ],
        "action": "trap",
    }
    assert lines("ios", "GigabitEthernet1/0/10", config) == [
        "storm-control broadcast level 1.00 0.50",
        "storm-control action trap",
    ]


def test_iosxe_keeps_broadcast_and_multicast_separate() -> None:
    config = _project(
        "iosxe",
        "GigabitEthernet1/0/15",
        [
            "storm-control broadcast level 1.00",
            "storm-control multicast level 2.00",
            "storm-control action trap",
        ],
    )
    assert [row["kind"] for row in config["storm-control"]["threshold"]] == [
        "broadcast",
        "multicast",
    ]
    assert lines("iosxe", "GigabitEthernet1/0/15", config) == [
        "storm-control broadcast level 1.00",
        "storm-control multicast level 2.00",
        "storm-control action trap",
    ]


def test_eos_pps_is_not_normalized_as_percent() -> None:
    config = _project("eos", "Ethernet3", ["storm-control unknown-unicast level pps 1000"])
    assert config["storm-control"]["threshold"] == [
        {"kind": "unknown-unicast", "unit": "pps", "rising": "1000"}
    ]
    assert lines("eos", "Ethernet3", config) == ["storm-control unknown-unicast level pps 1000"]


def test_cisco_pps_and_bps_keep_their_unit_and_thresholds() -> None:
    config = _project(
        "nxos",
        "Ethernet1/15",
        [
            "storm-control broadcast level pps 1200",
            "storm-control multicast level bps 800000 700000",
        ],
    )
    assert lines("nxos", "Ethernet1/15", config) == [
        "storm-control broadcast level pps 1200",
        "storm-control multicast level bps 800000 700000",
    ]


@pytest.mark.parametrize(
    "command",
    [
        "storm-control broadcast level 1 2",
        "storm-control broadcast level pps 0",
        "storm-control broadcast level 100.01",
        "storm-control unknown-unicast level 1",
        "storm-control broadcast level pps 1 garbage",
        "storm-control action trap extra",
    ],
)
def test_malformed_or_unsupported_commands_reject(command: str) -> None:
    with pytest.raises(ConfigError):
        consume("ios", "GigabitEthernet1/0/10", command, {})


def test_eos_rejects_cisco_action_and_falling_threshold() -> None:
    with pytest.raises(ConfigError):
        consume("eos", "Ethernet3", "storm-control action trap", {})
    with pytest.raises(ConfigError):
        consume("eos", "Ethernet3", "storm-control broadcast level 1 0.5", {})


def test_duplicate_kind_action_and_cross_profile_are_rejected() -> None:
    config = _project("ios", "GigabitEthernet1/0/10", ["storm-control broadcast level 1"])
    with pytest.raises(ConfigError):
        consume("ios", "GigabitEthernet1/0/10", "storm-control broadcast level pps 1", config)
    with pytest.raises(ConfigError):
        consume("iosxe", "GigabitEthernet1/0/10", "storm-control multicast level 1", config)
    consume("ios", "GigabitEthernet1/0/10", "storm-control action trap", config)
    with pytest.raises(ConfigError):
        consume("ios", "GigabitEthernet1/0/10", "storm-control action shutdown", config)


@pytest.mark.parametrize(
    "name",
    ["Port-channel10", "Vlan100", "Loopback0", "eth0", "Ethernet1.10", "Ethernet1/2/3/4/5"],
)
def test_nonphysical_or_out_of_scope_parent_rejects(name: str) -> None:
    with pytest.raises(ConfigError):
        consume("eos", name, "storm-control broadcast level 1", {})


def test_validation_rejects_unknown_fields_empty_thresholds_and_wrong_profile() -> None:
    with pytest.raises(ConfigError):
        validate("Ethernet3", {"storm-control": {"profile": "eos", "threshold": [], "extra": 1}})
    with pytest.raises(ConfigError):
        validate("Ethernet3", {"storm-control": {"profile": "eos", "threshold": []}})
    with pytest.raises(ConfigError):
        lines(
            "ios",
            "Ethernet3",
            {
                "storm-control": {
                    "profile": "eos",
                    "threshold": [{"kind": "broadcast", "unit": "percent", "rising": "1"}],
                }
            },
        )


def test_unrelated_interface_commands_are_not_consumed() -> None:
    assert not consume("ios", "GigabitEthernet1/0/10", "description lab port", {})


def test_threshold_order_is_preserved_on_render() -> None:
    config = _project(
        "iosxe",
        "GigabitEthernet1/0/15",
        [
            "storm-control multicast level 2.00",
            "storm-control broadcast level 1.00",
        ],
    )
    assert [row["kind"] for row in config["storm-control"]["threshold"]] == [
        "multicast",
        "broadcast",
    ]
    assert lines("iosxe", "GigabitEthernet1/0/15", config) == [
        "storm-control multicast level 2.00",
        "storm-control broadcast level 1.00",
    ]


@pytest.mark.parametrize(
    "index,kind,rising,falling,action",
    [
        (2, "broadcast", "45.00", "25.00", "trap"),
        (3, "multicast", "18.50", "10.00", "trap"),
        (4, "unicast", "30.00", "15.00", "shutdown"),
    ],
)
def test_cnim_switched_lan_hardware_does_not_confer_managed_support(
    index, kind, rising, falling, action
):
    fixtures = Path(__file__).parents[2] / "fixtures/hardware/iosxe.json"
    native = next(
        x["native"]
        for x in json.loads(fixtures.read_bytes())
        if x["id"] == "iosxe-cnim-8t-storm-" + kind
    )
    model = parse("iosxe", native)
    [port] = model[ROOT]["interfaces"]["interface"]
    assert port["name"] == f"GigabitEthernet0/1/{index}"
    assert port["config"]["storm-control"] == {
        "profile": "iosxe",
        "threshold": [{"kind": kind, "unit": "percent", "rising": rising, "falling": falling}],
        "action": action,
    }
    assert parse("iosxe", translate("iosxe", model)) == model
    assert (
        "storm-control-hardware-review-required" in check_device("iosxe", native).candidate.issues
    )
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native)
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", model)
