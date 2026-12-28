"""Typed tests for a bounded SONiC route redistribution projection."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.sonic_redistribution import Projection, config_db, render, validate

ROOT = Path(__file__).parents[2]
CASE_ID = "sonic-redistribute-static-bgp"


def _fixture():
    cases = json.loads((ROOT / "fixtures/research/sonic.json").read_text(encoding="utf-8"))
    return next(case["native"] for case in cases if case["id"] == CASE_ID)


def _project(native):
    projection = Projection("sonic")
    for statement in inspect("sonic", native).statements:
        projection.consume(statement)
    return projection.data()


def test_existing_redistribution_case_round_trips():
    native = _fixture()
    data = _project(native)
    assert data == {
        "profile": "sonic",
        "route-map-set": [{"name": "LAB-REDIST"}],
        "route-map-statement": [
            {"name": "LAB-REDIST", "sequence": 10, "action": "permit", "match-protocol": "static"}
        ],
        "redistribution": [
            {
                "vrf": "default",
                "source-protocol": "static",
                "destination-protocol": "bgp",
                "address-family": "ipv4",
                "route-map": "LAB-REDIST",
            }
        ],
    }
    assert config_db(data) == json.loads(native)
    assert _project(render("sonic", data)) == data


def test_isolated_route_map_statement_is_accepted_without_external_refs():
    data = _project(
        '{"ROUTE_MAP":{"LAB-REDIST|20":{"route_operation":"deny","match_protocol":"connected"}}}'
    )
    assert data["route-map-statement"] == [
        {"name": "LAB-REDIST", "sequence": 20, "action": "deny", "match-protocol": "connected"}
    ]


def test_redistribution_metric_and_ipv6_family_are_preserved():
    native = '{"ROUTE_REDISTRIBUTE":{"default|connected|bgp|ipv6":{"metric":"42"}}}'
    data = _project(native)
    assert data["redistribution"][0]["metric"] == 42
    assert config_db(data) == json.loads(native)


@pytest.mark.parametrize(
    "native",
    [
        '{"ROUTE_MAP_SET":{"M":{"name":"wrong"}}}',
        '{"ROUTE_MAP":{"M|0":{"route_operation":"permit"}}}',
        '{"ROUTE_MAP":{"M|65536":{"route_operation":"permit"}}}',
        '{"ROUTE_MAP":{"M|10":{"route_operation":"permit","set_med":"7"}}}',
        '{"ROUTE_MAP":{"M|10":{"route_operation":"accept"}}}',
        '{"ROUTE_MAP":{"M|10":{"route_operation":"permit","match_protocol":"rip"}}}',
        '{"ROUTE_REDISTRIBUTE":{"default|bgp|bgp|ipv4":{}}}',
        '{"ROUTE_REDISTRIBUTE":{"default|static|bgp|ipv5":{}}}',
        '{"ROUTE_REDISTRIBUTE":{"default|static|bgp|ipv4":{"route_map":["A","B"]}}}',
        '{"ROUTE_REDISTRIBUTE":{"default|static|bgp|ipv4":{"metric":"4294967296"}}}',
        '{"ROUTE_REDISTRIBUTE":{"default|static|bgp|ipv4":{"route_map":["M"]}},"ROUTE_MAP_SET":{"N":{"name":"N"}}}',
    ],
)
def test_invalid_native_rows_fail_closed(native):
    with pytest.raises(ConfigError):
        _project(native)


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "eos", "redistribution": []},
        {
            "profile": "sonic",
            "redistribution": [
                {
                    "vrf": "default",
                    "source-protocol": "static",
                    "destination-protocol": "bgp",
                    "address-family": "ipv4",
                    "metric": True,
                }
            ],
        },
        {
            "profile": "sonic",
            "route-map-statement": [
                {"name": "M", "sequence": 1, "action": "permit", "unknown": "x"}
            ],
        },
        {
            "profile": "sonic",
            "route-map-statement": [{"name": "M", "sequence": 1, "action": []}],
        },
        {
            "profile": "sonic",
            "route-map-statement": [
                {"name": "M", "sequence": 1, "action": "permit", "match-protocol": []}
            ],
        },
        {
            "profile": "sonic",
            "route-map-set": [{"name": "M"}],
            "route-map-statement": [{"name": "OTHER", "sequence": 1, "action": "permit"}],
        },
        {
            "profile": "sonic",
            "route-map-set": [{"name": "M"}],
            "redistribution": [
                {
                    "vrf": "default",
                    "source-protocol": "static",
                    "destination-protocol": "bgp",
                    "address-family": "ipv4",
                    "route-map": "MISSING",
                }
            ],
        },
        {
            "profile": "sonic",
            "redistribution": [
                {
                    "vrf": 4,
                    "source-protocol": "static",
                    "destination-protocol": "bgp",
                    "address-family": "ipv4",
                }
            ],
        },
    ],
)
def test_invalid_typed_candidates_fail_closed(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_unrelated_table_is_not_consumed():
    assert _project('{"DEVICE_METADATA":{"localhost":{"hostname":"lab"}}}') is None
