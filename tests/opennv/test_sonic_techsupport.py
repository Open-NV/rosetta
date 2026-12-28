import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate

ROOT = Path(__file__).resolve().parents[2]
CASES = [
    row
    for row in json.loads((ROOT / "fixtures/research/sonic.json").read_text())
    if row["id"].startswith("sonic-techsupport-")
]


def test_synthetic_cases_round_trip_and_flag_review():
    assert len(CASES) == 8
    for case in CASES:
        candidate = parse("sonic", case["native"])
        assert "sonic-techsupport" in json.dumps(candidate)
        assert json.loads(translate("sonic", candidate)) == json.loads(case["native"])
        checked = check_device("sonic", case["native"]).candidate
        assert checked.round_trip
        assert {
            "sonic-techsupport-diagnostic-collection-review-required",
            "sonic-techsupport-rate-and-trigger-review-required",
            "sonic-techsupport-storage-cleanup-review-required",
            "sonic-techsupport-data-handling-and-retention-review-required",
        } <= set(checked.issues)


def test_decimal_spelling_is_preserved():
    native = json.dumps(
        {
            "AUTO_TECHSUPPORT": {
                "global": {
                    "available_mem_threshold": "10.0",
                    "max_techsupport_limit": "10.00",
                    "max_core_limit": "0.01",
                }
            }
        }
    )
    rendered = json.loads(translate("sonic", parse("sonic", native)))
    assert (
        rendered["AUTO_TECHSUPPORT"]["global"] == json.loads(native)["AUTO_TECHSUPPORT"]["global"]
    )


@pytest.mark.parametrize(
    "native",
    [
        '{"AUTO_TECHSUPPORT":{"global":{"state":"Enabled"}}}',
        '{"AUTO_TECHSUPPORT":{"global":{"rate_limit_interval":"65536"}}}',
        '{"AUTO_TECHSUPPORT":{"global":{"min_available_mem":"4294967296"}}}',
        '{"AUTO_TECHSUPPORT":{"global":{"available_mem_threshold":"100.0"}}}',
        '{"AUTO_TECHSUPPORT":{"global":{"available_mem_threshold":"10.000"}}}',
        '{"AUTO_TECHSUPPORT":{"global":{"since":"2 days ago; rm -rf /"}}}',
        '{"AUTO_TECHSUPPORT":{"global":{"unknown":"x"}}}',
        '{"AUTO_TECHSUPPORT_FEATURE":{"unknown-feature":{"state":"enabled"}}}',
        '{"AUTO_TECHSUPPORT_FEATURE":{"swss":{"state":"enabled","unknown":"x"}}}',
    ],
)
def test_malformed_unknown_or_out_of_range_values_rejected(native):
    with pytest.raises(ConfigError):
        parse("sonic", native)


def test_duplicate_feature_rows_are_rejected():
    with pytest.raises(ConfigError):
        parse(
            "sonic",
            '{"AUTO_TECHSUPPORT_FEATURE":{"swss":{"state":"enabled"},"swss":{"state":"disabled"}}}',
        )


def test_candidate_rejects_unsupported_feature_and_decimal_type():
    candidate = parse("sonic", '{"AUTO_TECHSUPPORT_FEATURE":{"swss":{"state":"enabled"}}}')
    device = next(iter(candidate.values()))
    assert "sonic-techsupport" in device
    changed = json.loads(json.dumps(candidate))
    changed_device = next(iter(changed.values()))
    changed_device["sonic-techsupport"]["feature"][0]["name"] = "untrusted"
    with pytest.raises(ConfigError):
        translate("sonic", changed)
    changed_device["sonic-techsupport"]["feature"][0]["name"] = "swss"
    changed_device["sonic-techsupport"]["feature"][0]["available-mem-threshold"] = 10.0
    with pytest.raises(ConfigError):
        translate("sonic", changed)


@pytest.mark.parametrize(
    "table,row,fields",
    [
        ("AUTO_TECHSUPPORT_FEATURE", "bgp", {}),
        ("AUTO_TECHSUPPORT", "global", {"min_available_mem": 100}),
        ("AUTO_TECHSUPPORT_FEATURE", "swss", {"rate_limit_interval": 300}),
        ("AUTO_TECHSUPPORT", "global", {"since": "2026-02-29"}),
    ],
)
def test_reject_ambiguous_native_diagnostics_settings(table, row, fields):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({table: {row: fields}}))


def test_diagnostics_merge_and_translation_must_be_reviewed():
    from opennv_rosetta.model import merge

    current = parse("sonic", CASES[0]["native"])
    other = parse("sonic", CASES[1]["native"])
    with pytest.raises(ConfigError):
        translate("eos", current)
    with pytest.raises(ConfigError):
        merge(other, current)
    assert merge(current, current) == current
    assert (
        "sonic-techsupport"
        not in parse("sonic", '{"WARM_RESTART":{"teamd":{"teamsyncd_timer":"20"}}}')[
            "opennv-rosetta:device"
        ]
    )
