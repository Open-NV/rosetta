"""Catalyst access-port voice VLANs keep profile-specific syntax."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate

PORT = "interface GigabitEthernet1/0/1\n switchport mode access\n switchport access vlan 10\n"


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "syntax,value",
    [
        ("1", {"vlan-id": 1}),
        ("20", {"vlan-id": 20}),
        ("4094", {"vlan-id": 4094}),
        ("dot1p", {"mode": "dot1p"}),
        ("untagged", {"mode": "untagged"}),
        ("none", {"mode": "none"}),
    ],
)
def test_access_port_voice_assignment_round_trips(profile, syntax, value):
    model = parse(profile, PORT + f" switchport voice vlan {syntax}\n")
    assert model[ROOT]["interfaces"]["interface"][0]["config"]["catalyst-voice-vlan"] == {
        "profile": profile,
        **value,
    }
    assert parse(profile, translate(profile, model)) == model


def test_iosxe_voice_vlan_name_and_absence_are_distinct():
    assert (
        "catalyst-voice-vlan"
        not in parse("ios", PORT)[ROOT]["interfaces"]["interface"][0]["config"]
    )
    named = parse("iosxe", PORT + " switchport voice vlan name VOICE\n")
    assert named[ROOT]["interfaces"]["interface"][0]["config"]["catalyst-voice-vlan"] == {
        "profile": "iosxe",
        "vlan-name": "VOICE",
    }


@pytest.mark.parametrize(
    "suffix",
    [
        " switchport voice vlan 0",
        " switchport voice vlan 4095",
        " switchport voice vlan 20 extra",
        " switchport voice vlan VOICE",
        " switchport voice vlan 20\n switchport voice vlan none",
        " switchport mode trunk\n switchport voice vlan 20",
        " no switchport\n switchport voice vlan 20",
        " channel-group 1 mode active\n switchport voice vlan 20",
    ],
)
def test_rejects_invalid_or_conflicting_voice_assignment(suffix):
    with pytest.raises(ConfigError):
        parse("iosxe", PORT + suffix + "\n")


def test_iosxe_only_named_form_and_profile_boundaries():
    with pytest.raises(ConfigError):
        parse("ios", PORT + " switchport voice vlan name VOICE\n")
    model = parse("ios", PORT + " switchport voice vlan 20\n")
    for target in ("nxos", "eos", "iosxe"):
        with pytest.raises(ConfigError):
            translate(target, model)


def test_invalid_model_missing_vlan_warning_and_changed_assignment_review():
    model = parse("iosxe", PORT + " switchport voice vlan 20\n")
    import copy

    bad = copy.deepcopy(model)
    bad[ROOT]["interfaces"]["interface"][0]["config"]["catalyst-voice-vlan"]["vlan-id"] = 4095
    with pytest.raises(ConfigError):
        validate(bad)
    assert "catalyst-voice-vlan" in {
        r.code
        for r in check_device("iosxe", PORT + " switchport voice vlan 20\n").candidate.unresolved
    }
    changed = parse("iosxe", PORT + " switchport voice vlan 30\n")
    with pytest.raises(ConfigError):
        merge(changed, model)


def test_voice_ranges_and_named_assignment_do_not_enable_other_port_options():
    text = "interface range GigabitEthernet1/0/1 - 3\n switchport mode access\n switchport voice vlan name PHONES\n"
    data = parse("iosxe", text)
    assert len(data[ROOT]["interfaces"]["interface"]) == 3
    assert translate("iosxe", data).count("switchport voice vlan name PHONES") == 3
    with pytest.raises(ConfigError):
        parse("iosxe", text + " authentication port-control auto\n")


@pytest.mark.parametrize("target", ["iosxe_sdwan", "iosxr", "sonic", "vyos"])
def test_voice_settings_never_disappear_on_an_unrelated_target(target):
    model = parse("iosxe", PORT + " switchport voice vlan 210\n")
    with pytest.raises(ConfigError):
        translate(target, model)


def test_named_vlan_lengths_and_reset():
    name = "V" * 128
    text = PORT + " switchport voice vlan name " + name
    assert name in translate("iosxe", parse("iosxe", text))
    with pytest.raises(ConfigError):
        parse("iosxe", text + "X")
    reset = PORT + " no switchport voice vlan\n"
    data = parse("ios", reset)
    assert "no switchport voice vlan\n" in translate("ios", data)
    assert (
        "catalyst-access-default-reset-review-required"
        in check_device("ios", reset).candidate.issues
    )
