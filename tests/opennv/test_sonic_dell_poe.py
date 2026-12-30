"""Fixture-backed safety checks for the Dell Enterprise SONiC PoE subset."""

import json
from pathlib import Path

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.sonic_dell_poe import ROOT, parse, render, validate

FIXTURE = Path(__file__).parents[2] / "fixtures/distribution/sonic-dell-poe.json"


def cases():
    return json.loads(FIXTURE.read_text())


@pytest.mark.parametrize("row", cases(), ids=lambda row: row["id"])
def test_dell_poe_fixture_round_trips(row):
    got = parse(row["native"])
    assert got == row["expected"]
    assert row["native"] == render(row["expected"]).rstrip("\n")
    assert parse(render(got)) == got
    assert row["profile"] == "dell-enterprise"
    assert "Dell Enterprise SONiC" in row["scope"]


def test_native_fixture_contains_cli_not_config_db():
    for row in cases():
        assert "CONFIG_DB" not in row["native"]
        assert not row["native"].endswith("\n")


@pytest.mark.parametrize(
    "text",
    [
        "poe power management dynamic\npoe power management class",
        "interface Eth 01/1\n poe disable\n exit",
        "interface Eth 1/1\n poe detection legacy\n exit",
        "interface Eth 1/1\n poe priority urgent\n exit",
        "interface Eth 1/1\n poe disable\n poe priority high\n exit",
        "interface Eth 1/1\n poe disable\n",
        "interface Eth 1/1\n poe disable\n exit\ninterface Eth 1/1\n no poe disable\n exit",
        "poe power management dynamic\nno poe disable",
    ],
)
def test_parser_rejects_unsupported_or_ambiguous_input(text):
    with pytest.raises(ConfigError):
        parse(text)


def test_enable_and_disable_are_explicit_reversible_states():
    enabled = parse("interface Eth 1/1\n no poe disable\n exit")
    disabled = parse("interface Eth 1/1\n poe disable\n exit")
    assert enabled[ROOT]["port"][0]["enabled"] is True
    assert disabled[ROOT]["port"][0]["enabled"] is False
    assert " no poe disable\n" in render(enabled)
    assert " poe disable\n" in render(disabled)


def test_omitted_global_and_enable_fields_stay_omitted():
    candidate = parse("interface Eth 1/12\n poe priority low\n exit")
    assert "power-management" not in candidate[ROOT]
    assert "enabled" not in candidate[ROOT]["port"][0]
    assert render(candidate) == "interface Eth 1/12\n poe priority low\n exit\n"


@pytest.mark.parametrize(
    "text",
    [
        "",
        "interface Eth 1/1\n exit",
        "interface Eth 1/1\n poe priority low\n poe priority high\n exit",
        "interface Eth 1/1\n poe detection dot3bt\n poe detection dot3bt+legacy\n exit",
        "poe power management dynamic\npoe power management dynamic",
    ],
)
def test_no_effective_or_duplicate_configuration_is_rejected(text):
    with pytest.raises(ConfigError):
        parse(text)


@pytest.mark.parametrize(
    "text",
    [
        "interface Eth 0/1\n poe disable\n exit",
        "interface Eth 1/0\n poe disable\n exit",
        "interface Eth 1000/1\n poe disable\n exit",
        "interface Eth 1/1/1/1\n poe disable\n exit",
        "interface Ethernet1/1\n poe disable\n exit",
        "interface Eth 1/1-1/2\n poe disable\n exit",
    ],
)
def test_invalid_interface_identifiers_and_ranges_fail_closed(text):
    with pytest.raises(ConfigError):
        parse(text)


@pytest.mark.parametrize(
    "text",
    [
        "poe reset Eth 1/1",
        "clear poe counters Eth 1/1",
        "show poe",
        "interface Eth 1/1\n poe power limit 30\n exit",
        "interface Eth 1/1\n poe power 30000\n exit",
        "interface Eth 1/1\n poe disable range Eth 1/2-1/4\n exit",
        "interface Eth 1/1\n no poe priority low\n exit",
        "no poe power management",
        "poe power management dyna",
        "interface Eth 1/1\n poe pri high\n exit",
    ],
)
def test_operational_range_and_watt_commands_are_not_configuration_forms(text):
    with pytest.raises(ConfigError):
        parse(text)


def test_rejects_model_coercion_unknown_fields_and_capacity_overflow():
    candidate = parse("interface Eth 1/1\n poe disable\n exit")
    candidate[ROOT]["port"][0]["enabled"] = "false"
    with pytest.raises(ConfigError):
        validate(candidate)

    candidate = parse("interface Eth 1/1\n poe disable\n exit")
    candidate[ROOT]["unexpected"] = True
    with pytest.raises(ConfigError):
        validate(candidate)

    lines = []
    for number in range(1, 66):
        lines.extend((f"interface Eth 1/{number}", " poe disable", " exit"))
    with pytest.raises(ConfigError):
        parse("\n".join(lines))
