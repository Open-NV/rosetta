"""IOS XR router advertisement response controls."""

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate

HEADER = "interface FourHundredGigE0/0/0/1\n"


def projection(model):
    return model[ROOT]["interfaces"]["interface"][0]["config"]["neighbor-discovery"]


@pytest.mark.parametrize(
    "command,expected",
    [
        ("unsolicited-ra disable", {"xr-unsolicited-ra-disabled": True}),
        ("solicited-ra disable", {"xr-solicited-ra": "disable"}),
        ("solicited-ra unicast", {"xr-solicited-ra": "unicast"}),
    ],
)
def test_xr_ra_response_commands_roundtrip(command, expected):
    model = parse("iosxr", HEADER + f" ipv6 nd {command}\n")
    assert projection(model) == expected
    native = translate("iosxr", model)
    assert f"ipv6 nd {command}" in native
    assert parse("iosxr", native) == model


def test_xr_solicited_and_unsolicited_controls_are_independent_and_combine_with_interval():
    model = parse(
        "iosxr",
        HEADER
        + " ipv6 nd unsolicited-ra disable\n"
        + " ipv6 nd solicited-ra unicast\n"
        + " ipv6 nd ra-interval 300\n",
    )
    assert projection(model) == {
        "xr-unsolicited-ra-disabled": True,
        "xr-solicited-ra": "unicast",
        "max-interval-s": 300,
    }
    native = translate("iosxr", model)
    assert "ipv6 nd unsolicited-ra disable" in native
    assert "ipv6 nd solicited-ra unicast" in native
    assert "ipv6 nd ra-interval 300" in native


@pytest.mark.parametrize(
    "commands",
    [
        "ipv6 nd unsolicited-ra disable\nipv6 nd unsolicited-ra disable",
        "ipv6 nd solicited-ra disable\nipv6 nd solicited-ra unicast",
        "ipv6 nd solicited-ra unicast\nipv6 nd solicited-ra unicast",
    ],
)
def test_duplicate_or_conflicting_xr_response_commands_are_rejected(commands):
    with pytest.raises(ConfigError):
        parse("iosxr", HEADER + "\n".join(" " + row for row in commands.splitlines()))


@pytest.mark.parametrize("target", ["ios", "iosxe", "nxos", "eos"])
def test_xr_ra_response_settings_fail_closed_for_other_profiles(target):
    model = parse("iosxr", HEADER + " ipv6 nd solicited-ra unicast\n")
    with pytest.raises(ConfigError):
        translate(target, model)


def test_both_types_of_ra_must_be_disabled_on_the_same_link_for_silence_warning():
    from opennv_rosetta import check_device

    periodic = HEADER + " ipv6 nd unsolicited-ra disable\n"
    replies = " ipv6 nd solicited-ra disable\n"
    split = periodic + "!\ninterface FourHundredGigE0/0/0/2\n" + replies
    for native, silent in ((periodic, False), (split, False), (periodic + replies, True)):
        checked = check_device("iosxr", native, readback=native)
        issues = checked.candidate.issues
        assert "iosxr-ra-platform-and-host-discovery-review-required" in issues
        assert ("iosxr-all-router-advertisements-disabled" in issues) is silent
        assert not checked.passed_offline_checks


@pytest.mark.parametrize(
    "key,value", [("xr-solicited-ra", "multicast"), ("xr-unsolicited-ra-disabled", False)]
)
def test_xr_does_not_introduce_implicit_defaults(key, value):
    model = parse("iosxr", HEADER + " ipv6 nd solicited-ra disable\n")
    projection(model)[key] = value
    with pytest.raises(ConfigError):
        translate("iosxr", model)
