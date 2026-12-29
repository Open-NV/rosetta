"""Managed IOS XE RJ45 port settings stay inside the documented subset."""

import pytest

from opennv_rosetta import ConfigError, merge, parse, translate
from opennv_rosetta.model import ROOT, validate

PORT = "GigabitEthernet1/0/2"


def native(*commands, port=PORT):
    return f"interface {port}\n" + "\n".join(f" {command}" for command in commands)


def settings(config):
    return config[ROOT]["interfaces"]["interface"][0]["config"]["ethernet"]


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("port-settings speed 10", {"speed-mbps": 10, "port-settings": True}),
        ("port-settings speed 100", {"speed-mbps": 100, "port-settings": True}),
        ("port-settings speed 1000", {"speed-mbps": 1000, "port-settings": True}),
        ("port-settings duplex auto", {"duplex": "auto", "port-settings": True}),
        ("port-settings duplex half", {"duplex": "half", "port-settings": True}),
        ("port-settings duplex full", {"duplex": "full", "port-settings": True}),
        ("port-settings autoneg enable", {"autonegotiation": True, "port-settings": True}),
        ("port-settings autoneg disable", {"autonegotiation": False, "port-settings": True}),
        (
            "port-settings speed 100 duplex half",
            {"speed-mbps": 100, "duplex": "half", "port-settings": True},
        ),
        (
            "port-settings speed 1000 duplex full autoneg enable",
            {"speed-mbps": 1000, "duplex": "full", "autonegotiation": True, "port-settings": True},
        ),
    ],
)
def test_documented_single_two_and_three_option_forms_roundtrip(command, expected):
    model = parse("iosxe_sdwan", native(command))
    assert settings(model) == {"profile": "iosxe_sdwan", **expected}
    rendered = translate("iosxe_sdwan", model)
    assert parse("iosxe_sdwan", rendered) == model


def test_separate_partial_settings_compose_without_inventing_omitted_values():
    model = parse(
        "iosxe_sdwan",
        native(
            "port-settings speed 100", "port-settings duplex auto", "port-settings autoneg enable"
        ),
    )
    assert settings(model) == {
        "profile": "iosxe_sdwan",
        "port-settings": True,
        "speed-mbps": 100,
        "duplex": "auto",
        "autonegotiation": True,
    }
    assert translate("iosxe_sdwan", model).count("port-settings ") == 1
    assert parse("iosxe_sdwan", translate("iosxe_sdwan", model)) == model
    assert merge(model, model) == model


def test_conflicting_merge_and_duplicate_option_are_rejected():
    base = parse("iosxe_sdwan", native("port-settings speed 100"))
    changed = parse("iosxe_sdwan", native("port-settings speed 1000"))
    with pytest.raises(ConfigError):
        merge(changed, base)
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native("port-settings autoneg enable", "port-settings autoneg enable"))


@pytest.mark.parametrize(
    "text",
    [
        native("port-settings speed 2500"),
        native("port-settings speed 1000 duplex half"),
        native("port-settings duplex auto autoneg disable"),
        native("port-settings duplex full speed 100"),
        native("port-settings autoneg enable duplex full"),
        native("port-settings"),
        native("port-settings speed 100 extra"),
        native("port-settings speed 100", "speed 10"),
        native("port-settings speed 100", "duplex full"),
        native("port-settings speed 100", "negotiation auto"),
        native("port-settings speed 100", port="GigabitEthernet1/0/2.10"),
        native("port-settings speed 100", port="TenGigabitEthernet1/0/2"),
        native("port-settings speed 100", port="GigabitEthernet1/0"),
    ],
)
def test_unsupported_or_conflicting_managed_forms_fail_closed(text):
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", text)


@pytest.mark.parametrize(
    ("native_config", "field", "value"),
    [
        ("port-settings speed 1000 duplex full autoneg enable", "speed-mbps", 2500),
        ("port-settings speed 1000 duplex full autoneg enable", "duplex", "half"),
        ("port-settings duplex auto", "autonegotiation", False),
        ("port-settings speed 100 duplex full", "duplex", "invalid"),
    ],
)
def test_tampered_typed_values_cannot_bypass_compatibility_checks(native_config, field, value):
    model = parse("iosxe_sdwan", native(native_config))
    ethernet = settings(model)
    ethernet[field] = value
    with pytest.raises(ConfigError):
        validate(model)


def test_managed_settings_do_not_cross_into_standalone_profile():
    model = parse("iosxe_sdwan", native("port-settings speed 100"))
    with pytest.raises(ConfigError):
        translate("iosxe", model)


def test_managed_partial_requests_do_not_expand_autonomous_syntax():
    for text in (
        native("port-settings duplex auto"),
        native("port-settings speed 100", "port-settings duplex full"),
    ):
        with pytest.raises(ConfigError):
            parse("iosxe", text)


@pytest.mark.parametrize(
    "command, enabled", [("no negotiation auto", False), ("negotiation auto", True)]
)
def test_managed_sfp_template_retains_explicit_off_and_on(command, enabled):
    from opennv_rosetta import check_device

    value = native(command, port="TenGigabitEthernet0/0/4")
    model = parse("iosxe_sdwan", value)
    assert settings(model) == {"profile": "iosxe_sdwan", "autonegotiation": enabled}
    assert parse("iosxe_sdwan", translate("iosxe_sdwan", model)) == model
    report = check_device("iosxe_sdwan", value)
    assert "managed-sfp-module-release-and-template-review-required" in report.candidate.issues
    with pytest.raises(ConfigError):
        translate("iosxe", model)


@pytest.mark.parametrize(
    "port", ["GigabitEthernet0/0/4", "TenGigabitEthernet0/1", "TenGigabitEthernet0/0/4.10"]
)
def test_managed_sfp_explicit_off_does_not_extend_to_other_ports(port):
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native("no negotiation auto", port=port))


def test_managed_sfp_cannot_mix_actions_or_rj45_mode():
    for command in ("negotiation auto", "no negotiation auto", "port-settings autoneg disable"):
        with pytest.raises(ConfigError):
            parse(
                "iosxe_sdwan",
                native("no negotiation auto", command, port="TenGigabitEthernet0/0/0"),
            )
