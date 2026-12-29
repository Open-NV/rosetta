"""Offline checks for SONiC per-AF maximum-prefix projection and relationships."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate

BASE = Path(__file__).resolve().parents[2]
FIXTURES = {
    item["id"]: json.loads(item["native"])
    for item in json.loads((BASE / "fixtures/research/sonic.json").read_text())
    if item["id"]
    in {
        "sonic-bgp-af-max-prefix-warning-percent",
        "sonic-bgp-af-max-prefix-restart-seconds",
        "sonic-bgp-af-max-prefix-warning-only",
        "sonic-bgp-family-explicit-limit",
    }
}
CAPTURES = BASE / "fixtures/captures/sonic/campaigns"


def native_row(db):
    return next(iter(db["BGP_NEIGHBOR_AF"].values()))


def session_family(model):
    device = model[ROOT]
    if "sonic-bgp" in device:
        return device["sonic-bgp"]["session-family"][0]
    return device["routing"]["bgp"]["neighbor"][0]["neighbor-afi-safi"][0]


def extract_controls(row):
    if "maximum-prefix" in row:
        return row
    return row["config"]["peer-controls"]


@pytest.mark.parametrize("case_id", sorted(FIXTURES))
def test_existing_prefix_limit_capture_has_independent_field_assertions(case_id):
    campaign = "sonic-routing-18" if case_id.endswith("explicit-limit") else "sonic-gateway-9"
    capture = json.loads((CAPTURES / campaign / f"{case_id}.json").read_text())
    observed = capture["sanitized_readback_config"]
    expected = FIXTURES[case_id]
    assert observed == expected
    fields = native_row(observed)
    assert fields["max_prefix_limit"].isdigit() and int(fields["max_prefix_limit"]) > 0
    if "max_prefix_warning_threshold" in fields:
        assert 1 <= int(fields["max_prefix_warning_threshold"]) <= 100
    if "max_prefix_restart_interval" in fields:
        assert 1 <= int(fields["max_prefix_restart_interval"]) <= 65535
    model = parse("sonic", json.dumps(observed))
    family = session_family(model)
    projected = extract_controls(family)
    if "profile" in projected:
        assert projected["profile"] == "sonic"
    assert projected["maximum-prefix"] == int(fields["max_prefix_limit"])
    assert json.loads(translate("sonic", model)) == observed
    assert check_device("sonic", json.dumps(observed)).candidate.round_trip


@pytest.mark.parametrize(
    "fields,expected",
    [
        ({"max_prefix_limit": "400"}, {"maximum-prefix": 400}),
        (
            {"max_prefix_limit": "400", "max_prefix_warning_threshold": "75"},
            {"maximum-prefix": 400, "threshold-percent": 75},
        ),
        (
            {"max_prefix_limit": "400", "max_prefix_warning_only": "true"},
            {"maximum-prefix": 400, "warning-only": True},
        ),
        (
            {
                "max_prefix_limit": "400",
                "max_prefix_warning_only": "false",
                "max_prefix_restart_interval": "30",
            },
            {"maximum-prefix": 400, "warning-only": False, "restart-seconds": 30},
        ),
        (
            {
                "max_prefix_limit": "400",
                "max_prefix_warning_threshold": "80",
                "max_prefix_warning_only": "false",
                "max_prefix_restart_interval": "30",
            },
            {
                "maximum-prefix": 400,
                "threshold-percent": 80,
                "warning-only": False,
                "restart-seconds": 30,
            },
        ),
    ],
)
def test_native_sonic_family_path_preserves_supported_combinations(fields, expected):
    db = json.loads(json.dumps(FIXTURES["sonic-bgp-af-max-prefix-warning-only"]))
    native_row(db).clear()
    native_row(db).update({"admin_status": "up", "weight": "10", **fields})
    model = parse("sonic", json.dumps(db))
    projected = extract_controls(session_family(model))
    assert {key: projected[key] for key in expected} == expected
    assert json.loads(translate("sonic", model)) == db


@pytest.mark.parametrize(
    "attrs",
    [
        {"max_prefix_warning_threshold": "80"},
        {"max_prefix_restart_interval": "30"},
        {"max_prefix_limit": "0"},
        {"max_prefix_warning_threshold": "0"},
        {"max_prefix_warning_threshold": "101"},
        {"max_prefix_restart_interval": "0"},
        {"max_prefix_restart_interval": "65536"},
        {"max_prefix_warning_only": "true"},
        {"max_prefix_warning_only": True},
        {"max_prefix_limit": 400},
        {"max_prefix_limit": "0400"},
        {
            "max_prefix_limit": "400",
            "max_prefix_warning_only": "true",
            "max_prefix_restart_interval": "30",
        },
    ],
)
def test_malformed_or_invalid_relationships_fail_closed(attrs):
    db = json.loads(json.dumps(FIXTURES["sonic-bgp-af-max-prefix-warning-only"]))
    native_row(db).clear()
    native_row(db).update({"admin_status": "up", **attrs})
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(db))


@pytest.mark.parametrize("warning_only", [True, False])
@pytest.mark.parametrize("restart", [None, 30])
def test_generic_peer_controls_path_keeps_explicit_false_and_restart_units(warning_only, restart):
    controls = {"profile": "sonic", "maximum-prefix": 900, "warning-only": warning_only}
    if restart is not None:
        controls["restart-seconds"] = restart
    peer = {
        "address": "192.0.2.77",
        "config": {"remote-as": 64513},
        "neighbor-afi-safi": [
            {
                "name": "ipv4-unicast",
                "profile": "sonic",
                "config": {"activate": True, "peer-controls": controls},
            }
        ],
    }
    model = {ROOT: {"routing": {"bgp": {"config": {"local-as": 64512}, "neighbor": [peer]}}}}
    if warning_only and restart is not None:
        with pytest.raises(ConfigError):
            validate(model)
        return
    validate(model)
    rendered = json.loads(translate("sonic", model))
    row = rendered["BGP_NEIGHBOR_AF"]["default|192.0.2.77|ipv4_unicast"]
    assert row["max_prefix_warning_only"] == str(warning_only).lower()
    assert row.get("max_prefix_restart_interval") == (str(restart) if restart else None)
    reparsed = parse("sonic", json.dumps(rendered))
    result = extract_controls(session_family(reparsed))
    assert result["warning-only"] is warning_only
    assert result.get("restart-seconds") == restart


# Counts and optional fields are defined independently of the generated readbacks.
# None means the CONFIG_DB key must be absent.
LIMIT_ROWS = {
    "minimum": (1, None, None, None),
    "uint32-maximum": (4294967295, None, None, None),
    "threshold-1-warning-only": (1000, 1, True, None),
    "threshold-100-enforced": (1000, 100, False, None),
    "restart-1-second": (1000, None, False, 1),
    "restart-65535-seconds": (1000, None, False, 65535),
    "threshold-restart-enforced": (2500, 80, False, 30),
    "threshold-warning-only": (1200, 80, True, None),
    "explicit-false-no-restart": (900, None, False, None),
}
LIMIT_SPEC = json.loads((BASE / "lab/sonic/campaign-prefix-limits-9.json").read_text())
LIMIT_INPUTS = {
    item["id"]: json.loads(item["native"])
    for item in json.loads((BASE / "fixtures/research/sonic.json").read_text())
    if item["id"] in LIMIT_SPEC["source_fixture_ids"]
}


@pytest.mark.parametrize("slug,values", LIMIT_ROWS.items())
def test_limit_boundary_values_and_omission(slug, values):
    assert (
        list(LIMIT_INPUTS)
        == LIMIT_SPEC["source_fixture_ids"]
        == [f"sonic-bgp-prefix-limit-{suffix}" for suffix in LIMIT_ROWS]
    )
    key = "sonic-bgp-prefix-limit-" + slug
    db = LIMIT_INPUTS[key]
    capture = json.loads((CAPTURES / LIMIT_SPEC["campaign_id"] / f"{key}.json").read_text())
    observed = capture["sanitized_readback_config"]
    assert observed == db
    result = check_device("sonic", json.dumps(db), readback=json.dumps(observed))
    assert result.comparison in {"identical", "equivalent-model"}
    model = parse("sonic", json.dumps(observed))
    expected = {"profile": "sonic"}
    fields = {"admin_status": "up"}
    for short, native, value in zip(
        ("maximum-prefix", "threshold-percent", "warning-only", "restart-seconds"),
        ("limit", "warning_threshold", "warning_only", "restart_interval"),
        values,
        strict=True,
    ):
        if value is not None:
            expected[short] = value
            fields["max_prefix_" + native] = str(value).lower()
    assert len(db["BGP_NEIGHBOR_AF"]) == 1
    assert native_row(db) == fields
    assert extract_controls(session_family(model)) == expected
    assert json.loads(translate("sonic", model)) == db
