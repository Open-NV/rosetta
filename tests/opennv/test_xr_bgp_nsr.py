import pytest

from opennv_rosetta.bgp import parse_process_setting, process_lines, validate_bgp
from opennv_rosetta.model import ConfigError


def round_trip(command):
    config = {"local-as": 64512}
    setting = parse_process_setting("iosxr", command)
    if setting is None:
        raise ConfigError("Unknown IOS XR BGP process command")
    config.update(setting)
    bgp = {"config": config}
    validate_bgp(bgp)
    rendered = process_lines("iosxr", config)
    assert len(rendered) == 1
    assert parse_process_setting("iosxr", rendered[0].strip()) == setting
    return bgp, rendered


def test_nsr_disable_round_trip():
    bgp, lines = round_trip("nsr disable")
    assert bgp["config"]["iosxr-nsr-disabled"] is True
    assert lines == [" nsr disable"]


def test_explicit_nsr_reenable_round_trip():
    bgp, lines = round_trip("no nsr disable")
    assert bgp["config"]["iosxr-nsr-disabled"] is False
    assert lines == [" no nsr disable"]


def test_nsr_is_not_enabled_by_absence_of_setting():
    assert process_lines("iosxr", {"local-as": 64512}) == []


@pytest.mark.parametrize(
    "command",
    [
        "nsr",
        "no nsr",
        "nsr disable extra",
        "NSR disable",
        "nsr  disable",
    ],
)
def test_unknown_or_noncanonical_nsr_commands_fail_closed(command):
    assert parse_process_setting("iosxr", command) is None
    with pytest.raises(ConfigError, match="Unknown IOS XR"):
        round_trip(command)


def test_nsr_command_is_not_accepted_for_another_platform():
    assert parse_process_setting("iosxe", "nsr disable") is None
    with pytest.raises(ConfigError):
        process_lines("iosxe", {"iosxr-nsr-disabled": True})


@pytest.mark.parametrize("value", [0, 1, "true", None, [], {}])
def test_nsr_model_value_requires_a_strict_boolean(value):
    bgp = {"config": {"local-as": 64512, "iosxr-nsr-disabled": value}}
    with pytest.raises(ConfigError, match="boolean"):
        validate_bgp(bgp)
    with pytest.raises(ConfigError, match="boolean"):
        process_lines("iosxr", bgp["config"])


def test_nsr_state_does_not_alias_graceful_restart():
    bgp, lines = round_trip("nsr disable")
    assert "iosxr-graceful-restart" not in bgp["config"]
    assert lines == [" nsr disable"]
