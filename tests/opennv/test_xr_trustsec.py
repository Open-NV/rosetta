import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import Statement, inspect
from opennv_rosetta.xr_trustsec import Projection, render, validate

NATIVE = "hw-module cts-enable all\n"
EXPECTED = {"profile": "iosxr", "cts-enable-all": True}


def test_asr9000_cts_enable_projects_and_round_trips():
    projection = Projection("iosxr")
    for statement in inspect("iosxr", NATIVE).statements:
        assert projection.consume(statement)
    assert projection.data() == EXPECTED
    assert render("iosxr", EXPECTED) == NATIVE


def test_empty_projection_has_no_configuration():
    assert Projection("iosxr").data() is None


@pytest.mark.parametrize(
    "command",
    [
        "hw-module cts-enable",
        "hw-module cts-enable all location 0/1/CPU0",
        "hw-module cts-enable interface TenGigE0/0/0/0",
        "hw-module cts enable all",
        "no hw-module cts-enable all",
    ],
)
def test_unknown_or_incomplete_cts_commands_fail_closed(command):
    projection = Projection("iosxr")
    with pytest.raises(ConfigError):
        projection.consume(Statement(1, (), command))


def test_wrong_scope_and_duplicate_enable_fail_closed():
    projection = Projection("iosxr")
    with pytest.raises(ConfigError):
        projection.consume(Statement(1, ("interface TenGigE0/0/0/0",), NATIVE.strip()))

    projection = Projection("iosxr")
    projection.consume(Statement(1, (), NATIVE.strip()))
    with pytest.raises(ConfigError):
        projection.consume(Statement(2, (), NATIVE.strip()))


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "ios", "cts-enable-all": True},
        {"profile": "iosxr", "cts-enable-all": False},
        {"profile": "iosxr", "cts-enable-all": 1},
        {"profile": "iosxr", "cts-enable-all": True, "location": "0/0/CPU0"},
        {"profile": "iosxr"},
        ["iosxr", True],
    ],
)
def test_model_rejects_wrong_profile_types_and_unknown_fields(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_render_rejects_other_platform():
    with pytest.raises(ConfigError):
        render("nxos", EXPECTED)
