"""Autonomous IOS XE OSPFv2 SPF throttling profile."""

import copy

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate, validate

COMMAND = "timers throttle spf 50 200 5000"


def test_iosxe_spf_throttle_is_typed_and_round_trips_in_argument_order():
    native = f"router ospf 120\n {COMMAND}\n"
    model = parse("iosxe", native)
    process = model[ROOT]["routing"]["ospfv2-process"][0]
    assert process["iosxe-spf-throttle"] == {"start": 50, "hold": 200, "max-wait": 5000}
    assert translate("iosxe", model) == native + "!\n"
    assert parse("iosxe", translate("iosxe", model)) == model


@pytest.mark.parametrize("values", [(1, 1, 1), (1, 2, 600000), (50, 200, 5000), (10, 20, 30)])
def test_iosxe_spf_throttle_accepts_ordered_inclusive_bounds(values):
    command = "timers throttle spf " + " ".join(map(str, values))
    process = parse("iosxe", f"router ospf 1\n {command}\n")[ROOT]["routing"]["ospfv2-process"][0]
    assert process["iosxe-spf-throttle"] == dict(zip(("start", "hold", "max-wait"), values))


@pytest.mark.parametrize(
    "commands",
    [
        "timers throttle spf 0 200 5000",
        "timers throttle spf 50 0 5000",
        "timers throttle spf 50 200 0",
        "timers throttle spf 50 200 600001",
        "timers throttle spf 201 200 5000",
        "timers throttle spf 50 5001 5000",
        "timers throttle spf 50 200",
        "timers throttle spf 50 200 5000 extra",
        "timers throttle spf 50 200 5000\n timers throttle spf 60 200 5000",
    ],
)
def test_bad_or_duplicate_iosxe_spf_throttle_is_rejected(commands):
    with pytest.raises(ConfigError):
        parse("iosxe", f"router ospf 1\n {commands}\n")


@pytest.mark.parametrize("target", ["ios", "iosxe_sdwan", "iosxr", "nxos", "eos", "vyos"])
def test_iosxe_spf_throttle_cannot_render_on_another_platform(target):
    model = parse("iosxe", f"router ospf 1\n {COMMAND}\n")
    with pytest.raises(ConfigError):
        translate(target, model)


def test_invalid_model_order_is_rejected_and_xr_profile_remains_unchanged():
    model = parse("iosxe", f"router ospf 1\n {COMMAND}\n")
    altered = copy.deepcopy(model)
    altered[ROOT]["routing"]["ospfv2-process"][0]["iosxe-spf-throttle"]["start"] = 201
    with pytest.raises(ConfigError):
        validate(altered)

    xr = "router ospf CORE\n timers throttle spf 50 200 5000\n"
    xr_model = parse("iosxr", xr)
    process = xr_model[ROOT]["routing"]["ospfv2-process"][0]
    assert process["iosxr-spf-throttle"] == {"start": 50, "hold": 200, "max-wait": 5000}
    assert translate("iosxr", xr_model) == xr + "!\n"
    with pytest.raises(ConfigError):
        translate("iosxe", xr_model)
