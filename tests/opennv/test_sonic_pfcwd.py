import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.sonic_pfcwd import parse, render, validate


def test_pfcwd_fixture_round_trip_preserves_only_configured_values():
    native = {
        "Ethernet4": {
            "action": "drop",
            "detection_time": "300",
            "restoration_time": "300",
        }
    }
    candidate = parse(native)
    assert candidate == {
        "row": [
            {
                "interface": "Ethernet4",
                "action": "drop",
                "detection-time": 300,
                "restoration-time": 300,
            }
        ]
    }
    assert render(candidate) == native


def test_pfcwd_missing_attributes_are_not_filled_from_defaults():
    candidate = parse({"Ethernet4": {"action": "alert"}})
    assert candidate == {"row": [{"interface": "Ethernet4", "action": "alert"}]}
    assert render(candidate) == {"Ethernet4": {"action": "alert"}}


def test_global_settings_and_port_settings_round_trip():
    candidate = {
        "row": [
            {"interface": "Ethernet4", "action": "forward", "detection-time": 100},
            {"interface": "GLOBAL", "poll-interval": 100, "big-red-switch": "disable"},
        ]
    }
    native = {
        "Ethernet4": {"action": "forward", "detection_time": "100"},
        "GLOBAL": {"POLL_INTERVAL": "100", "BIG_RED_SWITCH": "disable"},
    }
    assert render(candidate) == native
    assert parse(native) == {"row": sorted(candidate["row"], key=lambda row: row["interface"])}


@pytest.mark.parametrize(
    "candidate",
    [
        {"row": [{"interface": "Ethernet4", "detection-time": 99}]},
        {"row": [{"interface": "Ethernet4", "detection-time": 5001}]},
        {"row": [{"interface": "Ethernet4", "restoration-time": 99}]},
        {"row": [{"interface": "Ethernet4", "restoration-time": 60001}]},
        {"row": [{"interface": "GLOBAL", "poll-interval": 99}]},
        {"row": [{"interface": "GLOBAL", "poll-interval": 1001}]},
        {"row": [{"interface": "Ethernet4", "detection-time": "300"}]},
        {"row": [{"interface": "Ethernet4", "detection-time": True}]},
        {"row": [{"interface": "Ethernet4", "action": "reset"}]},
        {"row": [{"interface": "Ethernet4", "pfc-stat-history": "yes"}]},
        {"row": [{"interface": "Ethernet4", "poll-interval": 100}]},
        {"row": [{"interface": "GLOBAL", "action": "drop"}]},
        {"row": [{"interface": "Ethernet4", "unknown": "value"}]},
        {"row": [{"interface": "Ethernet04"}]},
        {"row": [{"interface": "Ethernet4"}, {"interface": "Ethernet4"}]},
        {"row": [{"interface": "GLOBAL"}, {"interface": "Ethernet4", "detection-time": 300}]},
        {
            "row": [
                {"interface": "GLOBAL", "poll-interval": 301},
                {"interface": "Ethernet4", "detection-time": 300},
            ]
        },
    ],
)
def test_candidate_rejects_invalid_shapes_values_and_yang_boundaries(candidate):
    with pytest.raises(ConfigError):
        validate(candidate)


@pytest.mark.parametrize(
    "table",
    [
        {"Ethernet4": {"detection_time": "0300"}},
        {"Ethernet4": {"detection_time": "99"}},
        {"Ethernet4": {"detection_time": 300}},
        {"Ethernet4": {"action": "drop", "future_field": "x"}},
        {"Ethernet4": {"action": None}},
        {"Ethernet4": {"poll_interval": "100"}},
        {"GLOBAL": {"POLL_INTERVAL": "100", "action": "drop"}},
        {"GLOBAL": {"POLL_INTERVAL": "301"}, "Ethernet4": {"detection_time": "300"}},
    ],
)
def test_parse_rejects_malformed_native_values_and_wrong_fields(table):
    with pytest.raises(ConfigError):
        parse(table)


def test_parse_rejects_empty_and_non_mapping_tables():
    for table in ({}, [], None):
        with pytest.raises(ConfigError):
            parse(table)


def test_nine_captures_replay_as_explicit_tables():
    import json
    from pathlib import Path

    from opennv_rosetta import ROOT, check_device, translate
    from opennv_rosetta import parse as decode

    root = Path(__file__).resolve().parents[2]
    spec = json.loads((root / "lab/sonic/campaign-pfcwd-9.json").read_bytes())
    folder = root / "fixtures/captures/sonic/campaigns" / spec["campaign_id"]
    manifest = json.loads((folder / "manifest.json").read_bytes())
    assert (manifest["passed"], manifest["failed"]) == (9, 0)
    for field in ("artifact_sha256", "build_label", "image_config_id", "source_revision"):
        assert manifest[field] == spec[field]
    cases = json.loads((root / "fixtures/research/sonic.json").read_bytes())
    native = {row["id"]: row["native"] for row in cases}
    assert [c["case_id"] for c in manifest["cases"]] == spec["source_fixture_ids"]
    for case in manifest["cases"]:
        ident = case["case_id"]
        captured = json.loads((folder / (ident + ".json")).read_bytes())
        assert captured["input_sha256"] == case["input_sha256"]
        assert captured["status"] == case["status"] == "passed"
        seen = captured["sanitized_readback_config"]
        assert json.loads(native[ident]) == captured["expected_config"] == seen
        model = decode("sonic", json.dumps(seen))
        assert model[ROOT]["sonic-pfc-watchdog"] == parse(seen["PFC_WD"])
        assert json.loads(translate("sonic", model)) == seen
        review = check_device("sonic", native[ident], readback=json.dumps(seen))
        assert "sonic-pfc-watchdog-buffer-and-asic-review-required" in review.candidate.issues
        assert not review.passed_offline_checks
        if ident == "sonic-pfcwd-port":
            assert not review.candidate.unresolved
        elif ident == "sonic-pfcwd-min-drop":
            assert review.candidate.unresolved[0].code == "sonic-pfc-watchdog-port"
            assert (
                "sonic-pfc-watchdog-drop-traffic-impact-review-required" in review.candidate.issues
            )


def test_forced_storm_is_reviewed_and_never_silently_merged_or_converted():
    from opennv_rosetta import check_device, merge, translate
    from opennv_rosetta import parse as decode

    native = '{"PFC_WD":{"GLOBAL":{"BIG_RED_SWITCH":"enable"}}}'
    assert (
        "sonic-pfc-watchdog-forced-storm-all-ports"
        in check_device("sonic", native).candidate.issues
    )
    model = decode("sonic", native)
    with pytest.raises(ConfigError):
        translate("eos", model)
    with pytest.raises(ConfigError):
        merge(model, decode("sonic", '{"PFC_WD":{"Ethernet0":{"action":"alert"}}}'))
    assert merge(model, model) == model


@pytest.mark.parametrize("row", [{}, {"detection_time": "9" * 5000}])
def test_empty_or_oversized_watchdog_value_fails_as_config_error(row):
    with pytest.raises(ConfigError):
        parse({"Ethernet0": row})
