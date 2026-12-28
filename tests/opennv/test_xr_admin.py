from dataclasses import FrozenInstanceError

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.xr_admin import (
    SlicePowerSaving,
    XRAdminConfig,
    parse_xr_admin,
    render_xr_admin,
)


def test_admin_config_power_saving_round_trip():
    native = (
        "hw-module power saving location 0/1/CPU0 slice 3\n"
        "no hw-module power saving location 0/1/CPU0 slice 2\n"
    )
    model = parse_xr_admin(native)
    assert model == XRAdminConfig(
        context="admin-config",
        slice_power=(
            SlicePowerSaving("0/1/CPU0", 3, True),
            SlicePowerSaving("0/1/CPU0", 2, False),
        ),
    )
    assert render_xr_admin(model) == native
    with pytest.raises(FrozenInstanceError):
        model.context = "global-config"


@pytest.mark.parametrize(
    "native",
    [
        "",
        "hw-module power saving location 0/1/CPU0 slice 3\n\n",
        " hw-module power saving location 0/1/CPU0 slice 3\n",
        "hw-module power saving location 0/1/cpu0 slice 3\n",
        "hw-module power saving location 0/1/CPU0 slice 0\n",
        "hw-module power saving location 0/1/CPU0 slice 4\n",
        "hw-module power saving location 00/1/CPU0 slice 3\n",
        "hw-module power saving location 0/01/CPU0 slice 3\n",
        "hw-module power saving location 0/1/CPU0 slice 3 extra\n",
        "no no hw-module power saving location 0/1/CPU0 slice 3\n",
        "hw-module power saving location 0/1/CPU0 slice 3\n"
        "no hw-module power saving location 0/1/CPU0 slice 3\n",
    ],
)
def test_rejects_malformed_or_duplicate_assignments(native):
    with pytest.raises(ConfigError):
        parse_xr_admin(native)


@pytest.mark.parametrize(
    "native",
    [
        "router bgp 64512\n",
        "admin\n",
        "configure\n",
        "commit\n",
        "end\n",
        "exit\n",
        "show platform slices\n",
        "hw-module location 0/1/CPU0 slice 3 power-down\n",
        "hw-module power saving location 0/1/CPU0 slice 3\ninterface TenGigE0/0/0/0\n",
    ],
)
def test_rejects_other_modes_exec_and_execution_boundaries(native):
    with pytest.raises(ConfigError):
        parse_xr_admin(native)


@pytest.mark.parametrize(
    "setting",
    [
        SlicePowerSaving("0/1/CPU0", True, True),
        SlicePowerSaving("0/1/CPU0", 1, 1),
        SlicePowerSaving("0/1/cpu0", 1, True),
        SlicePowerSaving("0/01/CPU0", 1, True),
        SlicePowerSaving("0/1/CPU0", 0, True),
        SlicePowerSaving("0/1/CPU0", 4, True),
        SlicePowerSaving("0/1/CPU0", 1, "yes"),
    ],
)
def test_render_rejects_invalid_typed_settings(setting):
    model = XRAdminConfig(context="admin-config", slice_power=(setting,))
    with pytest.raises(ConfigError):
        render_xr_admin(model)


def test_render_rejects_wrong_context_and_mutable_collection():
    with pytest.raises(ConfigError):
        render_xr_admin(XRAdminConfig(context="global-config", slice_power=()))
    with pytest.raises(ConfigError):
        render_xr_admin(XRAdminConfig(context="admin-config", slice_power=[]))


def test_render_rejects_duplicate_targets_even_for_typed_models():
    model = XRAdminConfig(
        context="admin-config",
        slice_power=(
            SlicePowerSaving("0/1/CPU0", 3, True),
            SlicePowerSaving("0/1/CPU0", 3, False),
        ),
    )
    with pytest.raises(ConfigError, match="Duplicate"):
        render_xr_admin(model)


def test_power_cases_stay_separate_from_the_routing_configuration():
    import json
    from pathlib import Path

    from opennv_rosetta import parse, parse_xr_admin, parse_xr_session, render_xr_admin

    source = Path(__file__).resolve().parents[2] / "fixtures/hardware/iosxr.json"
    tested = set()
    for case in json.loads(source.read_text()):
        body = case["native"]
        if "hw-module power saving location" not in body:
            continue
        config = parse_xr_admin(body)
        assert render_xr_admin(config) == body.rstrip("\n") + "\n"
        tested.update(row.enabled for row in config.slice_power)
        with pytest.raises(ConfigError):
            parse("iosxr", body)
        with pytest.raises(ConfigError):
            parse_xr_session(body.rstrip("\n") + "\ncommit\n")
    assert tested == {True, False}
