import pytest

from opennv_rosetta.lacp import (
    consume,
    global_command,
    global_lines,
    lines,
    validate_interface,
    validate_system,
)
from opennv_rosetta.model import ConfigError


@pytest.mark.parametrize("profile", ["ios", "iosxe", "nxos"])
def test_global_system_priority_round_trip(profile):
    system = {}
    assert global_command(profile, "lacp system-priority 123", system)
    assert system == {"lacp": {"profile": profile, "system-priority": 123}}
    validate_system(system)
    assert global_lines(profile, system) == ["lacp system-priority 123"]


def test_unrelated_global_command_is_not_consumed():
    assert global_command("iosxe", "lacp rate fast", {}) is False
    assert global_command("iosxe_sdwan", "lacp system-priority 1", {}) is False


@pytest.mark.parametrize("profile", ["ios", "iosxe", "nxos"])
def test_member_priority_and_rate_round_trip(profile):
    port = "Ethernet1/1" if profile == "nxos" else "GigabitEthernet1/0/1"
    config = {"channel-group": {"id": 7, "mode": "active"}}
    assert consume(profile, port, "lacp port-priority 1000", config)
    assert consume(profile, port, "lacp rate fast", config)
    expected = {"profile": profile, "port-priority": 1000, "rate": "fast"}
    assert config["lacp"] == expected
    validate_interface(port, config)
    assert lines(profile, port, config) == [
        "lacp port-priority 1000",
        "lacp rate fast",
    ]


def test_iosxe_normal_rate_and_ios_nxos_restrictions():
    ios_config = {}
    assert consume("ios", "GigabitEthernet1/0/1", "lacp rate normal", ios_config)
    assert lines("ios", "GigabitEthernet1/0/1", ios_config) == ["lacp rate normal"]
    with pytest.raises(ConfigError):
        consume("nxos", "Ethernet1/1", "lacp rate normal", {})
    with pytest.raises(ConfigError):
        consume("ios", "Port-channel7", "lacp max-bundle 2", {})


@pytest.mark.parametrize(
    ("profile", "name", "commands", "expected"),
    [
        (
            "ios",
            "Port-channel7",
            ["port-channel min-links 2"],
            ["port-channel min-links 2"],
        ),
        (
            "iosxe",
            "Port-channel7",
            ["port-channel min-links 3", "lacp max-bundle 8"],
            ["port-channel min-links 3", "lacp max-bundle 8"],
        ),
        (
            "nxos",
            "port-channel7",
            ["lacp min-links 2", "lacp max-bundle 8", "no lacp suspend-individual"],
            ["lacp min-links 2", "lacp max-bundle 8", "no lacp suspend-individual"],
        ),
    ],
)
def test_aggregate_controls_round_trip(profile, name, commands, expected):
    config = {}
    for command in commands:
        assert consume(profile, name, command, config)
    validate_interface(name, config)
    assert lines(profile, name, config) == expected


def test_nxos_suspend_default_can_be_explicitly_restored():
    config = {}
    assert consume("nxos", "port-channel8", "lacp suspend-individual", config)
    assert lines("nxos", "port-channel8", config) == ["lacp suspend-individual"]


def test_nxos_minimum_links_accepts_documented_one_link_threshold():
    config = {}
    consume("nxos", "port-channel8", "lacp min-links 1", config)
    validate_interface("port-channel8", config)
    assert lines("nxos", "port-channel8", config) == ["lacp min-links 1"]


@pytest.mark.parametrize(
    "profile,name,command",
    [
        ("iosxe", "GigabitEthernet1/0/1", "port-channel min-links 2"),
        ("nxos", "Ethernet1/1", "lacp min-links 2"),
        ("ios", "Port-channel9", "lacp suspend-individual"),
        ("iosxe", "Port-channel9", "no lacp suspend-individual"),
        ("nxos", "Port-channel9", "lacp port-priority 1"),
    ],
)
def test_wrong_platform_or_scope_fails(profile, name, command):
    with pytest.raises(ConfigError):
        consume(profile, name, command, {})


@pytest.mark.parametrize(
    "profile,name,command",
    [
        ("ios", "Port-channel7", "port-channel min-links 1"),
        ("ios", "Port-channel7", "port-channel min-links 9"),
        ("iosxe", "Port-channel129", "port-channel min-links 5"),
        ("nxos", "Port-channel7", "lacp min-links 33"),
        ("nxos", "Port-channel7", "lacp max-bundle 33"),
        ("iosxe", "Port-channel7", "lacp max-bundle 17"),
        ("iosxe", "Port-channel7", "port-channel min-links nope"),
    ],
)
def test_release_documented_bounds_and_malformed_values(profile, name, command):
    with pytest.raises(ConfigError):
        consume(profile, name, command, {})


def test_minimum_must_be_lower_than_max_bundle():
    config = {}
    consume("iosxe", "Port-channel7", "port-channel min-links 4", config)
    consume("iosxe", "Port-channel7", "lacp max-bundle 4", config)
    with pytest.raises(ConfigError):
        validate_interface("Port-channel7", config)


def test_static_channel_member_rejects_active_lacp_controls():
    config = {"channel-group": {"id": 7, "mode": "on"}}
    consume("iosxe", "GigabitEthernet1/0/1", "lacp rate fast", config)
    with pytest.raises(ConfigError):
        validate_interface("GigabitEthernet1/0/1", config)


def test_missing_membership_is_a_valid_interface_fragment():
    config = {}
    consume("iosxe", "GigabitEthernet1/0/1", "lacp port-priority 200", config)
    validate_interface("GigabitEthernet1/0/1", config)


def test_duplicate_controls_and_mixed_profiles_fail_closed():
    config = {}
    consume("iosxe", "GigabitEthernet1/0/1", "lacp rate fast", config)
    with pytest.raises(ConfigError):
        consume("iosxe", "GigabitEthernet1/0/1", "lacp rate normal", config)
    with pytest.raises(ConfigError):
        consume("nxos", "GigabitEthernet1/0/1", "lacp port-priority 10", config)


def test_render_profile_must_match():
    system = {"lacp": {"profile": "ios", "system-priority": 10}}
    with pytest.raises(ConfigError):
        global_lines("iosxe", system)
    config = {"lacp": {"profile": "ios", "port-priority": 10}}
    with pytest.raises(ConfigError):
        lines("iosxe", "GigabitEthernet1/0/1", config)


def test_validation_rejects_wrong_types_and_fields():
    with pytest.raises(ConfigError):
        validate_system({"lacp": {"profile": "iosxe", "system-priority": True}})
    with pytest.raises(ConfigError):
        validate_interface("Port-channel1", {"lacp": {"profile": "iosxe", "min-links": True}})
    with pytest.raises(ConfigError):
        validate_interface("Port-channel1", {"lacp": {"profile": "ios", "max-bundle": 2}})
