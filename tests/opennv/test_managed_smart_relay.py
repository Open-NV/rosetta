"""Managed cEdge smart relay is a global IPv4 behavior over interface helpers."""

import pytest

from opennv_rosetta import (
    ConfigError,
    check_device,
    parse,
    parse_cli_addon,
    render_cli_addon,
    translate,
    validate,
)
from opennv_rosetta.dhcp_relay import validate as validate_relay
from opennv_rosetta.managed_smart_relay import render as render_smart_relay
from opennv_rosetta.managed_smart_relay import validate as validate_smart_relay

BASE = (
    "interface GigabitEthernet3\n"
    " vrf forwarding 25\n"
    " ip address 192.0.2.1 255.255.255.0\n"
    " ip address 198.51.100.1 255.255.255.0 secondary\n"
    " ip helper-address 203.0.113.53\n"
)


def test_global_enabled_state_round_trips_with_helper_and_secondary_address():
    native = BASE + "ip dhcp smart-relay\n"
    model = parse("iosxe_sdwan", native)
    device = model["opennv-rosetta:device"]
    assert device["dhcp-relay"]["global"] == {
        "profile": "iosxe_sdwan",
        "smart-relay": True,
    }
    assert device["interfaces"]["interface"][0]["config"]["address"] == [
        "192.0.2.1/24",
        "198.51.100.1/24",
    ]
    rendered = translate("iosxe_sdwan", model)
    assert "ip dhcp smart-relay\n" in rendered
    assert parse("iosxe_sdwan", rendered) == model


def test_explicit_disabled_state_round_trips_with_helpers():
    model = parse("iosxe_sdwan", BASE + "no ip dhcp smart-relay\n")
    device = model["opennv-rosetta:device"]
    assert device["dhcp-relay"]["global"]["smart-relay"] is False
    assert "no ip dhcp smart-relay\n" in translate("iosxe_sdwan", model)


def test_explicit_modes_reject_trailing_tokens_and_duplicates():
    assert render_smart_relay("iosxe_sdwan", True) == "ip dhcp smart-relay\n"
    assert render_smart_relay("iosxe_sdwan", False) == "no ip dhcp smart-relay\n"
    assert render_smart_relay("iosxe_sdwan", None) == ""
    with pytest.raises(ConfigError, match="Duplicate or conflicting"):
        parse("iosxe_sdwan", "ip dhcp smart-relay\nno ip dhcp smart-relay\n")
    with pytest.raises(ConfigError, match="Duplicate or conflicting"):
        parse("iosxe_sdwan", "ip dhcp smart-relay\nip dhcp smart-relay\n")
    # The same command now has autonomous support. Its native profile
    # still cannot be passed to the managed renderer or Manager add-on.
    with pytest.raises(ConfigError):
        render_smart_relay("iosxe", True)
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", parse("iosxe", "ip dhcp smart-relay\n"))
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", BASE + "ip dhcp smart-relay extra\n")


def test_enabled_smart_relay_needs_helper_and_secondary_on_each_helper_interface():
    model = parse("iosxe_sdwan", BASE + "ip dhcp smart-relay\n")
    validate_smart_relay(model["opennv-rosetta:device"])

    with pytest.raises(ConfigError, match="primary and secondary"):
        parse(
            "iosxe_sdwan",
            "interface GigabitEthernet3\n"
            " vrf forwarding 25\n"
            " ip address 192.0.2.1 255.255.255.0\n"
            " ip helper-address 203.0.113.53\n"
            "ip dhcp smart-relay\n",
        )

    with pytest.raises(ConfigError, match="requires an IPv4 helper"):
        parse("iosxe_sdwan", "ip dhcp smart-relay\n")


def test_smart_relay_requires_managed_service_vpn_helper():
    for vpn in ("0", "512"):
        native = BASE.replace("vrf forwarding 25", f"vrf forwarding {vpn}")
        with pytest.raises(ConfigError):
            parse("iosxe_sdwan", native + "ip dhcp smart-relay\n")


@pytest.mark.parametrize("profile", ["iosxe", "nxos", "iosxe_sdwan"])
def test_empty_relay_global_cannot_silently_disappear(profile):
    with pytest.raises(ConfigError):
        validate_relay({"relay": [], "global": {"profile": profile}})


@pytest.mark.parametrize("negate", ["", "no "])
def test_managed_addon_preserves_unrelated_globals_and_smart_relay(negate):
    native = "vrf definition 25\n !\n!\n" + BASE + negate + "ip dhcp smart-relay\n"
    model = parse("iosxe_sdwan", native)
    assert parse_cli_addon(render_cli_addon(model)) == model
    result = check_device("iosxe_sdwan", native)
    assert result.candidate.round_trip
    assert "sdwan-dhcp-smart-relay-retry-and-manager-review-required" in result.candidate.issues
    assert not result.passed_offline_checks


@pytest.mark.parametrize(
    "defect", ["missing-vpn", "wrong-vpn", "repeated-address", "cross-profile"]
)
def test_invalid_smart_relay_dependencies_fail_before_render(defect):
    model = parse("iosxe_sdwan", BASE + "ip dhcp smart-relay\n")
    device = model["opennv-rosetta:device"]
    config = device["interfaces"]["interface"][0]["config"]
    if defect == "missing-vpn":
        config.pop("vrf")
    elif defect == "wrong-vpn":
        config["vrf"] = "37"
    elif defect == "repeated-address":
        config["address"][1] = "192.0.2.1/27"
    else:
        device["dhcp-relay"]["relay"][0]["profile"] = "iosxe"
    with pytest.raises(ConfigError):
        validate(model)


def test_global_state_covers_every_helper_interface():
    other = BASE.replace("Ethernet3", "Ethernet4").replace("forwarding 25", "forwarding 26")
    other = "\n".join(line for line in other.splitlines() if "secondary" not in line)
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", BASE + "!\n" + other + "\nip dhcp smart-relay\n")


def test_explicit_global_disable_without_helpers_remains_distinct():
    text = "no ip dhcp smart-relay\n"
    model = parse("iosxe_sdwan", text)
    assert translate("iosxe_sdwan", model) == text
    assert parse_cli_addon(render_cli_addon(model)) == model
