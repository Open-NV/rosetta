"""Offline checks for narrow Cisco licensing controls."""

from copy import deepcopy

import pytest

from opennv_rosetta.cisco_licensing import Projection, parse, render, review, validate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import Statement


@pytest.mark.parametrize("member", [1, 9])
@pytest.mark.parametrize("level", ["ipbase", "ipservices", "lanbase"])
def test_ios_stack_boot_level_round_trip(level, member):
    source = f"license boot level {level} switch {member}\n"
    model = parse("ios", source)
    assert model == {"profile": "ios", "control": "boot-level", "level": level, "switch": member}
    assert parse("ios", render("ios", model)) == model
    assert review(model) == ("cisco-license-entitlement-reload-and-feature-impact-review-required",)


@pytest.mark.parametrize(
    ("profile", "modes"),
    [
        ("iosxe", ["automatic", "callhome", "cslu", "off", "smart"]),
        ("iosxe_sdwan", ["cslu", "off", "smart"]),
        ("nxos", ["callhome", "cslu", "off", "smart"]),
        ("iosxr", ["cslu", "off", "smart"]),
    ],
)
def test_transport_modes_round_trip_only_in_documented_profile(profile, modes):
    for mode in modes:
        source = f"license smart transport {mode}\n"
        model = parse(profile, source)
        assert model == {"profile": profile, "control": "smart-transport", "transport": mode}
        assert parse(profile, render(profile, model)) == model
        assert review(model) == ("cisco-license-transport-and-usage-reporting-review-required",)


@pytest.mark.parametrize(
    ("profile", "mode"),
    [
        ("iosxe", "bad"),
        ("iosxe_sdwan", "callhome"),
        ("nxos", "automatic"),
        ("iosxr", "callhome"),
    ],
)
def test_undocumented_profile_transport_modes_reject(profile, mode):
    with pytest.raises(ConfigError):
        parse(profile, f"license smart transport {mode}\n")


@pytest.mark.parametrize("member", [0, 10, 99, True, "2"])
def test_ios_stack_member_bounds_and_types_are_strict(member):
    model = {"profile": "ios", "control": "boot-level", "level": "ipservices", "switch": member}
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize("level", ["advipservices", "IPservices", "enterprise", ""])
def test_ios_level_must_be_a_documented_literal(level):
    with pytest.raises(ConfigError):
        validate({"profile": "ios", "control": "boot-level", "level": level})


@pytest.mark.parametrize(
    ("profile", "source"),
    [
        ("ios", "license smart transport off\n"),
        ("iosxe", "license boot level ipservices switch 2\n"),
        ("iosxe_sdwan", "license smart transport callhome\n"),
        ("nxos", "license smart transport automatic\n"),
        ("iosxr", "license smart transport callhome\n"),
    ],
)
def test_controls_cannot_move_between_profiles(profile, source):
    with pytest.raises(ConfigError):
        parse(profile, source)


@pytest.mark.parametrize(
    "source",
    [
        "license boot level ipservices switch 2\nlicense boot level ipbase switch 2\n",
        "license smart transport off\nlicense smart transport smart\n",
        "interface GigabitEthernet0/0\n license smart transport off\n",
        "hostname edge\nlicense smart transport off\n",
        "no license smart transport\n",
    ],
)
def test_duplicates_mixed_context_and_reset_forms_fail_closed(source):
    with pytest.raises(ConfigError):
        parse("iosxe", source)


@pytest.mark.parametrize(
    "source",
    [
        "license smart register idtoken SYNTHETIC-SECRET force\n",
        "license smart trust idtoken SYNTHETIC-SECRET local\n",
        "license smart save usage all file bootflash:usage.txt\n",
        "license smart sync all\n",
        "license smart import bootflash:ack.txt\n",
    ],
)
def test_activation_registration_and_exec_commands_reject_without_echoing_values(source):
    with pytest.raises(ConfigError) as error:
        parse("iosxe", source)
    assert "SYNTHETIC-SECRET" not in str(error.value)
    assert "bootflash" not in str(error.value)


@pytest.mark.parametrize(
    "model",
    [
        {"profile": "ios", "control": "smart-transport", "transport": "off"},
        {"profile": "nxos", "control": "boot-level", "level": "ipservices"},
        {
            "profile": "iosxe",
            "control": "smart-transport",
            "transport": "off",
            "url": "https://example",
        },
        {"profile": "iosxe", "control": "smart-transport", "transport": "off", "token": "secret"},
    ],
)
def test_model_rejects_wrong_control_profiles_and_secret_fields(model):
    with pytest.raises(ConfigError):
        validate(model)


def test_projection_ignores_nonlicensing_statement_but_rejects_nested_license():
    projection = Projection("iosxe")
    assert projection.consume(Statement(1, (), "hostname edge")) is False
    assert projection.consume(Statement(2, (), "license smart transport off")) is True
    assert projection.data() == {
        "profile": "iosxe",
        "control": "smart-transport",
        "transport": "off",
    }
    with pytest.raises(ConfigError):
        Projection("iosxe").consume(
            Statement(1, ("interface GigabitEthernet0/0",), "license smart transport off")
        )


def test_render_refuses_profile_substitution_and_emits_only_safe_configuration():
    model = {"profile": "iosxe", "control": "smart-transport", "transport": "off"}
    with pytest.raises(ConfigError):
        render("nxos", model)
    output = render("iosxe", deepcopy(model))
    assert output == "license smart transport off\n"
    assert "token" not in output and "url" not in output
