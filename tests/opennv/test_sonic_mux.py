"""Typed and closed-world checks for SONiC MUX CONFIG_DB projections."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lab.sonic.export_campaign import safe_fixture
from opennv_rosetta.device_check import check_device
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.parsers import parse
from opennv_rosetta.references import check_references
from opennv_rosetta.render import translate
from opennv_rosetta.sonic_mux import Projection, config_db, validate
from opennv_rosetta.sonic_paths import validate as validate_sonic_paths

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = json.loads((ROOT / "lab/sonic/campaign-mux-10.json").read_text(encoding="utf-8"))
FIXTURES = json.loads((ROOT / "fixtures/research/sonic.json").read_text(encoding="utf-8"))
CASES = {row["id"]: row for row in FIXTURES}
CASE_IDS = CAMPAIGN["source_fixture_ids"]


def project(native):
    projection = Projection("sonic")
    for statement in inspect("sonic", native).statements:
        projection.consume(statement)
    return projection.data()


@pytest.mark.parametrize("case_id", CASE_IDS)
def test_all_campaign_cases_round_trip_exact_owned_config_db(case_id):
    native = safe_fixture(CASES[case_id])
    data = project(CASES[case_id]["native"])
    assert data is not None
    validate(data)
    candidate = parse("sonic", CASES[case_id]["native"])
    assert json.loads(translate("sonic", candidate)) == native
    assert config_db(data) == {
        key: value for key, value in native.items() if key in {"MUX_LINKMGR", "MUX_CABLE"}
    }
    assert project(json.dumps(config_db(data), separators=(",", ":"))) == data


@pytest.mark.parametrize("case_id", CASE_IDS)
def test_all_campaign_cases_are_safe_and_have_known_sonic_paths(case_id):
    case = CASES[case_id]
    safe_fixture(case)
    report = validate_sonic_paths(case["native"])
    assert report.unverified_tables == 0
    assert report.unverified_fields == 0
    assert report.invalid_fields == 0


def test_device_check_reports_review_without_inferring_activation():
    native = CASES["sonic-mux-pair-manual"]["native"]
    result = check_device("sonic", native)
    assert result.candidate.round_trip
    assert "sonic-dualtor-topology-and-probe-review-required" in result.candidate.issues
    assert "sonic-mux-automatic-failover-review-required" in result.candidate.issues
    assert result.candidate.unresolved
    assert not any(
        "activated" in issue or "failover-active" in issue for issue in result.candidate.issues
    )


def test_hardware_prober_requires_manual_verification_issue():
    result = check_device("sonic", CASES["sonic-mux-hardware-prober"]["native"])
    assert "sonic-mux-hardware-prober-unverified" in result.candidate.issues
    assert "sonic-dualtor-topology-and-probe-review-required" in result.candidate.issues


def test_reference_check_reports_missing_mux_port():
    candidate = parse(
        "sonic",
        '{"MUX_CABLE":{"Ethernet24":{"server_ipv4":"192.0.2.27/32"}}}',
    )
    issues = check_references(candidate)
    assert any(issue.code == "sonic-mux-port" for issue in issues)


def test_unrelated_tables_do_not_change_mux_projection_or_render_cross_profile_fails():
    native = CASES["sonic-mux-ports"]["native"]
    data = project(native)
    assert data is not None
    assert "PORT" not in config_db(data)
    candidate = parse("sonic", native)
    with pytest.raises(ConfigError):
        translate("nxos", candidate)


@pytest.mark.parametrize(
    "native",
    [
        '{"MUX_LINKMGR":{"LINK_PROBER":{"interval_v4":100}}}',
        '{"MUX_LINKMGR":{"LINK_PROBER":{"interval_v4":"0"}}}',
        '{"MUX_LINKMGR":{"LINK_PROBER":{"interval_v4":"4294967296"}}}',
        '{"MUX_LINKMGR":{"LINK_PROBER":{"interval_v4":"+100"}}}',
        '{"MUX_LINKMGR":{"LINK_PROBER":{"unknown":"1"}}}',
        '{"MUX_CABLE":{"Ethernet2":{"server_ipv4":100}}}',
        '{"MUX_CABLE":{"Ethernet2":{"server_ipv4":"192.0.2.2/24"}}}',
        '{"MUX_CABLE":{"Ethernet2":{"server_ipv4":"255.255.255.255/32"}}}',
        '{"MUX_CABLE":{"Ethernet02":{"server_ipv4":"192.0.2.2/32"}}}',
        '{"MUX_CABLE":{"Ethernet2/1":{"server_ipv4":"192.0.2.2/32"}}}',
        '{"MUX_CABLE":{"Ethernet2":{"soc_ipv4":"198.51.100.2/32"}}}',
        '{"MUX_CABLE":{"Ethernet2":{"cable_type":"active-standby","server_ipv4":"192.0.2.2/32","soc_ipv4":"198.51.100.2/32"}}}',
        '{"MUX_CABLE":{"Ethernet2":{"state":true,"server_ipv4":"192.0.2.2/32"}}}',
        '{"MUX_CABLE":{"Ethernet2":{"server_ipv4":"192.0.2.2/32","mystery":"x"}}}',
        '{"MUX_CABLE":{"Ethernet2":{"server_ipv4":"192.0.2.2/32","unexpected_field":"x"}}}',
    ],
)
def test_malformed_or_unsupported_config_db_fails_closed(native):
    with pytest.raises(ConfigError):
        project(native)


@pytest.mark.parametrize(
    "native",
    [
        '{"MUX_CABLE":{"Ethernet2":{"server_ipv4":"192.0.2.2/32"},"Ethernet3":{"server_ipv4":"192.0.2.2/32"}}}',
        '{"MUX_CABLE":{"Ethernet2":{"server_ipv4":"192.0.2.2/32"},"Ethernet2":{"server_ipv4":"192.0.2.3/32"}}}',
        '{"MUX_CABLE":{"Ethernet2":{"server_ipv6":"2001:db8::2/128","server_ipv4":"192.0.2.2/32"},"Ethernet3":{"server_ipv6":"2001:db8::2/128","server_ipv4":"192.0.2.3/32"}}}',
    ],
)
def test_duplicate_endpoints_or_cable_interfaces_fail_closed(native):
    with pytest.raises(ConfigError):
        project(native)


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "nxos", "cable": [{"interface": "Ethernet2", "server-ipv4": "192.0.2.2/32"}]},
        {"profile": "sonic", "link-prober": {"interval-v4": True}},
        {"profile": "sonic", "link-prober": {"interval-v4": 0}},
        {"profile": "sonic", "link-prober": {"unknown": "1"}},
        {"profile": "sonic", "cable": [{"interface": "Ethernet02", "server-ipv4": "192.0.2.2/32"}]},
        {"profile": "sonic", "cable": [{"interface": "Ethernet2", "server-ipv4": "192.0.2.2/24"}]},
        {"profile": "sonic", "cable": [{"interface": "Ethernet2", "soc-ipv4": "198.51.100.2/32"}]},
        {
            "profile": "sonic",
            "cable": [
                {
                    "interface": "Ethernet2",
                    "cable-type": "active-standby",
                    "server-ipv4": "192.0.2.2/32",
                    "soc-ipv4": "198.51.100.2/32",
                }
            ],
        },
        {
            "profile": "sonic",
            "cable": [{"interface": "Ethernet2", "server-ipv4": "255.255.255.255/32"}],
        },
        {"profile": "sonic", "unexpected": True},
    ],
)
def test_direct_model_malformed_types_ranges_and_scope_fail_closed(data):
    with pytest.raises(ConfigError):
        validate(data)
