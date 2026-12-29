"""Bounded classic IOS and autonomous XE NBAR discovery checks."""

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.nbar import KEY, consume, lines, validate_interface


def project(platform, native):
    interfaces = {}
    for statement in inspect(platform, native).statements:
        if statement.command.startswith("interface ") and not statement.parents:
            interfaces[statement.command[10:]] = {"name": statement.command[10:]}
        consume(platform, statement, interfaces)
    return interfaces


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_enable_and_explicit_disable_round_trip(platform):
    for command, expected in (
        ("ip nbar protocol-discovery", True),
        ("no ip nbar protocol-discovery", False),
    ):
        native = f"interface GigabitEthernet0/2\n {command}\n"
        (row,) = list(project(platform, native).values())
        config = row
        assert config[KEY] is expected
        assert lines(platform, row["name"], config) == [command]
        assert project(
            platform, f"interface {row['name']}\n {lines(platform, row['name'], config)[0]}\n"
        ) == {row["name"]: {"name": row["name"], KEY: expected}}


def test_hardware_example_is_an_interface_scoped_candidate():
    native = "interface GigabitEthernet0/2\n ip nbar protocol-discovery\n"
    rows = project("ios", native)
    assert rows["GigabitEthernet0/2"][KEY] is True
    validate_interface("ios", "GigabitEthernet0/2", rows["GigabitEthernet0/2"])


def test_nbar_line_preserves_existing_interface_config_and_default_state():
    enabled = {"name": "GigabitEthernet0/2", "description": "LAN", KEY: True}
    assert lines("iosxe", enabled["name"], enabled) == ["ip nbar protocol-discovery"]
    assert lines("ios", "GigabitEthernet0/3", {"name": "GigabitEthernet0/3"}) == []


def test_duplicate_or_conflicting_discovery_lines_reject():
    with pytest.raises(ConfigError):
        project(
            "ios",
            "interface GigabitEthernet0/2\n ip nbar protocol-discovery\n no ip nbar protocol-discovery\n",
        )
    with pytest.raises(ConfigError):
        project(
            "iosxe",
            "interface GigabitEthernet0/2\n ip nbar protocol-discovery\n ip nbar protocol-discovery\n",
        )


@pytest.mark.parametrize(
    "command",
    [
        "ip nbar protocol-discovery ipv4",
        "ip nbar protocol-discovery ipv6",
        "ip nbar protocol-discovery unsupported",
    ],
)
def test_unqualified_command_subset_rejects_keywords(command):
    with pytest.raises(ConfigError):
        project("ios", f"interface GigabitEthernet0/2\n {command}\n")


@pytest.mark.parametrize(
    "header", ["Loopback0", "Port-channel1", "GigabitEthernet0/2.10", "Vlan10"]
)
def test_nonphysical_ethernet_interfaces_are_out_of_scope(header):
    with pytest.raises(ConfigError):
        project("ios", f"interface {header}\n ip nbar protocol-discovery\n")


def test_other_profiles_are_not_claimed():
    interfaces = {"GigabitEthernet0/2": {"name": "GigabitEthernet0/2"}}
    statement = inspect(
        "iosxr", "interface GigabitEthernet0/2\n ip nbar protocol-discovery\n"
    ).statements[1]
    assert consume("iosxr", statement, interfaces) is False


def test_invalid_typed_state_rejects():
    with pytest.raises(ConfigError):
        validate_interface("ios", "Loopback0", {KEY: True})
    with pytest.raises(ConfigError):
        validate_interface("iosxe_sdwan", "GigabitEthernet0/2", {KEY: True})
    with pytest.raises(ConfigError):
        validate_interface("iosxe", "GigabitEthernet0/2", {KEY: 1})
