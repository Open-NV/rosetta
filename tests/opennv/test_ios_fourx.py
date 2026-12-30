"""Classic IOS FourX port-group operation-mode projection."""

import json
from pathlib import Path

import pytest
from yangson.datamodel import DataModel
from yangson.exceptions import YangsonException

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.ethernet_breakout import Projection, render, validate
from opennv_rosetta.native import inspect

ROOT = Path(__file__).resolve().parents[2]
YANG_DIR = ROOT / "opennv_rosetta/yang"


def _project(native):
    projection = Projection("ios")
    for statement in inspect("ios", native).statements:
        projection.consume(statement)
    return projection.data()


def _yang():
    library = {
        "ietf-yang-library:modules-state": {
            "module-set-id": "ios-fourx-test",
            "module": [
                {
                    "name": "opennv-rosetta",
                    "revision": "2026-12-30",
                    "namespace": "urn:opennv:rosetta",
                    "conformance-type": "implement",
                }
            ],
        }
    }
    return DataModel(json.dumps(library), [str(YANG_DIR)])


@pytest.mark.parametrize(
    ("native", "expected"),
    [
        (
            "hw-module slot 1 operation-mode port-group 2 TenGigabitEthernet\n",
            {
                "profile": "ios",
                "ios-port-group-operation": [
                    {
                        "context": "standalone",
                        "slot": 1,
                        "port-group": 2,
                        "interface-type": "TenGigabitEthernet",
                    }
                ],
            },
        ),
        (
            "hw-module switch 1 slot 13 operation-mode port-group 1 tEnGiGaBiTeThErNeT\n"
            "hw-module switch 2 slot 13 operation-mode port-group 2 TENgigabitethernet\n",
            {
                "profile": "ios",
                "ios-port-group-operation": [
                    {
                        "context": "switch-1",
                        "slot": 13,
                        "port-group": 1,
                        "interface-type": "TenGigabitEthernet",
                    },
                    {
                        "context": "switch-2",
                        "slot": 13,
                        "port-group": 2,
                        "interface-type": "TenGigabitEthernet",
                    },
                ],
            },
        ),
        (
            "hw-module slot 1 operation-mode port-group 1 fortyGigabitEthernet\n"
            "hw-module slot 1 operation-mode port-group 4 FORTYGIGABITETHERNET\n",
            {
                "profile": "ios",
                "ios-port-group-operation": [
                    {
                        "context": "standalone",
                        "slot": 1,
                        "port-group": 1,
                        "interface-type": "fortyGigabitEthernet",
                    },
                    {
                        "context": "standalone",
                        "slot": 1,
                        "port-group": 4,
                        "interface-type": "fortyGigabitEthernet",
                    },
                ],
            },
        ),
    ],
)
def test_native_parse_render_and_yang_round_trip(native, expected):
    model = _project(native)
    assert model == expected
    canonical = (
        native.replace("tEnGiGaBiTeThErNeT", "TenGigabitEthernet")
        .replace("TENgigabitethernet", "TenGigabitEthernet")
        .replace("FORTYGIGABITETHERNET", "fortyGigabitEthernet")
    )
    assert render("ios", model) == canonical
    yang = _yang().from_raw({"opennv-rosetta:device": {"ethernet-breakout": model}})
    yang.validate()


def test_public_parse_translate_path():
    native = "hw-module switch 2 slot 3 operation-mode port-group 2 TenGigabitEthernet\n"
    model = parse("ios", native)
    feature = model["opennv-rosetta:device"]["ethernet-breakout"]
    assert feature == _project(native)
    assert "hw-module switch 2 slot 3 operation-mode port-group 2 TenGigabitEthernet" in translate(
        "ios", model
    )


