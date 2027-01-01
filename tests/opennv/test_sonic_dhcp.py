"""Focused typed tests for the community SONiC DHCP CONFIG_DB subset."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.sonic_dhcp import Projection, config_db, render, validate

ROOT = Path(__file__).parents[2]
CASE_IDS = (
    "sonic-more-dhcp-server-interface-address",
    "sonic-dhcp4-yang-server-only",
    "sonic-dhcp4-yang-range-only",
    "sonic-dhcp4-yang-port-only",
    "sonic-more-dhcp-server-option60-match",
    "sonic-more-dhcp-server-custom-option",
)


def _fixture(case_id):
    rows = json.loads((ROOT / "fixtures/research/sonic.json").read_text(encoding="utf-8"))
    return next(case["native"] for case in rows if case["id"] == case_id)


def _project(native):
    projection = Projection("sonic")
    for statement in inspect("sonic", native).statements:
        projection.consume(statement)
    return projection.data()


@pytest.mark.parametrize("case_id", CASE_IDS)
def test_research_cases_round_trip(case_id):
    native = _fixture(case_id)
    data = _project(native)
    assert data is not None
    validate(data)
    assert config_db(data) == json.loads(native)
    assert _project(render("sonic", data)) == data


def test_dhcp_server_is_relay_target_not_pool():
    assert _project('{"DHCP_SERVER":{"192.0.2.1":{}}}') == {
        "profile": "sonic",
        "relay-target": [{"address": "192.0.2.1"}],
    }
    assert _project(
        '{"DHCP_SERVER_IPV4":{"Vlan100":{"lease_time":"3600","mode":"PORT","netmask":"255.255.255.0","state":"enabled"}}}'
    ) == {
        "profile": "sonic",
        "vlan-server": [
            {
                "name": "Vlan100",
                "lease-time": 3600,
                "mode": "PORT",
                "netmask": "255.255.255.0",
                "state": "enabled",
            }
        ],
    }


def test_combined_candidate_checks_local_references():
    native = json.dumps(
        {
            "DHCP_SERVER_IPV4": {
                "Vlan100": {
                    "customized_options": ["LAB-OPT"],
                    "lease_time": "3600",
                    "mode": "PORT",
                    "netmask": "255.255.255.0",
                    "state": "enabled",
                }
            },
            "DHCP_SERVER_IPV4_CUSTOMIZED_OPTIONS": {
                "LAB-OPT": {"id": "224", "type": "string", "value": "lab"}
            },
            "DHCP_SERVER_IPV4_RANGE": {"LAB_RANGE": {"range": ["192.0.2.10", "192.0.2.20"]}},
            "DHCP_SERVER_IPV4_PORT": {"Vlan100|Ethernet0": {"ranges": ["LAB_RANGE"]}},
        }
    )
    data = _project(native)
    assert data["port-binding"][0]["ranges"] == ["LAB_RANGE"]
    assert data["vlan-server"][0]["customized-options"] == ["LAB-OPT"]


@pytest.mark.parametrize(
    "native",
    [
        '{"DHCP_SERVER":{"bad-ip":{}}}',
        '{"DHCP_SERVER":{"192.0.2.1":{"unexpected":"x"}}}',
        '{"DHCP_SERVER_IPV4":{"Vlan0":{"lease_time":"1","mode":"PORT","netmask":"255.255.255.0","state":"enabled"}}}',
        '{"DHCP_SERVER_IPV4":{"Vlan100":{"lease_time":"0","mode":"PORT","netmask":"255.255.255.0","state":"enabled"}}}',
        '{"DHCP_SERVER_IPV4":{"Vlan100":{"lease_time":"1","mode":"BAD","netmask":"255.255.255.0","state":"enabled"}}}',
        '{"DHCP_SERVER_IPV4_RANGE":{"R":{"range":["192.0.2.20","192.0.2.10"]}}}',
        '{"DHCP_SERVER_IPV4_RANGE":{"R":{"range":["192.0.2.1"]}},"DHCP_SERVER_IPV4_PORT":{"Vlan100|Ethernet0":{"ranges":["MISSING"]}}}',
        '{"DHCP_SERVER_IPV4_PORT":{"Vlan100|Ethernet0":{"ranges":["R"],"ips":["192.0.2.4"]}}}',
        '{"DHCP_SERVER_IPV4_MATCH":{"M":{"type":"option82","value":"x"}}}',
        '{"DHCP_SERVER_IPV4_CUSTOMIZED_OPTIONS":{"O":{"id":"255","value":"x"}}}',
        '{"DHCP_SERVER_IPV4_BINDING":{"x":{}}}',
    ],
)
def test_invalid_native_rows_fail_closed(native):
    with pytest.raises(ConfigError):
        _project(native)


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "eos", "relay-target": [{"address": "192.0.2.1"}]},
        {
            "profile": "sonic",
            "vlan-server": [
                {
                    "name": "Vlan100",
                    "lease-time": True,
                    "mode": "PORT",
                    "netmask": "255.255.255.0",
                    "state": "enabled",
                }
            ],
        },
        {
            "profile": "sonic",
            "custom-option": [{"name": "O", "id": 224, "value": [], "type": "string"}],
        },
        {
            "profile": "sonic",
            "port-binding": [
                {"name": "Vlan100", "port": "Ethernet0", "ranges": ["R"]},
                {"name": "Vlan100", "port": "Ethernet0", "ranges": ["R2"]},
            ],
        },
        {
            "profile": "sonic",
            "vlan-server": [
                {
                    "name": "Vlan100",
                    "lease-time": 1,
                    "mode": "PORT",
                    "netmask": "255.255.255.0",
                    "state": "enabled",
                    "customized-options": ["NOPE"],
                }
            ],
            "custom-option": [],
        },
    ],
)
def test_invalid_typed_candidates_fail_closed(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_unrelated_table_is_not_consumed():
    assert _project('{"DEVICE_METADATA":{"localhost":{"hostname":"lab"}}}') is None
