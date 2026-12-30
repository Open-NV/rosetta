"""Cisco supervisor and virtual-switch configuration API coverage."""

import pytest

from opennv_rosetta import ConfigError, check_device, merge, parse, translate

IOS_SSO = "redundancy\n mode sso\n"
IOSXE_SSO = "redundancy\n mode sso\n"
VSS = """switch virtual domain 100
 switch 1
 switch 1 priority 150
 standby port delay 90
 standby port bringup 15 3
"""
SV = """stackwise-virtual
 domain 100
"""


@pytest.mark.parametrize("platform,source", [("ios", IOS_SSO), ("iosxe", IOSXE_SSO)])
def test_sso_persistent_configuration_round_trips(platform, source):
    model = parse(platform, source)
    assert parse(platform, translate(platform, model)) == model


@pytest.mark.parametrize(
    "platform,source",
    [
        ("ios", VSS),
        (
            "ios",
            "switch virtual domain 100\n"
            " standby port bringup 15 3\n"
            " switch 2 priority 150\n"
            " standby port delay 90\n"
            " switch 2\n",
        ),
        ("iosxe", SV),
    ],
)
def test_supervisor_configuration_accepts_reordered_valid_children(platform, source):
    model = parse(platform, source)
    assert parse(platform, translate(platform, model)) == model


@pytest.mark.parametrize(
    "platform,source",
    [
        ("ios", "redundancy\n mode sso\n mode sso\n"),
        ("iosxe", "redundancy\n mode sso\n mode sso\n"),
        ("ios", "switch virtual domain 100\n switch 1\n switch 1\n"),
        ("ios", "switch virtual domain 100\n switch 1 priority 100\n switch 1 priority 150\n"),
        ("ios", "switch virtual domain 100\n standby port delay 90\n standby port delay 120\n"),
        (
            "ios",
            "switch virtual domain 100\n standby port bringup 15 3\n standby port bringup 16 4\n",
        ),
        ("iosxe", "stackwise-virtual\n domain 100\n domain 101\n"),
    ],
)
def test_supervisor_configuration_rejects_duplicate_or_conflicting_commands(platform, source):
    with pytest.raises(ConfigError):
        parse(platform, source)


@pytest.mark.parametrize(
    "source",
    [
        "switch virtual domain 0\n switch 1\n",
        "switch virtual domain 256\n switch 1\n",
        "switch virtual domain 100\n switch 0\n",
        "switch virtual domain 100\n switch 3\n",
        "switch virtual domain 100\n switch 1 priority 0\n",
        "switch virtual domain 100\n switch 1 priority 256\n",
        "switch virtual domain 100\n standby port delay 29\n",
        "switch virtual domain 100\n standby port delay 3601\n",
        "switch virtual domain 100\n standby port bringup 0 1\n",
        "switch virtual domain 100\n standby port bringup 101 1\n",
        "switch virtual domain 100\n standby port bringup 1 0\n",
        "switch virtual domain 100\n standby port bringup 1 11\n",
    ],
)
def test_catalyst_6500_vss_values_enforce_documented_bounds(source):
    with pytest.raises(ConfigError):
        parse("ios", source)


@pytest.mark.parametrize("value", [0, 256, "01", "1000"])
def test_stackwise_virtual_domain_requires_integer_range(value):
    with pytest.raises(ConfigError):
        parse("iosxe", f"stackwise-virtual\n domain {value}\n")


@pytest.mark.parametrize(
    "platform,source",
    [
        ("iosxe", "switch virtual domain 100\n switch 1\n"),
        ("iosxe", "switch virtual domain 100\n standby port delay 90\n"),
        ("ios", "stackwise-virtual\n domain 100\n"),
        ("iosxe_sdwan", IOSXE_SSO),
        ("nxos", IOS_SSO),
        ("ios", "switch 2 priority 14\n"),
        ("iosxe", "switch 2 priority 14\n"),
    ],
)
def test_supervisor_commands_reject_wrong_platform_or_separate_stack_election(platform, source):
    with pytest.raises(ConfigError):
        parse(platform, source)


@pytest.mark.parametrize(
    "platform,source",
    [
        ("ios", "mode sso\n"),
        ("ios", "redundancy\n switch virtual domain 100\n"),
        ("ios", "switch virtual domain 100\n mode sso\n"),
        ("ios", "switch virtual domain 100\n switch 1\n  standby port delay 90\n"),
        ("iosxe", "mode sso\n"),
        ("iosxe", "stackwise-virtual\n standby port delay 90\n"),
        ("iosxe", "stackwise-virtual\n switch 1 priority 5\n"),
    ],
)
def test_supervisor_commands_reject_bad_parent_modes(platform, source):
    with pytest.raises(ConfigError):
        parse(platform, source)


def test_vss_refuses_implicit_merges_of_different_hardware_settings():
    membership = parse("ios", "switch virtual domain 100\n switch 1\n")
    priority = parse("ios", "switch virtual domain 100\n switch 1 priority 150\n")
    assert merge(membership, membership) == membership
    with pytest.raises(ConfigError):
        merge(membership, priority)
    combined = parse("ios", VSS)
    assert parse("ios", translate("ios", combined)) == combined

    other_domain = parse("ios", "switch virtual domain 101\n switch 1 priority 150\n")
    with pytest.raises(ConfigError):
        merge(membership, other_domain)


def test_stackwise_virtual_configuration_refuses_cross_platform_translation():
    model = parse("iosxe", SV)
    with pytest.raises(ConfigError):
        translate("ios", model)


def test_check_device_marks_supervisor_configuration_for_hardware_review():
    model = parse("ios", IOS_SSO)
    result = check_device("ios", IOS_SSO, readback=translate("ios", model))
    issues = result.candidate.issues
    assert any("hardware" in issue.lower() for issue in issues)
