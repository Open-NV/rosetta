"""EOS exact high-speed mode tokens from Arista's current public model docs."""

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.model import ROOT


@pytest.mark.parametrize(
    "mode,rate,autoneg",
    [
        ("25g", 25000, None),
        ("auto 25g", 25000, True),
        ("forced 25gfull", 25000, False),
        ("50g-1", 50000, None),
        ("auto 50g-2", 50000, True),
        ("forced 50gfull", 50000, False),
        ("100g-4", 100000, None),
        ("auto 100g-2", 100000, True),
        ("forced 100gfull", 100000, False),
        ("200g-4", 200000, None),
        ("auto 200g-4", 200000, True),
        ("400g-8", 400000, None),
        ("auto 400g-4", 400000, True),
        ("800g-8", 800000, None),
        ("auto 800g-4", 800000, True),
    ],
)
def test_eos_high_speed_modes_preserve_exact_token_and_rate(mode, rate, autoneg):
    native = f"interface Ethernet1/1\n speed {mode}"
    model = parse("eos", native)
    settings = model[ROOT]["interfaces"]["interface"][0]["config"]["ethernet"]
    assert settings["speed-mbps"] == rate
    assert settings.get("autonegotiation") is autoneg
    if mode == "forced 100gfull":
        assert settings["duplex"] == "full" and "eos-speed-mode" not in settings
    else:
        assert settings["eos-speed-mode"] == mode
    rendered = translate("eos", model)
    assert rendered == native + "\n!\n"
    assert parse("eos", rendered) == model


@pytest.mark.parametrize(
    "mode",
    [
        "auto 100g",  # not in the documented accepted token set
        "forced 200g-4",  # lane token is not documented with the forced prefix
        "800g",  # current tokens carry an explicit lane suffix
        "50g-3",
        "auto 400g",
        "forced 800g-8",
    ],
)
def test_eos_unlisted_high_speed_spellings_fail_closed(mode):
    with pytest.raises(ConfigError):
        parse("eos", f"interface Ethernet1/1\n speed {mode}")


def test_editing_high_speed_rate_without_changing_exact_token_is_rejected():
    model = parse("eos", "interface Ethernet1/1\n speed auto 200g-4")
    settings = model[ROOT]["interfaces"]["interface"][0]["config"]["ethernet"]
    settings["speed-mbps"] = 100000
    with pytest.raises(ConfigError):
        translate("eos", model)


def test_high_speed_mode_is_eos_specific():
    model = parse("eos", "interface Ethernet1/1\n speed 400g-8")
    with pytest.raises(ConfigError):
        translate("iosxe", model)


# Independent native controls for the complete AVD 6.1 Ethernet interface speed vocabulary.
AVD_CHOICES = [
    "1.6t-8",
    "100full",
    "100g",
    "100g-1",
    "100g-2",
    "100g-4",
    "100half",
    "100mfull",
    "100mhalf",
    "10full",
    "10g",
    "10half",
    "10mfull",
    "10mhalf",
    "1g",
    "200g",
    "200g-1",
    "200g-2",
    "200g-4",
    "25g",
    "400g",
    "400g-2",
    "400g-4",
    "400g-8",
    "40g",
    "40g-4",
    "50g",
    "50g-1",
    "50g-2",
    "800g-4",
    "800g-8",
    "auto",
    "auto 1.6t-8",
    "auto 10000full",
    "auto 1000full",
    "auto 100full",
    "auto 100g-1",
    "auto 100g-2",
    "auto 100g-4",
    "auto 100gfull",
    "auto 100half",
    "auto 100mfull",
    "auto 100mhalf",
    "auto 10full",
    "auto 10g",
    "auto 10gfull",
    "auto 10half",
    "auto 10mfull",
    "auto 10mhalf",
    "auto 1g",
    "auto 1gfull",
    "auto 2.5g",
    "auto 2.5gfull",
    "auto 200g-1",
    "auto 200g-2",
    "auto 200g-4",
    "auto 25g",
    "auto 25gfull",
    "auto 400g-2",
    "auto 400g-4",
    "auto 400g-8",
    "auto 40g-4",
    "auto 40gfull",
    "auto 50g-1",
    "auto 50g-2",
    "auto 50gfull",
    "auto 5g",
    "auto 5gfull",
    "auto 800g-4",
    "auto 800g-8",
    "forced 10000full",
    "forced 1000full",
    "forced 1000half",
    "forced 100full",
    "forced 100gfull",
    "forced 100half",
    "forced 10full",
    "forced 10half",
    "forced 25gfull",
    "forced 40gfull",
    "forced 50gfull",
    "sfp-1000baset auto 100full",
]


@pytest.mark.parametrize("mode", AVD_CHOICES)
def test_avd_speed_mode_round_trip(mode):
    native = f"interface Ethernet1/1\n speed {mode}\n!\n"
    model = parse("eos", native)
    assert translate("eos", model) == native
    assert parse("eos", translate("eos", model)) == model
    setting = model[ROOT]["interfaces"]["interface"][0]["config"]["ethernet"]
    if mode == "auto":
        assert setting == {"profile": "eos", "speed-auto": True}
    if mode.endswith(("full", "half")):
        assert setting["duplex"] == mode[-4:]
    if mode.startswith("auto "):
        assert setting["autonegotiation"] is True
    if mode.startswith("forced "):
        assert setting["autonegotiation"] is False
