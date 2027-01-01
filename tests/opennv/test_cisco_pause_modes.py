"""Cisco link pause modes retain independent receive and send intent."""

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate, validate
from opennv_rosetta.openconfig import to_openconfig

MODES = ("on", "off", "desired")


def native(interface, receive, send):
    return f"interface {interface}\n flowcontrol receive {receive}\n flowcontrol send {send}"


def settings(profile, text):
    model = parse(profile, text)
    return model, model[ROOT]["interfaces"]["interface"][0]["config"]["ethernet"]


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize("receive", MODES)
@pytest.mark.parametrize("send", MODES)
def test_all_bidirectional_pause_mode_pairs_round_trip(profile, receive, send):
    model, ethernet = settings(profile, native("GigabitEthernet1/0/1", receive, send))
    assert ethernet["receive-pause"] == {"on": True, "off": False, "desired": "desired"}[receive]
    assert ethernet["send-pause"] == {"on": True, "off": False, "desired": "desired"}[send]
    rendered = translate(profile, model)
    assert parse(profile, rendered) == model
    assert f"flowcontrol receive {receive}" in rendered
    assert f"flowcontrol send {send}" in rendered


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize("direction,leaf", [("receive", "receive-pause"), ("send", "send-pause")])
@pytest.mark.parametrize("mode", MODES)
def test_direction_alone_is_preserved_without_synthesizing_other_direction(
    profile, direction, leaf, mode
):
    model, ethernet = settings(
        profile,
        f"interface GigabitEthernet1/0/1\n flowcontrol {direction} {mode}",
    )
    assert ethernet[leaf] == {"on": True, "off": False, "desired": "desired"}[mode]
    other = "send-pause" if direction == "receive" else "receive-pause"
    assert other not in ethernet
    rendered = translate(profile, model)
    assert f"flowcontrol {direction} {mode}" in rendered
    assert f"flowcontrol {'send' if direction == 'receive' else 'receive'} " not in rendered
    assert parse(profile, rendered) == model


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "commands",
    [
        "flowcontrol receive on\n flowcontrol receive off",
        "flowcontrol receive desired\n flowcontrol receive on",
        "flowcontrol send off\n flowcontrol send desired",
    ],
)
def test_duplicate_or_conflicting_direction_modes_are_rejected(profile, commands):
    with pytest.raises(ConfigError):
        parse(profile, "interface GigabitEthernet1/0/1\n " + commands)


@pytest.mark.parametrize(
    "profile,interface,command",
    [
        ("ios", "FastEthernet0/1", "flowcontrol send on"),
        ("iosxe", "FastEthernet0/1", "flowcontrol send desired"),
        ("ios", "GigabitEthernet0/1.10", "flowcontrol receive desired"),
        ("iosxe", "GigabitEthernet1/0/1.10", "flowcontrol send on"),
        ("iosxe_sdwan", "GigabitEthernet0/0/1", "flowcontrol receive on"),
        ("iosxe_sdwan", "GigabitEthernet0/0/1", "flowcontrol send desired"),
    ],
)
def test_unsupported_pause_interface_and_managed_combinations_fail(profile, interface, command):
    with pytest.raises(ConfigError):
        parse(profile, f"interface {interface}\n {command}")


@pytest.mark.parametrize("command", ["no negotiation", "no negotiation auto", "negotiation auto"])
def test_managed_sdwan_negotiation_spellings_canonicalize_without_pause_leaves(command):
    model, ethernet = settings("iosxe_sdwan", f"interface GigabitEthernet0/0/1\n {command}")
    assert ethernet == {"profile": "iosxe_sdwan", "autonegotiation": command == "negotiation auto"}
    rendered = translate("iosxe_sdwan", model)
    expected = "no negotiation auto" if command.startswith("no ") else "negotiation auto"
    assert rendered.splitlines()[1].strip() == expected
    assert "flowcontrol" not in rendered
    assert parse("iosxe_sdwan", rendered) == model


def test_cross_platform_render_rejects_pause_modes_without_loss():
    model = parse("ios", "interface GigabitEthernet0/1\n flowcontrol receive desired")
    with pytest.raises(ConfigError):
        translate("nxos", model)


@pytest.mark.parametrize("value", ["desired"])
@pytest.mark.parametrize("leaf", ["receive-pause", "send-pause"])
def test_openconfig_export_refuses_lossy_desired_pause_value(value, leaf):
    model = parse("ios", "interface GigabitEthernet0/1\n flowcontrol receive on")
    config = model[ROOT]["interfaces"]["interface"][0]["config"]["ethernet"]
    config[leaf] = value
    validate(model)
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="ios")


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_omitted_pause_direction_stays_omitted(profile):
    model, ethernet = settings(profile, "interface GigabitEthernet1/0/1\n flowcontrol receive off")
    assert ethernet == {"profile": profile, "receive-pause": False}
    assert parse(profile, translate(profile, model)) == model
