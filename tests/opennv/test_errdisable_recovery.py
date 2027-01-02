import pytest

from opennv_rosetta import ConfigError, ethernet, parse, translate
from opennv_rosetta.model import ROOT, validate


def ethernet_settings(profile, command):
    model = parse(profile, command)
    assert parse(profile, translate(profile, model)) == model
    return model[ROOT]["system"]["config"]["ethernet"]


@pytest.mark.parametrize(
    ("profile", "command", "mode"),
    [
        ("ios", "errdisable recovery cause bpduguard", "enabled"),
        ("ios", "no errdisable recovery cause bpduguard", "disabled"),
        ("iosxe", "errdisable recovery cause bpduguard", "enabled"),
        ("iosxe", "no errdisable recovery cause bpduguard", "disabled"),
        ("nxos", "errdisable recovery cause bpduguard", "enabled"),
        ("nxos", "no errdisable recovery cause bpduguard", "disabled"),
        ("eos", "errdisable recovery cause bpduguard", "enabled"),
        ("eos", "no errdisable recovery cause bpduguard", "disabled"),
        ("eos", "default errdisable recovery cause bpduguard", "default"),
    ],
)
def test_bpduguard_recovery_cause_is_profile_bound_and_roundtrips(profile, command, mode):
    assert ethernet_settings(profile, command) == {
        "profile": profile,
        "bpduguard-recovery-mode": mode,
    }


@pytest.mark.parametrize(
    ("profile", "command", "expected"),
    [
        ("ios", "errdisable recovery interval 30", {"recovery-interval": 30}),
        ("iosxe", "errdisable recovery interval 86400", {"recovery-interval": 86400}),
        ("nxos", "errdisable recovery interval 65535", {"recovery-interval": 65535}),
        ("eos", "errdisable recovery interval 86400", {"recovery-interval": 86400}),
        (
            "ios",
            "no errdisable recovery interval 300",
            {"recovery-interval-reset": "no-with-value", "recovery-interval-reset-value": 300},
        ),
        (
            "iosxe",
            "no errdisable recovery interval 300",
            {"recovery-interval-reset": "no-with-value", "recovery-interval-reset-value": 300},
        ),
        ("nxos", "no errdisable recovery interval", {"recovery-interval-reset": "no"}),
        (
            "nxos",
            "no errdisable recovery interval 300",
            {"recovery-interval-reset": "no-with-value", "recovery-interval-reset-value": 300},
        ),
        ("eos", "no errdisable recovery interval", {"recovery-interval-reset": "no"}),
        ("eos", "default errdisable recovery interval", {"recovery-interval-reset": "default"}),
    ],
)
def test_global_recovery_interval_and_exact_reset_roundtrip(profile, command, expected):
    assert ethernet_settings(profile, command) == {"profile": profile, **expected}


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        (
            "errdisable recovery cause bpduguard interval 30",
            {"bpduguard-recovery-interval": 30},
        ),
        (
            "errdisable recovery cause bpduguard interval 86400",
            {"bpduguard-recovery-interval": 86400},
        ),
        (
            "no errdisable recovery cause bpduguard interval",
            {"bpduguard-recovery-interval-reset": "no"},
        ),
        (
            "default errdisable recovery cause bpduguard interval",
            {"bpduguard-recovery-interval-reset": "default"},
        ),
    ],
)
def test_eos_per_cause_interval_preserves_independent_override_and_reset(command, expected):
    assert ethernet_settings("eos", command) == {"profile": "eos", **expected}


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("errdisable detect cause bpduguard shutdown vlan", True),
        ("no errdisable detect cause bpduguard shutdown vlan", False),
    ],
)
def test_iosxe_bpduguard_vlan_shutdown_scope_roundtrips(command, expected):
    assert ethernet_settings("iosxe", command) == {
        "profile": "iosxe",
        "bpduguard-shutdown-vlan": expected,
    }
    assert ethernet.recovery_review(
        {"ethernet": {"profile": "iosxe", "bpduguard-shutdown-vlan": expected}}
    ) == {"iosxe-bpduguard-vlan-shutdown-review-required"}


