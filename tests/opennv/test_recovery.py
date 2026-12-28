"""VyOS recovery settings remain typed, scoped, and explicit."""

from __future__ import annotations

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.device_check import check_device

RECOVERY = """set system config-management commit-revisions 25
set system config-management commit-confirm action reload
set system watchdog module softdog
set system watchdog timeout 45
set system watchdog shutdown-timeout 240
set system watchdog reboot-timeout 300
"""


def test_vyos_recovery_settings_parse_and_render_exactly():
    candidate = parse("vyos", RECOVERY)
    config = candidate[ROOT]["system"]["config"]
    assert config["vyos-commit-revisions"] == 25
    assert config["vyos-commit-confirm-action"] == "reload"
    assert config["vyos-watchdog"] == {
        "module": "softdog",
        "timeout": 45,
        "shutdown-timeout": 240,
        "reboot-timeout": 300,
    }
    rendered = translate("vyos", candidate)
    assert rendered == RECOVERY
    assert parse("vyos", rendered) == candidate


def test_vyos_recovery_boundaries_match_pinned_ranges():
    native = """set system config-management commit-revisions 65535
set system config-management commit-confirm action reboot
set system watchdog module iTCO_wdt
set system watchdog timeout 65535
set system watchdog shutdown-timeout 60
set system watchdog reboot-timeout 65535
"""
    config = parse("vyos", native)[ROOT]["system"]["config"]
    assert config["vyos-commit-revisions"] == 65535
    assert config["vyos-watchdog"] == {
        "module": "iTCO_wdt",
        "timeout": 65535,
        "shutdown-timeout": 60,
        "reboot-timeout": 65535,
    }


@pytest.mark.parametrize(
    "native",
    [
        "set system config-management commit-revisions 0\n",
        "set system config-management commit-revisions 65536\n",
        "set system config-management commit-revisions 01\n",
        "set system config-management commit-confirm action rollback\n",
        "set system watchdog timeout 0\n",
        "set system watchdog timeout 65536\n",
        "set system watchdog shutdown-timeout 59\n",
        "set system watchdog reboot-timeout 65536\n",
        "set system watchdog module bad.module\n",
        "set system watchdog module _softdog\n",
        "set system watchdog timeout 20 extra\n",
        "set system watchdog\n",
    ],
)
def test_invalid_or_malformed_vyos_recovery_native_is_rejected(native: str):
    with pytest.raises(ConfigError):
        parse("vyos", native)


@pytest.mark.parametrize(
    "native",
    [
        "set system config-management commit-revisions 10\n"
        "set system config-management commit-revisions 20\n",
        "set system config-management commit-confirm action reload\n"
        "set system config-management commit-confirm action reboot\n",
        "set system watchdog timeout 20\nset system watchdog timeout 30\n",
        "set system watchdog module softdog\nset system watchdog module iTCO_wdt\n",
    ],
)
def test_duplicate_vyos_recovery_fields_are_rejected(native: str):
    with pytest.raises(ConfigError):
        parse("vyos", native)


@pytest.mark.parametrize(
    "native",
    [
        "set system config-management commit-revisions 10\n",
        "set system config-management commit-confirm action reboot\n",
        "set system watchdog timeout 20\n",
    ],
)
def test_vyos_recovery_commands_fail_closed_on_other_profiles(native: str):
    with pytest.raises(ConfigError):
        parse("ios", native)


@pytest.mark.parametrize(
    "path,value",
    [
        (("vyos-commit-revisions",), 0),
        (("vyos-commit-revisions",), 65536),
        (("vyos-commit-revisions",), True),
        (("vyos-commit-confirm-action",), "rollback"),
        (("vyos-watchdog", "timeout"), 0),
        (("vyos-watchdog", "shutdown-timeout"), 59),
        (("vyos-watchdog", "reboot-timeout"), 65536),
        (("vyos-watchdog", "module"), "bad.module"),
        (("vyos-watchdog", "unsupported"), 1),
    ],
)
def test_preconstructed_recovery_data_is_revalidated(path, value):
    candidate = parse("vyos", "set system watchdog timeout 30\n")
    config = candidate[ROOT]["system"]["config"]
    target = config
    for component in path[:-1]:
        target = target.setdefault(component, {})
    target[path[-1]] = value
    with pytest.raises(ConfigError):
        translate("vyos", candidate)


def test_preconstructed_recovery_data_cannot_render_for_another_profile():
    candidate = parse("vyos", "set system config-management commit-revisions 10\n")
    with pytest.raises(ConfigError):
        translate("ios", candidate)


def test_recovery_settings_have_explicit_device_review_flags():
    report = check_device("vyos", RECOVERY)
    assert report.candidate.round_trip
    assert not report.passed_offline_checks
    assert report.candidate.issues == (
        "vyos-confirmed-commit-fallback-review-required",
        "vyos-watchdog-device-support-review-required",
    )


def test_watchdog_and_confirmed_fallback_flags_are_independent():
    watchdog = check_device("vyos", "set system watchdog module softdog\n")
    assert watchdog.candidate.issues == ("vyos-watchdog-device-support-review-required",)
    fallback = check_device("vyos", "set system config-management commit-confirm action reboot\n")
    assert fallback.candidate.issues == ("vyos-confirmed-commit-fallback-review-required",)


def test_partial_watchdog_configuration_preserves_only_explicit_fields():
    candidate = parse("vyos", "set system watchdog shutdown-timeout 300\n")
    config = candidate[ROOT]["system"]["config"]
    assert config["vyos-watchdog"] == {"shutdown-timeout": 300}
    assert translate("vyos", candidate) == "set system watchdog shutdown-timeout 300\n"


def test_empty_watchdog_presence_container_is_rejected():
    candidate = parse("vyos", "set system watchdog timeout 20\n")
    candidate[ROOT]["system"]["config"]["vyos-watchdog"] = {}
    with pytest.raises(ConfigError):
        translate("vyos", candidate)


def test_combined_actions_are_not_inferred_from_watchdog_configuration():
    candidate = parse("vyos", "set system watchdog timeout 20\n")
    config = candidate[ROOT]["system"]["config"]
    assert "vyos-commit-confirm-action" not in config
    assert "vyos-commit-revisions" not in config


def test_merge_cannot_silently_change_fallback_or_watchdog_settings():
    from opennv_rosetta import merge

    old = parse("vyos", RECOVERY)
    assert merge(old, old) == old
    for control in ("config-management commit-confirm action reboot", "watchdog timeout 3"):
        with pytest.raises(ConfigError):
            merge(parse("vyos", "set system " + control + "\n"), old)
