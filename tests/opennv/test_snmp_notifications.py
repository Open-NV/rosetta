from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.snmp_notifications import Projection, render, validate


def consume(profile, native):
    projection = Projection(profile)
    for statement in inspect(profile, native).statements:
        projection.consume(statement)
    return projection


@pytest.mark.parametrize(
    "profile,native,expected",
    [
        (
            "ios",
            "snmp-server enable traps envmon fan shutdown status supply temperature\n",
            {
                "profile": "ios",
                "notification-group": [
                    {
                        "family": "envmon",
                        "scope": "selected",
                        "event": ["fan", "shutdown", "status", "supply", "temperature"],
                    }
                ],
            },
        ),
        (
            "iosxe",
            "snmp-server enable traps envmon fan\nsnmp-server enable traps envmon temperature\n",
            {
                "profile": "iosxe",
                "notification-group": [
                    {"family": "envmon", "scope": "selected", "event": ["fan", "temperature"]}
                ],
            },
        ),
        (
            "nxos",
            "snmp-server enable traps entity entity_fan_status_change entity_module_inserted\n",
            {
                "profile": "nxos",
                "notification-group": [
                    {
                        "family": "entity",
                        "scope": "selected",
                        "event": ["entity_fan_status_change", "entity_module_inserted"],
                    }
                ],
            },
        ),
        (
            "nxos",
            "snmp-server enable traps entity\n",
            {"profile": "nxos", "notification-group": [{"family": "entity", "scope": "all"}]},
        ),
        (
            "iosxr",
            "snmp-server traps sensor\n",
            {"profile": "iosxr", "notification-group": [{"family": "sensor", "scope": "all"}]},
        ),
        (
            "iosxr",
            "snmp-server traps entity\nsnmp-server traps sensor\n",
            {
                "profile": "iosxr",
                "notification-group": [
                    {"family": "entity", "scope": "all"},
                    {"family": "sensor", "scope": "all"},
                ],
            },
        ),
        (
            "eos",
            "snmp-server enable traps entity\n",
            {"profile": "eos", "notification-group": [{"family": "entity", "scope": "all"}]},
        ),
    ],
)
def test_documented_forms_round_trip(profile, native, expected):
    projection = consume(profile, native)
    assert projection.data() == expected
    output = render(profile, expected)
    assert consume(profile, output).data() == expected


@pytest.mark.parametrize("profile", ["ios", "iosxe", "nxos", "iosxr"])
def test_existing_environmental_hardware_case_is_accepted(profile):
    root = Path(__file__).resolve().parents[2]
    cases = json.loads((root / "fixtures/hardware" / f"{profile}.json").read_text())
    rows = [row for row in cases if row.get("feature") == "Environmental alarms"]
    assert rows
    for row in rows:
        assert consume(profile, row["native"]).data()


@pytest.mark.parametrize(
    "profile,native",
    [
        ("ios", "snmp-server enable traps\n"),
        ("ios", "no snmp-server enable traps envmon\n"),
        ("iosxr", "no snmp-server traps sensor\n"),
        ("eos", "default snmp-server enable traps entity\n"),
        ("ios", "snmp-server enable traps envmon unknown\n"),
        ("ios", "snmp-server enable traps entity entity_fan_status_change\n"),
        ("iosxe", "snmp-server enable traps envmon temperature temperature\n"),
        ("nxos", "snmp-server enable traps entity fan\n"),
        (
            "nxos",
            "snmp-server enable traps entity entity_power_out_change entity_power_out_change\n",
        ),
        (
            "nxos",
            "snmp-server enable traps entity\nsnmp-server enable traps entity entity_fan_status_change\n",
        ),
        ("iosxr", "snmp-server enable traps sensor\n"),
        ("iosxr", "snmp-server traps\n"),
        ("eos", "snmp-server enable traps\nsnmp-server enable traps entity\n"),
        ("eos", "snmp-server enable traps lldp\n"),
    ],
)
def test_broad_wrong_profile_or_ambiguous_forms_fail_closed(profile, native):
    with pytest.raises(ConfigError):
        consume(profile, native)


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "ios", "notification-group": []},
        {"profile": "ios", "notification-group": [{"family": "envmon", "scope": "selected"}]},
        {
            "profile": "ios",
            "notification-group": [{"family": "envmon", "scope": "all", "event": []}],
        },
        {"profile": "ios", "notification-group": [{"family": "sensor", "scope": "all"}]},
        {
            "profile": "nxos",
            "notification-group": [{"family": "entity", "scope": "selected", "event": []}],
        },
        {
            "profile": "iosxr",
            "notification-group": [{"family": "sensor", "scope": "selected", "event": ["sensor"]}],
        },
        {
            "profile": "eos",
            "notification-group": [
                {"family": "entity", "scope": "all"},
                {"family": "entity", "scope": "all"},
            ],
        },
    ],
)
def test_invalid_typed_data_fails_closed(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_render_rejects_profile_rebinding():
    data = {"profile": "nxos", "notification-group": [{"family": "entity", "scope": "all"}]}
    with pytest.raises(ConfigError):
        render("eos", data)


@pytest.mark.parametrize(
    "profile, selection",
    [
        ("ios", "snmp-server enable traps envmon temperature fan"),
        ("iosxe", "snmp-server enable traps envmon supply\nsnmp-server enable traps envmon fan"),
        (
            "nxos",
            "snmp-server enable traps entity entity_power_status_change entity_module_inserted",
        ),
        ("iosxr", "snmp-server traps entity\nsnmp-server traps sensor"),
        ("eos", "snmp-server enable traps entity"),
    ],
)
def test_notification_groups_roundtrip_alongside_location_without_receivers(profile, selection):
    from opennv_rosetta import parse, translate

    model = parse(profile, "snmp-server location Hall 3\n" + selection + "\n")
    output = translate(profile, model)
    assert "snmp-server location Hall 3" in output and "snmp-server host" not in output
    assert parse(profile, output) == model
