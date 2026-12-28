import json

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import translate


@pytest.mark.parametrize(
    "config",
    [
        {"WARM_RESTART": {"teamd": {"teamsyncd_timer": "1"}}},
        {"WARM_RESTART": {"teamd": {"teamsyncd_timer": "3600"}}},
        {"WARM_RESTART": {"swss": {"neighsyncd_timer": "1"}}},
        {"WARM_RESTART": {"swss": {"neighsyncd_timer": "9999"}}},
        {
            "WARM_RESTART": {
                "bgp": {"bgp_timer": "90", "bgp_eoiu": "true"},
                "teamd": {"teamsyncd_timer": "120"},
                "swss": {"neighsyncd_timer": "500"},
            }
        },
    ],
)
def test_teamd_swss_and_combined_warm_restart_round_trip(config):
    candidate = parse("sonic", json.dumps(config))
    assert json.loads(translate("sonic", candidate)) == config


@pytest.mark.parametrize(
    "config",
    [
        {"WARM_RESTART": {"teamd": {"teamsyncd_timer": "0"}}},
        {"WARM_RESTART": {"teamd": {"teamsyncd_timer": "3601"}}},
        {"WARM_RESTART": {"swss": {"neighsyncd_timer": "0"}}},
        {"WARM_RESTART": {"swss": {"neighsyncd_timer": "10000"}}},
        {"WARM_RESTART": {"teamd": {"neighsyncd_timer": "10"}}},
        {"WARM_RESTART": {"swss": {"teamsyncd_timer": "10"}}},
        {"WARM_RESTART": {"teamd": {"teamsyncd_timer": "10", "bgp_eoiu": "true"}}},
        {"WARM_RESTART": {"system": {"teamsyncd_timer": "10"}}},
    ],
)
def test_invalid_teamd_swss_warm_restart_rows_are_rejected(config):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(config))


@pytest.mark.parametrize(
    "row",
    [
        {"module": "teamd", "timer": 10},
        {"module": "teamd", "teamsyncd-timer": 3601},
        {"module": "swss", "neighsyncd-timer": 10000},
        {"module": "swss", "eoiu": False},
        {"module": "bgp", "teamsyncd-timer": 2},
    ],
)
def test_invalid_warm_restart_model_rows_are_rejected(row):
    from opennv_rosetta.sonic_ops import validate

    with pytest.raises(ConfigError):
        validate({"profile": "sonic", "warm-restart-module": [row]})


@pytest.mark.parametrize(
    "module,valid",
    [("bgp", "bgp_timer"), ("teamd", "teamsyncd_timer"), ("swss", "neighsyncd_timer")],
)
@pytest.mark.parametrize(
    "unexpected", ["bgp_timer", "bgp_eoiu", "teamsyncd_timer", "neighsyncd_timer", "other_timer"]
)
def test_foreign_field_is_never_dropped_from_an_otherwise_valid_row(module, valid, unexpected):
    values = {valid: "30", unexpected: ("true" if unexpected == "bgp_eoiu" else "50")}
    native = {"WARM_RESTART": {module: values}}
    if unexpected == valid or (module == "bgp" and unexpected == "bgp_eoiu"):
        assert json.loads(translate("sonic", parse("sonic", json.dumps(native)))) == native
    else:
        with pytest.raises(ConfigError):
            parse("sonic", json.dumps(native))
