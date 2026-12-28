"""Typed SONiC SPAN and ERSPAN CONFIG_DB projection tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.device_check import check_device
from opennv_rosetta.sonic_mirror import consume, render, validate

BASE = Path(__file__).parents[2]
FIXTURES = BASE / "fixtures/research/sonic.json"


def _fixture(case_id):
    rows = json.loads(FIXTURES.read_text(encoding="utf-8"))
    row = next(item for item in rows if item["id"] == case_id)
    return row["native"]


@pytest.mark.parametrize("case_id", ["sonic-mirror-session", "sonic-erspan-capture"])
def test_existing_mirror_cases_parse_and_roundtrip(case_id):
    native = _fixture(case_id)
    candidate = parse("sonic", native)
    assert candidate[ROOT]["sonic-mirroring"]["profile"] == "sonic"
    assert parse("sonic", translate("sonic", candidate)) == candidate


def test_span_projection_preserves_native_scope_and_fields():
    candidate = parse("sonic", _fixture("sonic-mirror-session"))
    session = candidate[ROOT]["sonic-mirroring"]["session"][0]
    assert session == {
        "name": "LAB_SPAN",
        "type": "span",
        "source-port": "Ethernet8",
        "destination-port": "Ethernet12",
        "direction": "both",
    }


def test_erspan_projection_preserves_native_scope_and_fields():
    candidate = parse("sonic", _fixture("sonic-erspan-capture"))
    session = candidate[ROOT]["sonic-mirroring"]["session"][0]
    assert session == {
        "name": "LAB_ERSPAN",
        "type": "erspan",
        "source-port": "Ethernet8",
        "source-address": "192.0.2.8",
        "destination-address": "198.51.100.90",
        "gre-type": "0x88BE",
        "direction": "rx",
        "dscp": 10,
        "ttl": 32,
    }


def test_mirror_render_has_exact_config_db_table_and_string_scalars():
    native = json.loads(_fixture("sonic-erspan-capture"))
    model = parse("sonic", json.dumps(native))[ROOT]["sonic-mirroring"]
    assert render(model) == native
    rendered = json.loads(translate("sonic", parse("sonic", json.dumps(native))))
    assert rendered["MIRROR_SESSION"]["LAB_ERSPAN"]["dscp"] == "10"
    assert rendered["MIRROR_SESSION"]["LAB_ERSPAN"]["ttl"] == "32"


def test_device_check_requires_platform_capability_review():
    report = check_device("sonic", _fixture("sonic-mirror-session"))
    assert report.candidate.round_trip
    assert "sonic-mirror-capability-review-required" in report.candidate.issues


@pytest.mark.parametrize(
    "fields",
    [
        {"type": "SPAN", "src_port": "Ethernet8", "dst_port": "Ethernet12"},
        {
            "type": "SPAN",
            "src_port": "Ethernet8",
            "dst_port": "Ethernet12",
            "direction": "BOTH",
            "queue": "2",
        },
        {
            "type": "SPAN",
            "src_port": "Ethernet8",
            "dst_port": "PortChannel12",
            "direction": "BOTH",
        },
        {
            "type": "ERSPAN",
            "src_port": "Ethernet8",
            "src_ip": "192.0.2.8",
            "dst_ip": "2001:db8::1",
            "gre_type": "0x88BE",
            "direction": "RX",
            "dscp": "10",
            "ttl": "32",
        },
        {
            "type": "ERSPAN",
            "src_port": "Ethernet8",
            "src_ip": "192.0.2.8",
            "dst_ip": "198.51.100.90",
            "gre_type": "0x88BE",
            "direction": "RX",
            "dscp": "64",
            "ttl": "32",
        },
        {
            "type": "ERSPAN",
            "src_port": "Ethernet8",
            "src_ip": "192.0.2.8",
            "dst_ip": "198.51.100.90",
            "gre_type": "0x10000",
            "direction": "RX",
            "dscp": "10",
            "ttl": "32",
        },
        {
            "type": "ERSPAN",
            "src_port": "Ethernet8",
            "src_ip": "192.0.2.8",
            "dst_ip": "198.51.100.90",
            "gre_type": "0x88BE",
            "direction": "RX",
            "dscp": True,
            "ttl": "32",
        },
        {"type": "HWSFLOW", "src_port": "Ethernet8"},
    ],
)
def test_invalid_native_mirror_shape_fails_closed(fields):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({"MIRROR_SESSION": {"LAB": fields}}))


@pytest.mark.parametrize(
    "session",
    [
        {
            "name": "LAB",
            "type": "span",
            "source-port": "Ethernet1",
            "destination-port": "PortChannel1",
            "direction": "both",
        },
        {
            "name": "LAB",
            "type": "erspan",
            "source-port": "Ethernet1",
            "source-address": "192.0.2.1",
            "destination-address": "198.51.100.1",
            "gre-type": "0x88BE",
            "direction": "rx",
            "dscp": 64,
            "ttl": 32,
        },
        {
            "name": "LAB",
            "type": "erspan",
            "source-port": "Ethernet1",
            "source-address": "192.0.2.1",
            "destination-address": "198.51.100.1",
            "gre-type": "0x88BE",
            "direction": "rx",
            "dscp": 1,
            "ttl": 32,
            "queue": 1,
        },
    ],
)
def test_invalid_preconstructed_mirror_model_fails_closed(session):
    with pytest.raises(ConfigError):
        validate({"profile": "sonic", "session": [session]})


def test_cross_profile_mirror_data_is_rejected():
    candidate = parse("sonic", _fixture("sonic-mirror-session"))
    with pytest.raises(ConfigError):
        translate("ios", candidate)


def test_duplicate_sessions_fail_in_consumer_and_candidate_validator():
    sessions = []
    fields = {
        "type": "SPAN",
        "src_port": "Ethernet8",
        "dst_port": "Ethernet12",
        "direction": "BOTH",
    }
    assert consume(sessions, "MIRROR_SESSION", "LAB", fields)
    with pytest.raises(ConfigError):
        consume(sessions, "MIRROR_SESSION", "LAB", fields)
    duplicate = sessions + [dict(sessions[0])]
    with pytest.raises(ConfigError):
        validate({"profile": "sonic", "session": duplicate})


@pytest.mark.parametrize("gre", ["65536", "98765"])
def test_gre_field_is_bounded_to_sixteen_bits(gre):
    row = json.loads(_fixture("sonic-erspan-capture"))
    row["MIRROR_SESSION"]["LAB_ERSPAN"]["gre_type"] = gre
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(row))


def test_mirror_port_conflict_and_session_overlay():
    from opennv_rosetta import merge

    def session(name, src, dst):
        return parse(
            "sonic",
            json.dumps(
                {
                    "MIRROR_SESSION": {
                        name: {"type": "SPAN", "src_port": src, "dst_port": dst, "direction": "RX"}
                    }
                }
            ),
        )

    left = session("A", "Ethernet0", "Ethernet4")
    right = session("B", "Ethernet8", "Ethernet12")
    both = merge(right, left)
    assert parse("sonic", translate("sonic", both)) == both
    assert len(both[ROOT]["sonic-mirroring"]["session"]) == 2
    with pytest.raises(ConfigError):
        session("A", "Ethernet8", "Ethernet8")
    with pytest.raises(ConfigError):
        merge(session("A", "Ethernet0", "Ethernet16"), left)
    with pytest.raises(ConfigError):
        merge(session("B", "Ethernet4", "Ethernet8"), left)
    with pytest.raises(ConfigError):
        validate({"profile": "sonic", "session": []})