@pytest.mark.parametrize(
    ("profile", "command"),
    [
        ("ios", "errdisable recovery interval 29"),
        ("ios", "errdisable recovery interval 86401"),
        ("iosxe", "errdisable recovery interval 29"),
        ("iosxe", "errdisable recovery interval 86401"),
        ("nxos", "errdisable recovery interval 29"),
        ("nxos", "errdisable recovery interval 65536"),
        ("eos", "errdisable recovery interval 29"),
        ("eos", "errdisable recovery interval 86401"),
        ("ios", "no errdisable recovery interval"),
        ("iosxe", "no errdisable recovery interval"),
        ("nxos", "default errdisable recovery interval"),
        ("eos", "no errdisable recovery interval 300"),
        ("ios", "default errdisable recovery cause bpduguard"),
        ("iosxe_sdwan", "errdisable recovery cause bpduguard"),
        ("eos", "errdisable recovery cause bpduguard interval 29"),
        ("eos", "errdisable recovery cause bpduguard interval 86401"),
        ("ios", "errdisable detect cause bpduguard shutdown vlan"),
        ("iosxe", "errdisable recovery cause bpduguard interval 30"),
    ],
)
def test_unsupported_profiles_and_timer_forms_fail_closed(profile, command):
    with pytest.raises(ConfigError):
        parse(profile, command)


@pytest.mark.parametrize(
    "commands",
    [
        "errdisable recovery interval 300\nerrdisable recovery interval 400",
        "errdisable recovery interval 300\nno errdisable recovery interval 300",
        "errdisable recovery cause bpduguard\nno errdisable recovery cause bpduguard",
        "errdisable recovery cause bpduguard interval 30\nno errdisable recovery cause bpduguard interval",
        "errdisable recovery cause bpduguard interval 30\nerrdisable recovery cause bpduguard interval 60",
    ],
)
def test_duplicate_and_conflicting_recovery_commands_fail(commands):
    with pytest.raises(ConfigError):
        parse("eos", commands)


def test_misplaced_global_recovery_command_fails():
    with pytest.raises(ConfigError):
        parse("ios", "interface GigabitEthernet0/1\n errdisable recovery cause bpduguard")


@pytest.mark.parametrize(
    ("profile", "settings"),
    [
        ("ios", {"bpduguard-recovery-mode": "enabled"}),
        ("iosxe", {"bpduguard-shutdown-vlan": True}),
        ("nxos", {"recovery-interval": 65535}),
        ("eos", {"bpduguard-recovery-interval": 30}),
    ],
)
def test_yang_and_profile_validation_accept_supported_fields(profile, settings):
    validate({ROOT: {"system": {"config": {"ethernet": {"profile": profile, **settings}}}}})


def test_interval_settings_do_not_enable_causes_and_review_codes_are_emitted():
    system = {
        "ethernet": {
            "profile": "eos",
            "recovery-interval": 300,
            "bpduguard-recovery-interval": 30,
        }
    }
    assert ethernet.recovery_review(system) == {"eos-bpduguard-recovery-interval-review-required"}
    assert "bpduguard-recovery-mode" not in system["ethernet"]
    assert ethernet.global_lines(system) == [
        "errdisable recovery interval 300",
        "errdisable recovery cause bpduguard interval 30",
    ]


def test_reset_and_enabled_cause_have_distinct_review_codes():
    assert ethernet.recovery_review(
        {
            "ethernet": {
                "profile": "eos",
                "recovery-interval-reset": "default",
                "bpduguard-recovery-mode": "enabled",
            }
        }
    ) == {
        "eos-global-errdisable-recovery-interval-review-required",
        "eos-bpduguard-auto-recovery-review-required",
    }
