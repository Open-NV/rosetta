from types import SimpleNamespace

import pytest

from opennv_rosetta.eos_counters import Projection, render, validate
from opennv_rosetta.model import ConfigError


def stmt(command, *parents):
    return SimpleNamespace(command=command, parents=parents)


def test_ingress_and_egress_layer3_round_trip():
    commands = [
        "hardware counter feature ip in layer3",
        "hardware counter feature ip out layer3",
    ]
    projection = Projection("eos")
    for command in commands:
        assert projection.consume(stmt(command))
    data = projection.data()
    assert data == {
        "profile": "eos",
        "ip-layer3": [
            {"direction": "in", "enabled": True},
            {"direction": "out", "enabled": True},
        ],
    }
    assert render("eos", data) == "\n".join(commands) + "\n"


@pytest.mark.parametrize("direction", ["in", "out"])
def test_no_form_is_preserved(direction):
    command = f"no hardware counter feature ip {direction} layer3"
    projection = Projection("eos")
    assert projection.consume(stmt(command))
    assert projection.data()["ip-layer3"] == [{"direction": direction, "enabled": False}]
    assert render("eos", projection.data()) == command + "\n"


def test_other_counter_families_are_unowned():
    projection = Projection("eos")
    assert not projection.consume(stmt("hardware counter feature subinterface in"))
    assert not projection.consume(stmt("hardware counter feature vlan-interface out"))
    assert projection.data() is None


@pytest.mark.parametrize(
    "command",
    [
        "hardware counter feature ip",
        "hardware counter feature ip layer3 in",
        "hardware counter feature ip in",
        "hardware counter feature ip in layer3 extra",
        "default hardware counter feature ip in layer3",
        "hardware counter feature ip in layer3 out",
    ],
)
def test_malformed_or_unmodeled_ip_layer3_forms_fail_closed(command):
    with pytest.raises(ConfigError):
        Projection("eos").consume(stmt(command))


def test_scoped_command_is_rejected():
    with pytest.raises(ConfigError):
        Projection("eos").consume(
            stmt("hardware counter feature ip in layer3", "interface Ethernet1")
        )


def test_duplicate_direction_is_rejected_even_if_identical():
    projection = Projection("eos")
    assert projection.consume(stmt("hardware counter feature ip in layer3"))
    with pytest.raises(ConfigError):
        projection.consume(stmt("hardware counter feature ip in layer3"))


@pytest.mark.parametrize("profile", ["ios", "iosxe", "nxos", "sonic", "eos_sdwan"])
def test_wrong_profile_is_rejected(profile):
    with pytest.raises(ConfigError):
        Projection(profile)


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"profile": "eos", "ip-layer3": []},
        {"profile": "ios", "ip-layer3": [{"direction": "in", "enabled": True}]},
        {"profile": "eos", "ip-layer3": [{"direction": "sideways", "enabled": True}]},
        {"profile": "eos", "ip-layer3": [{"direction": "in", "enabled": 1}]},
        {"profile": "eos", "ip-layer3": [{"direction": "in", "enabled": True, "extra": 2}]},
        {
            "profile": "eos",
            "ip-layer3": [
                {"direction": "in", "enabled": True},
                {"direction": "in", "enabled": False},
            ],
        },
    ],
)
def test_direct_model_validation_rejects_invalid_data(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_cross_profile_render_is_rejected():
    data = {"profile": "eos", "ip-layer3": [{"direction": "in", "enabled": True}]}
    with pytest.raises(ConfigError):
        render("iosxe", data)
