import pytest

from opennv_rosetta.cisco_carrier import (
    Projection,
    interface_commands,
    render,
    validate,
    validate_device,
)
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect


def project(profile, source):
    projection = Projection(profile)
    for statement in inspect(profile, source).statements:
        projection.consume(statement)
    return projection.data()


def test_conventional_ios_seconds_and_explicit_milliseconds_round_trip():
    data = project(
        "ios",
        "interface GigabitEthernet1/0/1\n carrier-delay 0\n"
        "interface FastEthernet0/0\n carrier-delay msec 1000\n"
        "interface GigabitEthernet2\n carrier-delay 3\n",
    )
    assert data == {
        "profile": "ios",
        "interface": [
            {
                "name": "FastEthernet0/0",
                "timer": [{"direction": "both", "unit": "milliseconds", "value": 1000}],
            },
            {
                "name": "GigabitEthernet1/0/1",
                "timer": [{"direction": "both", "unit": "seconds", "value": 0}],
            },
            {
                "name": "GigabitEthernet2",
                "timer": [{"direction": "both", "unit": "seconds", "value": 3}],
            },
        ],
    }
    assert project("ios", render("ios", data)) == data


def test_iosxe_asymmetric_directions_render_independently():
    data = project(
        "iosxe",
        "interface GigabitEthernet1/0/1\n carrier-delay up msec 0\n carrier-delay down 2\n",
    )
    assert data["interface"][0]["timer"] == [
        {"direction": "down", "unit": "seconds", "value": 2},
        {"direction": "up", "unit": "milliseconds", "value": 0},
    ]
    assert interface_commands("iosxe", data)["GigabitEthernet1/0/1"] == [
        "carrier-delay down 2",
        "carrier-delay up msec 0",
    ]
    assert project("iosxe", render("iosxe", data)) == data


@pytest.mark.parametrize(
    "profile,source",
    [
        ("ios", "interface GigabitEthernet1/0/1\n carrier-delay up 1\n"),
        ("ios", "interface GigabitEthernet1/0/1\n carrier-delay 1\n carrier-delay down 1\n"),
        ("iosxe", "interface GigabitEthernet1/0/1\n carrier-delay up 1\n carrier-delay 1\n"),
        ("iosxe", "interface GigabitEthernet1/0/1\n carrier-delay up 1\n carrier-delay up 2\n"),
        ("ios", "interface GigabitEthernet1/0/1\n carrier-delay 61\n"),
        ("iosxe", "interface GigabitEthernet1/0/1\n carrier-delay msec 1001\n"),
        ("ios", "interface GigabitEthernet1/0/1\n carrier-delay msec -1\n"),
    ],
)
def test_invalid_conflicting_or_out_of_range_commands_fail(profile, source):
    with pytest.raises(ConfigError):
        project(profile, source)


def test_track_stanza_carrier_delay_is_not_claimed():
    projection = Projection("ios")
    for statement in inspect(
        "ios", "track 1 interface GigabitEthernet1/0/1 line-protocol\n carrier-delay\n"
    ).statements:
        assert projection.consume(statement) is False
    assert projection.data() is None


def test_validate_device_requires_unambiguous_declared_physical_ethernet():
    data = project("ios", "interface GigabitEthernet1/0/1\n carrier-delay 2\n")
    validate_device(
        data, {"interfaces": {"interface": [{"name": "GigabitEthernet1/0/1", "config": {}}]}}
    )
    with pytest.raises(ConfigError):
        validate_device(data, {"interfaces": {"interface": []}})
    with pytest.raises(ConfigError):
        validate_device(
            data,
            {
                "interfaces": {
                    "interface": [
                        {"name": "GigabitEthernet1/0/1", "config": {}},
                        {"name": "gigabitethernet1/0/1", "config": {}},
                    ]
                }
            },
        )


def test_data_validation_rejects_mixed_timer_directions():
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "iosxe",
                "interface": [
                    {
                        "name": "GigabitEthernet1/0/1",
                        "timer": [
                            {"direction": "both", "unit": "seconds", "value": 1},
                            {"direction": "up", "unit": "seconds", "value": 2},
                        ],
                    }
                ],
            }
        )
