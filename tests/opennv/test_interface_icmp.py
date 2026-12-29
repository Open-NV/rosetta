"""Explicit IPv4 ICMP generation controls on physical routed Ethernet ports."""

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate, validate

PROFILES = ("ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr")
PORTS = {
    "ios": "GigabitEthernet0/1",
    "iosxe": "GigabitEthernet1",
    "iosxe_sdwan": "GigabitEthernet1",
    "nxos": "Ethernet1/1",
    "iosxr": "GigabitEthernet0/0/0/0",
}


def native(profile, command, interface=None):
    return f"interface {interface or PORTS.get(profile, 'Ethernet1')}\n {command}\n"


def control(model):
    return model[ROOT]["interfaces"]["interface"][0]["config"]["ipv4-icmp"]


@pytest.mark.parametrize(
    "profile,enable,disable",
    [
        ("ios", "ip redirects", "no ip redirects"),
        ("iosxe", "ip redirects", "no ip redirects"),
        ("iosxe_sdwan", "ip redirects", "no ip redirects"),
        ("nxos", "ip redirects", "no ip redirects"),
        ("iosxr", "ipv4 redirects", "no ipv4 redirects"),
    ],
)
def test_redirect_commands_are_interface_scoped_and_roundtrip(profile, enable, disable):
    for command, expected in ((enable, True), (disable, False)):
        candidate = parse(profile, native(profile, command))
        assert control(candidate) == {"profile": profile, "redirects-enabled": expected}
        rendered = translate(profile, candidate)
        assert command in rendered
        assert parse(profile, rendered) == candidate


@pytest.mark.parametrize(
    "profile,enable,disable",
    [
        ("ios", "ip unreachables", "no ip unreachables"),
        ("iosxe", "ip unreachables", "no ip unreachables"),
        ("nxos", "ip unreachables", "no ip unreachables"),
        ("iosxr", "no ipv4 unreachables disable", "ipv4 unreachables disable"),
    ],
)
def test_unreachable_commands_are_interface_scoped_and_roundtrip(profile, enable, disable):
    for command, expected in ((enable, True), (disable, False)):
        candidate = parse(profile, native(profile, command))
        assert control(candidate) == {"profile": profile, "unreachables-enabled": expected}
        rendered = translate(profile, candidate)
        assert command in rendered
        assert parse(profile, rendered) == candidate


@pytest.mark.parametrize(
    "profile,command",
    [
        ("iosxe_sdwan", "ip unreachables"),
        ("eos", "no ip icmp redirect"),
        ("ios", "ipv4 redirects"),
        ("nxos", "ipv4 unreachables disable"),
    ],
)
def test_other_platform_forms_are_not_reinterpreted(profile, command):
    with pytest.raises(ConfigError):
        parse(profile, native(profile, command))


@pytest.mark.parametrize(
    "profile,commands",
    [
        ("ios", "ip redirects\n no ip redirects"),
        ("iosxe", "ip unreachables\n no ip unreachables"),
        ("nxos", "ip redirects\n no ip redirects"),
        ("iosxr", "ipv4 unreachables disable\n no ipv4 unreachables disable"),
    ],
)
def test_conflicting_native_forms_are_rejected(profile, commands):
    with pytest.raises(ConfigError):
        parse(
            profile,
            f"interface {PORTS[profile]}\n {commands.replace(chr(10), chr(10) + ' ')}\n",
        )


@pytest.mark.parametrize("profile", PROFILES)
def test_controls_reject_nonphysical_or_switched_interfaces(profile):
    redirect = "ipv4 redirects" if profile == "iosxr" else "ip redirects"
    for name in ("Ethernet1.100", "Vlan100", "Loopback1", "Port-Channel1", "Tunnel1"):
        with pytest.raises(ConfigError):
            parse(profile, native(profile, redirect, name))
    with pytest.raises(ConfigError):
        parse(profile, f"interface {PORTS[profile]}\n switchport\n {redirect}\n")


def test_bare_ethernet_fragment_is_accepted_without_assuming_switchport_state():
    candidate = parse("ios", "interface GigabitEthernet0/1\n no ip redirects\n")
    assert control(candidate) == {"profile": "ios", "redirects-enabled": False}


@pytest.mark.parametrize(
    "bad",
    [
        {"profile": "iosxe", "redirects-enabled": 1},
        {"profile": "ios", "unreachables-enabled": "false"},
        {"profile": "nxos", "redirects-enabled": False, "redirects": True},
        {"profile": "eos", "redirects-enabled": False},
        {"profile": "iosxe_sdwan", "unreachables-enabled": False},
    ],
)
def test_model_controls_reject_bad_profile_flags_and_unknown_fields(bad):
    model = parse("ios", "interface GigabitEthernet0/1\n")
    model[ROOT]["interfaces"]["interface"][0]["config"]["ipv4-icmp"] = bad
    with pytest.raises(ConfigError):
        validate(model)
