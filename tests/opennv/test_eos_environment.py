import copy

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate

CASES = [
    (
        "environment overheat action shutdown\n",
        {"overheat-action": "shutdown"},
    ),
    (
        "environment insufficient-fans action ignore\n",
        {"insufficient-fans-action": "ignore"},
    ),
    (
        "environment fan-speed override 100\n",
        {"fan-speed": {"mode": "override", "percent": 100}},
    ),
    ("environment fan-speed auto\n", {"fan-speed": {"mode": "auto"}}),
    ("no environment overheat action\n", {"overheat-action": "no"}),
    ("default environment fan-speed\n", {"fan-speed": {"mode": "default"}}),
    ("default environment insufficient-fans action\n", {"insufficient-fans-action": "default"}),
    (
        "no environment overheat action\nenvironment fan-speed auto\n",
        {"fan-speed": {"mode": "auto"}, "overheat-action": "no"},
    ),
]


@pytest.mark.parametrize(("native", "settings"), CASES)
def test_individual_eos_environment_settings_round_trip(native, settings):
    model = parse("eos", native)
    assert model[ROOT]["eos-environment"] == {"profile": "eos", **settings}
    rendered = translate("eos", model)
    assert parse("eos", rendered) == model


def test_combined_eos_environment_settings_round_trip():
    native = (
        "environment overheat action shutdown\n"
        "environment insufficient-fans action ignore\n"
        "environment fan-speed override 73\n"
    )
    model = parse("eos", native)
    assert model[ROOT]["eos-environment"] == {
        "profile": "eos",
        "overheat-action": "shutdown",
        "insufficient-fans-action": "ignore",
        "fan-speed": {"mode": "override", "percent": 73},
    }
    assert parse("eos", translate("eos", model)) == model


@pytest.mark.parametrize(
    "native",
    [
        "environment overheat action reboot\n",
        "environment insufficient-fans action shutdown extra\n",
        "environment fan-speed override\n",
        "environment fan-speed override 29\n",
        "environment fan-speed override 101\n",
        "environment fan-speed override 030\n",
        "environment fan-speed auto 50\n",
        "environment fan-speed manual\n",
        "no environment fan-speed override 80\n",
        "default environment overheat action shutdown\n",
        "environment overheat action shutdown\nenvironment overheat action ignore\n",
        "environment overheat action shutdown\nno environment overheat action\n",
        "environment fan-speed auto\nenvironment fan-speed override 50\n",
        "environment fan-speed auto\nenvironment fan-speed auto\n",
    ],
)
def test_malformed_or_conflicting_environment_commands_are_rejected(native):
    with pytest.raises(ConfigError):
        parse("eos", native)


@pytest.mark.parametrize(
    "environment",
    [
        {"profile": "eos"},
        {"profile": "eos", "fan-speed": {"mode": "no", "percent": 55}},
        {"profile": "nxos", "overheat-action": "shutdown"},
        {"profile": "eos", "overheat-action": "reset"},
        {"profile": "eos", "insufficient-fans-action": "auto"},
        {"profile": "eos", "fan-speed": {"mode": "override"}},
        {"profile": "eos", "fan-speed": {"mode": "override", "percent": 29}},
        {"profile": "eos", "fan-speed": {"mode": "override", "percent": 101}},
        {"profile": "eos", "fan-speed": {"mode": "auto", "percent": 50}},
        {"profile": "eos", "fan-speed": {"mode": "default", "percent": 80}},
        {"profile": "eos", "fan-speed": {"mode": "override", "percent": True}},
        {"profile": "eos", "fan-speed": "auto"},
        {"profile": "eos", "unknown": True, "overheat-action": "shutdown"},
    ],
)
def test_translation_rejects_invalid_environment_models(environment):
    model = {ROOT: {"eos-environment": environment}}
    with pytest.raises(ConfigError):
        translate("eos", model)


def test_valid_eos_environment_model_cannot_cross_profiles():
    model = parse("eos", "no environment overheat action\n")
    with pytest.raises(ConfigError):
        translate("nxos", copy.deepcopy(model))


@pytest.mark.parametrize("fault", ["overheat", "insufficient-fans"])
def test_matching_override_is_flagged_even_after_round_trip(fault):
    text = f"environment {fault} action ignore\nenvironment fan-speed override 30\n"
    report = check_device("eos", text, readback=text)
    assert report.comparison == "identical"
    assert not report.passed_offline_checks
    assert set(report.candidate.issues) == {
        "eos-cooling-policy-and-sensor-review-required",
        "eos-automatic-thermal-shutdown-override",
        "eos-manual-fan-speed-override",
    }
    normal = f"environment {fault} action shutdown\nenvironment fan-speed auto\n"
    assert check_device("eos", normal).candidate.issues == (
        "eos-cooling-policy-and-sensor-review-required",
    )
    with pytest.raises(ConfigError):
        merge(parse("eos", normal), parse("eos", text))
    for platform in ("ios", "iosxe", "nxos", "iosxr", "iosxe_sdwan", "sonic", "vyos"):
        with pytest.raises(ConfigError):
            translate(platform, parse("eos", text))


def test_attached_settings_are_global_and_absence_does_not_imply_shutdown():
    native = "hostname LAB\ninterface Ethernet1\n   description Test\n"
    assert "eos-environment" not in parse("eos", native)[ROOT]
    with pytest.raises(ConfigError):
        parse("eos", native + "   environment overheat action shutdown\n")
    full = native + "!\nenvironment insufficient-fans action shutdown\n"
    model = parse("eos", full)
    assert parse("eos", translate("eos", model)) == model
