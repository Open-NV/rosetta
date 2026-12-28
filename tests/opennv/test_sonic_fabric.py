"""Typed tests for SONiC SAG and EVPN global CONFIG_DB tables."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.sonic_fabric import Projection, config_db, render, validate

ROOT = Path(__file__).parents[2]


def _fixture(case_id):
    rows = json.loads((ROOT / "fixtures/research/sonic.json").read_text(encoding="utf-8"))
    return next(case["native"] for case in rows if case["id"] == case_id)


def _project(native):
    projection = Projection("sonic")
    for statement in inspect("sonic", native).statements:
        projection.consume(statement)
    return projection.data()


@pytest.mark.parametrize(
    "case_id",
    ["sonic-sag-gateway", "sonic-evpn-mh-delay"],
)
def test_existing_fabric_cases_round_trip_typed_config_db(case_id):
    data = _project(_fixture(case_id))
    assert data is not None
    validate(data)
    assert _project(json.dumps(config_db(data))) == data
    assert json.loads(render("sonic", data)) == config_db(data)


def test_sag_requires_global_singleton_and_gateway_mac():
    native = json.dumps({"SAG": {"GLOBAL": {"gateway_mac": "02:00:00:00:31:40"}}})
    data = _project(native)
    assert data == {"profile": "sonic", "sag": {"gateway-mac": "02:00:00:00:31:40"}}
    assert config_db(data) == json.loads(native)


def test_evpn_mh_preserves_partial_timer_row_and_zero_boundary():
    native = json.dumps(
        {"EVPN_MH_GLOBAL": {"default": {"startup_delay": "0", "mac_holdtime": "86400"}}}
    )
    data = _project(native)
    assert data["evpn-mh"] == {"startup-delay": 0, "mac-holdtime": 86400}
    assert config_db(data) == {
        "EVPN_MH_GLOBAL": {"default": {"startup_delay": "0", "mac_holdtime": "86400"}}
    }


@pytest.mark.parametrize(
    "native",
    [
        '{"SAG":{"not-global":{"gateway_mac":"02:00:00:00:31:40"}}}',
        '{"SAG":{"GLOBAL":{}}}',
        '{"SAG":{"GLOBAL":{"gateway_mac":"01:00:00:00:00:01"}}}',
        '{"SAG":{"GLOBAL":{"gateway_mac":"02:00:00:00:00:01","unknown":"x"}}}',
        '{"EVPN_MH_GLOBAL":{"other":{"startup_delay":"300"}}}',
        '{"EVPN_MH_GLOBAL":{"default":{"startup_delay":"3601"}}}',
        '{"EVPN_MH_GLOBAL":{"default":{"mac_holdtime":"86401"}}}',
        '{"EVPN_MH_GLOBAL":{"default":{"startup_delay":true}}}',
        '{"EVPN_MH_GLOBAL":{"default":{"unknown":"1"}}}',
    ],
)
def test_invalid_rows_fail_closed(native):
    with pytest.raises(ConfigError):
        _project(native)


def test_unrelated_config_db_table_is_not_consumed():
    assert _project('{"DEVICE_METADATA":{"localhost":{"hostname":"lab"}}}') is None


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "eos", "sag": {"gateway-mac": "02:00:00:00:00:01"}},
        {"profile": "sonic", "evpn-mh": {}},
        {"profile": "sonic", "sag": {"gateway-mac": "01:00:00:00:00:01"}},
        {"profile": "sonic", "evpn-mh": {"startup-delay": True}},
        {"profile": "sonic", "evpn-mh": {"startup-delay": 3601}},
        {"profile": "sonic", "sag": {"gateway-mac": "02:00:00:00:00:01", "extra": "x"}},
    ],
)
def test_invalid_typed_candidates_fail_closed(data):
    with pytest.raises(ConfigError):
        validate(data)
