import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.xr_bundle import interface_lines, parse_parent_setting, validate_interfaces


def parse_settings(name, commands):
    bundle = {"profile": "iosxr"}
    for command in commands:
        setting = parse_parent_setting(name, command)
        if setting is None:
            raise ConfigError("Unknown Bundle-Ether parent command")
        for key, value in setting.items():
            if key in bundle:
                raise ConfigError("Duplicate Bundle-Ether parent setting")
            bundle[key] = value
    return {"iosxr-bundle": bundle}


def test_parse_validate_and_render_mlacp_parent_settings():
    config = parse_settings(
        "Bundle-Ether10",
        [
            "mac-address 0200.0000.0011",
            "mlacp iccp-group 10",
            "mlacp port-priority 10",
            "bundle wait-while 100",
            "lacp switchover suppress-flaps 300",
        ],
    )
    validate_interfaces([{"name": "Bundle-Ether10", "config": config}])
    assert interface_lines("iosxr", "Bundle-Ether10", config) == [
        " mac-address 0200.0000.0011",
        " mlacp iccp-group 10",
        " mlacp port-priority 10",
        " bundle wait-while 100",
        " lacp switchover suppress-flaps 300",
    ]


@pytest.mark.parametrize(
    "command",
    [
        "mlacp iccp-group 0",
        "mlacp iccp-group 4294967296",
        "mlacp iccp-group 01",
        "mlacp port-priority 0",
        "mlacp port-priority 65536",
        "mlacp port-priority 010",
        "bundle wait-while 2001",
        "bundle wait-while 0100",
        "lacp switchover suppress-flaps 2001",
        "lacp switchover suppress-flaps 0300",
        "mac-address 0000.0000.0000",
        "mac-address 0300.0000.0011",
        "mac-address 0200.0000.001G",
        "mac-address 0200.0000.0011 extra",
    ],
)
def test_rejects_invalid_or_noncanonical_parent_values(command):
    with pytest.raises(ConfigError):
        parse_settings("Bundle-Ether10", [command])


def test_rejects_wrong_scope_and_unknown_command():
    assert parse_parent_setting("TenGigE0/0/0/0", "mlacp iccp-group 10") is None
    with pytest.raises(ConfigError, match="Unknown Bundle-Ether"):
        parse_settings("Bundle-Ether10", ["mlacp port-priority 10 extra"])


def test_rejects_bad_types_but_keeps_equal_timer_pair_for_review():
    config = {
        "iosxr-bundle": {
            "profile": "iosxr",
            "mlacp-iccp-group": True,
        }
    }
    with pytest.raises(ConfigError):
        validate_interfaces([{"name": "Bundle-Ether10", "config": config}])

    config = {
        "iosxr-bundle": {
            "profile": "iosxr",
            "wait-while": 300,
            "lacp-switchover-suppress-flaps": 300,
        }
    }
    validate_interfaces([{"name": "Bundle-Ether10", "config": config}])


def test_parent_settings_are_rejected_on_non_bundle_interfaces():
    config = {
        "iosxr-bundle": {
            "profile": "iosxr",
            "mlacp-iccp-group": 10,
        }
    }
    with pytest.raises(ConfigError):
        validate_interfaces([{"name": "TenGigE0/0/0/0", "config": config}])
    with pytest.raises(ConfigError):
        interface_lines("iosxr", "TenGigE0/0/0/0", config)
