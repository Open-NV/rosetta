import json

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate


@pytest.mark.parametrize(
    ("native", "expected"),
    [
        ("all", ["all"]),
        ("1000", [1000]),
        ("1000,10000,40000,1600000", [1000, 10000, 40000, 1600000]),
        ("40000,1000,10000", [40000, 1000, 10000]),
    ],
)
def test_adv_speeds_decodes_as_typed_ordered_list_and_round_trips(native, expected):
    config = {"PORT": {"Ethernet0": {"adv_speeds": native}}}
    model = parse("sonic", json.dumps(config))
    row = model[ROOT]["interfaces"]["interface"][0]
    assert row["config"]["sonic-advertised-speeds"] == expected
    assert json.loads(translate("sonic", model)) == config


@pytest.mark.parametrize(
    "native",
    [
        "",
        "ALL",
        "all,1000",
        "0",
        "01",
        "+1",
        "1.0",
        "1,1",
        "1600001",
        "1,,2",
        "1,",
        1000,
        True,
        [1000],
        None,
    ],
)
def test_invalid_adv_speeds_native_values_are_rejected(native):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({"PORT": {"Ethernet0": {"adv_speeds": native}}}))


@pytest.mark.parametrize("value", [[], [0], [1, 1], [1_600_001], [True], ["1000"], ["all", 1000]])
def test_invalid_typed_adv_speeds_values_are_rejected(value):
    model = parse("sonic", '{"PORT":{"Ethernet0":{}}}')
    model[ROOT]["interfaces"]["interface"][0]["config"]["sonic-advertised-speeds"] = value
    with pytest.raises(ConfigError):
        translate("sonic", model)
