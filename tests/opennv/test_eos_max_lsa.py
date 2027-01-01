"""EOS OSPFv2 max-lsa syntax and typed round trips."""

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate, validate
from opennv_rosetta.openconfig import to_openconfig


def process(model):
    return model[ROOT]["routing"]["ospfv2-process"][0]


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        (
            "max-lsa 8000 40 ignore-time 6 ignore-count 3 reset-time 20",
            {
                "maximum-lsa": 8000,
                "warning-percent": 40,
                "ignore-time": 6,
                "ignore-count": 3,
                "reset-time": 20,
            },
        ),
        ("max-lsa 12000", {"maximum-lsa": 12000}),
        ("max-lsa 0", {"maximum-lsa": 0}),
    ],
)
def test_eos_max_lsa_round_trip(command, expected):
    native = f"router ospf 42\n {command}\n"
    model = parse("eos", native)
    assert process(model)["eos-max-lsa"] == expected
    assert parse("eos", translate("eos", model)) == model


@pytest.mark.parametrize(
    "command",
    [
        "max-lsa",
        "max-lsa 100001",
        "max-lsa -1",
        "max-lsa 010",
        "max-lsa 8000 24",
        "max-lsa 8000 100",
        "max-lsa 8000 ignore-time 0",
        "max-lsa 8000 ignore-time 61",
        "max-lsa 8000 ignore-count 21",
        "max-lsa 8000 reset-time 61",
        "max-lsa 8000 ignore-count 3 ignore-time 6",
        "max-lsa 8000 40 41",
        "max-lsa 8000 ignore-time 6 ignore-time 7",
    ],
)
def test_invalid_or_duplicate_max_lsa_options_are_rejected(command):
    with pytest.raises(ConfigError):
        parse("eos", f"router ospf 42\n {command}\n")


def test_duplicate_max_lsa_and_non_eos_targets_are_rejected():
    with pytest.raises(ConfigError):
        parse("eos", "router ospf 42\n max-lsa 12000\n max-lsa 8000\n")
    with pytest.raises(ConfigError):
        parse("ios", "router ospf 42\n max-lsa 12000\n")
    model = parse("eos", "router ospf 42\n max-lsa 12000\n")
    for target in ("ios", "iosxe", "nxos", "iosxr", "vyos"):
        with pytest.raises(ConfigError):
            translate(target, model)


def test_max_lsa_is_not_projected_to_openconfig():
    model = parse("eos", "router ospf 42\n max-lsa 12000\n")
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="eos")


@pytest.mark.parametrize(
    "value",
    [
        {"maximum-lsa": True},
        {"maximum-lsa": 100001},
        {"maximum-lsa": 1, "warning-percent": 24},
        {"maximum-lsa": 1, "ignore-time": 61},
        {"maximum-lsa": 1, "ignore-count": 21},
        {"maximum-lsa": 1, "reset-time": 61},
        {"maximum-lsa": 1, "surprise": 2},
    ],
)
def test_invalid_typed_max_lsa_is_rejected(value):
    model = parse("eos", "router ospf 42\n max-lsa 12000\n")
    process(model)["eos-max-lsa"] = value
    with pytest.raises(ConfigError):
        validate(model)
