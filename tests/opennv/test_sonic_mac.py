"""Tests for the Netberg SONiC MAC-qualified ACL subset."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT as DEVICE_ROOT
from opennv_rosetta import parse, translate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.sonic_mac import Projection, config_db, render, validate

ROOT = Path(__file__).parents[2]
FIXTURE_FILE = ROOT / "fixtures/research/sonic.json"


def _fixture(case_id):
    rows = json.loads(FIXTURE_FILE.read_text(encoding="utf-8"))
    return next(case["native"] for case in rows if case["id"] == case_id)


def _project(native):
    statements = inspect("sonic", native).statements
    projection = Projection("sonic")
    projection.prepare(statements)
    claimed = [projection.consume(statement) for statement in statements]
    return projection, claimed


@pytest.mark.parametrize(
    "case_id,expected",
    [
        (
            "sonic-netberg-mac-acl-source-match",
            {
                "source-mac": "02:00:5e:10:00:01",
                "ip-type": "IP",
                "type": "L3",
            },
        ),
        (
            "sonic-netberg-mac-acl-destination-v6",
            {
                "destination-mac": "02:00:5e:10:00:02",
                "ip-type": "IPV6ANY",
                "type": "L3V6",
            },
        ),
    ],
)
def test_netberg_mac_acl_samples_are_typed_and_round_trip(case_id, expected):
    projection, claimed = _project(_fixture(case_id))
    assert all(claimed)
    data = projection.data()
    validate(data)
    rule = data["table"][0]["mac-entry"][0]
    assert {key: rule[key] for key in expected if key != "type"} == {
        key: value for key, value in expected.items() if key != "type"
    }
    assert data["table"][0]["type"] == expected["type"]
    native = config_db(data)
    assert _project(json.dumps(native))[0].data() == data
    assert json.loads(render("sonic", data)) == native


@pytest.mark.parametrize(
    "case_id",
    [
        "sonic-netberg-mac-acl-source-match",
        "sonic-netberg-mac-acl-destination-v6",
    ],
)
def test_netberg_samples_round_trip_through_shared_parser(case_id):
    candidate = parse("sonic", _fixture(case_id))
    assert "sonic-mac" in candidate[DEVICE_ROOT]
    assert "packet-filters" not in candidate[DEVICE_ROOT]
    assert parse("sonic", translate("sonic", candidate)) == candidate


def test_preselection_isolated_from_ordinary_ip_acl_rows():
    native = json.dumps(
        {
            "ACL_TABLE": {
                "MAC_POLICY": {
                    "type": "L3",
                    "stage": "ingress",
                    "ports": ["Ethernet0"],
                },
                "IP_POLICY": {
                    "type": "L3",
                    "stage": "ingress",
                    "ports": ["Ethernet4"],
                },
            },
            "ACL_RULE": {
                "MAC_POLICY|M1": {
                    "PACKET_ACTION": "DROP",
                    "PRIORITY": "10",
                    "SRC_MAC": "02:00:00:00:00:01",
                    "IP_TYPE": "IP",
                },
                "IP_POLICY|I1": {
                    "PACKET_ACTION": "DROP",
                    "PRIORITY": "20",
                    "SRC_IP": "192.0.2.0/24",
                    "IP_TYPE": "IP",
                },
            },
        }
    )
    statements = inspect("sonic", native).statements
    projection = Projection("sonic")
    projection.prepare(statements)
    claimed = {statement.command: projection.consume(statement) for statement in statements}
    assert claimed["MAC_POLICY"] is True
    assert claimed["MAC_POLICY|M1"] is True
    assert claimed["IP_POLICY"] is False
    assert claimed["IP_POLICY|I1"] is False
    assert [row["name"] for row in projection.data()["table"]] == ["MAC_POLICY"]


def test_mixed_mac_and_ip_acl_rows_parse_and_translate_without_collision():
    native = json.dumps(
        {
            "ACL_TABLE": {
                "MAC_POLICY": {
                    "type": "L3",
                    "stage": "ingress",
                    "ports": ["Ethernet0"],
                },
                "IP_POLICY": {
                    "type": "L3",
                    "stage": "INGRESS",
                    "ports": ["Ethernet4"],
                },
            },
            "ACL_RULE": {
                "MAC_POLICY|M1": {
                    "PACKET_ACTION": "DROP",
                    "PRIORITY": "10",
                    "SRC_MAC": "02:00:00:00:00:01",
                    "IP_TYPE": "IP",
                },
                "IP_POLICY|I1": {
                    "PACKET_ACTION": "DROP",
                    "PRIORITY": "20",
                    "SRC_IP": "192.0.2.0/24",
                    "IP_TYPE": "IP",
                },
            },
        }
    )
    candidate = parse("sonic", native)
    device = candidate[DEVICE_ROOT]
    assert [row["name"] for row in device["sonic-mac"]["table"]] == ["MAC_POLICY"]
    assert [row["name"] for row in device["packet-filters"]["access-list"]] == ["IP_POLICY"]
    assert parse("sonic", translate("sonic", candidate)) == candidate


def test_empty_projection_does_not_claim_or_emit_regular_acl_tables():
    statements = inspect(
        "sonic",
        json.dumps(
            {
                "ACL_TABLE": {"IP": {"type": "L3", "stage": "ingress", "ports": ["Ethernet0"]}},
                "ACL_RULE": {
                    "IP|R1": {"PACKET_ACTION": "DROP", "PRIORITY": "1", "SRC_IP": "192.0.2.1/32"}
                },
            }
        ),
    ).statements
    projection = Projection("sonic")
    projection.prepare(statements)
    assert all(not projection.consume(statement) for statement in statements)
    assert projection.data() is None


@pytest.mark.parametrize(
    "rule",
    [
        {
            "PACKET_ACTION": "DROP",
            "PRIORITY": "1",
            "SRC_MAC": "02:00:00:00:00:01",
            "DST_MAC": "02:00:00:00:00:02",
        },
        {"PACKET_ACTION": "MIRROR", "PRIORITY": "1", "SRC_MAC": "02:00:00:00:00:01"},
        {"PACKET_ACTION": "DROP", "PRIORITY": "0", "SRC_MAC": "02:00:00:00:00:01"},
        {"PACKET_ACTION": "DROP", "PRIORITY": "1", "SRC_MAC": "01:00:00:00:00:01"},
        {
            "PACKET_ACTION": "DROP",
            "PRIORITY": "1",
            "SRC_MAC": "02:00:00:00:00:01",
            "IP_TYPE": "IPV6ANY",
        },
        {"PACKET_ACTION": "DROP", "PRIORITY": "1", "SRC_MAC": "02:00:00:00:00:01", "QUEUE": "2"},
    ],
)
def test_invalid_mac_rule_fails_closed(rule):
    native = json.dumps(
        {
            "ACL_TABLE": {"MAC": {"type": "L3", "stage": "ingress", "ports": ["Ethernet0"]}},
            "ACL_RULE": {"MAC|R1": rule},
        }
    )
    statements = inspect("sonic", native).statements
    projection = Projection("sonic")
    projection.prepare(statements)
    with pytest.raises(ConfigError):
        for statement in statements:
            projection.consume(statement)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda table: table.update(type="MAC"),
        lambda table: table.update(ports=[]),
        lambda table: table["mac-entry"][0].update(priority=True),
        lambda table: table["mac-entry"][0].update(action="accept"),
        lambda table: table["mac-entry"][0].update(source_mac="02:00:00:00:00:01"),
    ],
)
def test_invalid_preconstructed_model_fails_closed(mutate):
    table = {
        "name": "MAC",
        "type": "L3",
        "stage": "INGRESS",
        "ports": ["Ethernet0"],
        "mac-entry": [
            {
                "name": "R1",
                "priority": 10,
                "action": "drop",
                "source-mac": "02:00:00:00:00:01",
                "ip-type": "IP",
            }
        ],
    }
    mutate(table)
    with pytest.raises(ConfigError):
        validate({"profile": "sonic", "table": [table]})


def test_conflicting_table_rows_and_wrong_profile_are_rejected():
    native = json.dumps(
        {
            "ACL_TABLE": {
                "MAC": {"type": "L3", "stage": "ingress", "ports": ["Ethernet0"]},
                "IP": {"type": "L3", "stage": "ingress", "ports": ["Ethernet4"]},
            },
            "ACL_RULE": {
                "MAC|R1": {
                    "PACKET_ACTION": "DROP",
                    "PRIORITY": "1",
                    "SRC_MAC": "02:00:00:00:00:01",
                },
                "IP|R1": {"PACKET_ACTION": "DROP", "PRIORITY": "1", "SRC_IP": "192.0.2.0/24"},
            },
        }
    )
    statements = inspect("sonic", native).statements
    projection = Projection("sonic")
    projection.prepare(statements)
    for statement in statements:
        projection.consume(statement)
    with pytest.raises(ConfigError):
        render("ios", projection.data())


def test_duplicate_key_with_conflicting_row_values_is_rejected():
    statements = inspect("sonic", _fixture("sonic-netberg-mac-acl-source-match")).statements
    projection = Projection("sonic")
    projection.prepare(statements)
    table_statement = next(
        statement for statement in statements if statement.parents == ("ACL_TABLE",)
    )
    projection.consume(table_statement)
    changed = type(table_statement)(
        table_statement.index,
        table_statement.parents,
        table_statement.command,
        {**table_statement.fields, "ports": ["Ethernet4"]},
    )
    with pytest.raises(ConfigError):
        projection.consume(changed)