@pytest.mark.parametrize(
    "native",
    [
        "hw-module switch 1 slot 1 operation-mode port-group 1 fortyGigabitEthernet\n",
        "hw-module slot 1 operation-mode port-group 3 TenGigabitEthernet\n",
        "hw-module slot 14 operation-mode port-group 1 TenGigabitEthernet\n",
        "hw-module switch 3 slot 1 operation-mode port-group 1 TenGigabitEthernet\n",
        "hw-module slot 1 operation-mode port-group 0 TenGigabitEthernet\n",
        "hw-module slot 1 operation-mode port-group 1 gigabitEthernet\n",
        "hw-module slot 1 operation-mode port-group 1 TenGigabitEthernet extra\n",
        "hw-module switch 1 slot 1 operation-mode port-group 1 TenGigabitEthernet\n"
        "hw-module slot 1 operation-mode port-group 2 TenGigabitEthernet\n",
        "hw-module slot 1 operation-mode port-group 1 TenGigabitEthernet\n"
        "hw-module slot 1 operation-mode port-group 2 fortyGigabitEthernet\n",
    ],
)
def test_invalid_or_conflicting_native_fails_closed(native):
    with pytest.raises(ConfigError):
        _project(native)


@pytest.mark.parametrize(
    "model",
    [
        {
            "profile": "ios",
            "ios-port-group-operation": [
                {
                    "context": "switch-1",
                    "slot": 1,
                    "port-group": 1,
                    "interface-type": "fortyGigabitEthernet",
                }
            ],
        },
        {
            "profile": "ios",
            "ios-port-group-operation": [
                {
                    "context": "standalone",
                    "slot": 1,
                    "port-group": 3,
                    "interface-type": "TenGigabitEthernet",
                }
            ],
        },
        {
            "profile": "ios",
            "ios-port-group-operation": [
                {
                    "context": "standalone",
                    "slot": True,
                    "port-group": 1,
                    "interface-type": "TenGigabitEthernet",
                }
            ],
        },
        {
            "profile": "ios",
            "ios-port-group-operation": [
                {"context": [], "slot": 1, "port-group": 1, "interface-type": "TenGigabitEthernet"}
            ],
        },
        {
            "profile": "ios",
            "ios-port-group-operation": [
                {
                    "context": "standalone",
                    "slot": 1,
                    "port-group": 1,
                    "interface-type": "TenGigabitEthernet",
                },
                {
                    "context": "switch-1",
                    "slot": 2,
                    "port-group": 1,
                    "interface-type": "TenGigabitEthernet",
                },
            ],
        },
    ],
)
def test_bad_typed_model_rejected(model):
    with pytest.raises(ConfigError):
        validate(model)


def test_yang_rejects_out_of_range_mixed_context_and_vss_40g():
    good = _project("hw-module switch 1 slot 1 operation-mode port-group 1 TenGigabitEthernet\n")
    root = "opennv-rosetta:device"
    bad_context = {
        "profile": "ios",
        "ios-port-group-operation": [
            *good["ios-port-group-operation"],
            {
                "context": "standalone",
                "slot": 2,
                "port-group": 1,
                "interface-type": "TenGigabitEthernet",
            },
        ],
    }
    bad_40g = {
        "profile": "ios",
        "ios-port-group-operation": [
            {
                "context": "switch-1",
                "slot": 1,
                "port-group": 1,
                "interface-type": "fortyGigabitEthernet",
            }
        ],
    }
    for model in (bad_context, bad_40g):
        with pytest.raises(YangsonException):
            _yang().from_raw({root: {"ethernet-breakout": model}}).validate()


def test_cross_profile_projection_rejects_ios_command():
    with pytest.raises(ConfigError):
        parse("iosxe", "hw-module slot 1 operation-mode port-group 1 TenGigabitEthernet\n")


def test_ios_fourx_does_not_claim_unrelated_hw_module_commands():
    projection = Projection("ios")
    statement = inspect("ios", "hw-module uplink mode 1\n").statements[0]
    assert projection.consume(statement) is False
    assert projection.data() is None

    malformed = inspect("ios", "hw-module slot 1 operation-mode port-group bad\n").statements[0]
    with pytest.raises(ConfigError):
        projection.consume(malformed)
