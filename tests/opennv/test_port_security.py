"""Strict Ethernet interface port-security projection tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.port_security import consume, lines, validate

FIXTURE_CASES = [
    ("ios", "ios-port-security", "GigabitEthernet1/0/10"),
    ("iosxe", "iosxe-port-security-sticky", "GigabitEthernet1/0/16"),
    ("iosxe_sdwan", "iosxe-sdwan-port-protection", "GigabitEthernet0/1/3"),
    ("eos", "eos-port-security", "Ethernet12"),
    ("nxos", "nxos-port-security", "Ethernet1/10"),
]


def _project(profile: str, name: str, commands: list[str], config: dict | None = None) -> dict:
    result = config if config is not None else {"name": name, "mode": "access"}
    for command in commands:
        assert consume(profile, name, command, result)
    validate(name, result)
    return result


@pytest.mark.parametrize(("profile", "case_id", "name"), FIXTURE_CASES)
def test_existing_research_port_security_cases_round_trip(
    profile: str, case_id: str, name: str
) -> None:
    path = Path(__file__).parents[2] / "fixtures/research" / f"{profile}.json"
    native = next(row["native"] for row in json.loads(path.read_text()) if row["id"] == case_id)
    commands = [
        line.strip()
        for line in native.splitlines()
        if line.strip().startswith("switchport port-security")
    ]
    config = _project(profile, name, commands)
    assert lines(profile, name, config) == commands


@pytest.mark.parametrize(
    ("profile", "case_id"), [(profile, case_id) for profile, case_id, _ in FIXTURE_CASES]
)
def test_integrated_model_round_trips_existing_cases(profile: str, case_id: str) -> None:
    path = Path(__file__).parents[2] / "fixtures/research" / f"{profile}.json"
    native = next(row["native"] for row in json.loads(path.read_text()) if row["id"] == case_id)
    model = parse(profile, native)
    rendered = translate(profile, model)
    assert parse(profile, rendered) == model
    assert "switchport port-security" in rendered


def test_ios_preserves_limit_and_violation_order() -> None:
    name = "GigabitEthernet1/0/10"
    commands = [
        "switchport port-security",
        "switchport port-security violation restrict",
        "switchport port-security maximum 2",
    ]
    config = _project("ios", name, commands)
    assert config["port-security"]["command-order"] == ["enable", "violation", "maximum"]
    assert lines("ios", name, config) == commands


def test_managed_xe_accepts_only_qualified_enable_and_sticky_forms() -> None:
    name = "GigabitEthernet0/1/3"
    config = _project(
        "iosxe_sdwan",
        name,
        [
            "switchport port-security",
            "switchport port-security mac-address sticky",
        ],
    )
    assert lines("iosxe_sdwan", name, config) == [
        "switchport port-security",
        "switchport port-security mac-address sticky",
    ]
    for command in (
        "switchport port-security maximum 2",
        "switchport port-security violation restrict",
    ):
        with pytest.raises(ConfigError):
            _project("iosxe_sdwan", name, ["switchport port-security", command])


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("switchport port-security maximum 2", "switchport port-security maximum 2"),
        (
            "switchport port-security mac-address maximum 2",
            "switchport port-security mac-address maximum 2",
        ),
    ],
)
def test_eos_documented_maximum_forms_are_preserved(command: str, expected: str) -> None:
    name = "Ethernet12"
    config = _project("eos", name, ["switchport port-security", command])
    assert lines("eos", name, config) == ["switchport port-security", expected]


def test_eos_protect_log_action_is_distinct() -> None:
    name = "Ethernet12"
    commands = [
        "switchport port-security",
        "switchport port-security violation protect log",
    ]
    config = _project("eos", name, commands)
    assert config["port-security"]["violation"] == "protect"
    assert config["port-security"]["violation-log"] is True
    assert lines("eos", name, config) == commands


def test_nxos_sticky_syntax_and_restrict_mode() -> None:
    name = "Ethernet1/10"
    commands = [
        "switchport port-security",
        "switchport port-security mac sticky",
        "switchport port-security violation restrict",
    ]
    config = _project("nxos", name, commands)
    assert lines("nxos", name, config) == commands


@pytest.mark.parametrize(
    "command",
    [
        "switchport port-security maximum 0",
        "switchport port-security maximum 65",
        "switchport port-security maximum 02",
        "switchport port-security violation invalid",
        "switchport port-security mac-address sticky extra",
        "switchport port-security mac sticky",
    ],
)
def test_invalid_ios_commands_reject(command: str) -> None:
    with pytest.raises(ConfigError):
        _project("ios", "GigabitEthernet1/0/10", ["switchport port-security", command])


def test_dependent_settings_before_enable_and_duplicates_reject() -> None:
    name = "GigabitEthernet1/0/10"
    with pytest.raises(ConfigError):
        consume("ios", name, "switchport port-security maximum 2", {})
    config = _project(
        "ios", name, ["switchport port-security", "switchport port-security maximum 2"]
    )
    with pytest.raises(ConfigError):
        consume("ios", name, "switchport port-security maximum 3", config)
    with pytest.raises(ConfigError):
        consume("ios", name, "switchport port-security", config)


def test_cross_profile_wrong_parent_and_routed_interface_reject() -> None:
    config = _project("ios", "GigabitEthernet1/0/10", ["switchport port-security"])
    with pytest.raises(ConfigError):
        lines("iosxe", "GigabitEthernet1/0/10", config)
    with pytest.raises(ConfigError):
        consume("ios", "Port-channel1", "switchport port-security", {})
    config["routed"] = True
    with pytest.raises(ConfigError):
        validate("GigabitEthernet1/0/10", config)


@pytest.mark.parametrize(
    "row",
    [
        {"profile": "ios", "enabled": True},
        {
            "profile": "ios",
            "enabled": True,
            "command-order": ["maximum", "enable"],
            "maximum": 2,
        },
        {
            "profile": "ios",
            "enabled": True,
            "command-order": ["enable", "maximum"],
            "maximum": True,
        },
        {
            "profile": "iosxe_sdwan",
            "enabled": True,
            "command-order": ["enable", "violation"],
            "violation": "restrict",
        },
        {
            "profile": "eos",
            "enabled": True,
            "command-order": ["enable", "maximum"],
            "maximum": 2,
            "maximum-form": "plain",
            "extra": "ignored?",
        },
    ],
)
def test_invalid_typed_data_rejects(row: dict) -> None:
    with pytest.raises(ConfigError):
        validate("Ethernet1", {"port-security": row})


def test_non_string_profile_rejects_as_configuration_error() -> None:
    with pytest.raises(ConfigError):
        validate("Ethernet1", {"port-security": {"profile": [], "enabled": True}})


def test_unrelated_commands_are_not_consumed() -> None:
    assert not consume("ios", "GigabitEthernet1/0/10", "switchport mode access", {})


@pytest.mark.parametrize("suffix", ["protect", "protect log"])
def test_eos_compact_protect_enables_without_inserting_a_command(suffix):
    commands = [
        "switchport port-security violation " + suffix,
        "switchport port-security mac-address maximum 2",
    ]
    config = _project("eos", "Ethernet2", commands)
    assert config["port-security"]["enabled"] is True
    assert config["port-security"]["command-order"] == ["violation", "maximum"]
    assert lines("eos", "Ethernet2", config) == commands
    with pytest.raises(ConfigError):
        consume("eos", "Ethernet2", "switchport port-security", config)
    with pytest.raises(ConfigError):
        consume("eos", "Ethernet2", commands[0], config)


@pytest.mark.parametrize("profile", ["ios", "iosxe", "iosxe_sdwan", "nxos"])
def test_implicit_protect_enable_is_eos_only(profile):
    with pytest.raises(ConfigError):
        consume(profile, "Ethernet2", "switchport port-security violation protect", {})


@pytest.mark.parametrize(
    "setting", ["maximum 2", "mac-address maximum 2", "violation restrict", "violation shutdown"]
)
def test_eos_other_settings_cannot_imply_enablement(setting):
    with pytest.raises(ConfigError):
        consume("eos", "Ethernet2", "switchport port-security " + setting, {})
