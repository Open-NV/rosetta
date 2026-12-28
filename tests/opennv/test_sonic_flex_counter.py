"""Strict typed coverage for the documented SONiC FLEX_COUNTER_TABLE subset."""

import json

import pytest

from opennv_rosetta import parse, translate
from opennv_rosetta.model import ROOT, ConfigError

GROUP_FIELDS = {
    "BUFFER_POOL_WATERMARK": {"status", "delay", "poll"},
    "DEBUG_COUNTER": {"status", "delay"},
    "ENI": {"status", "delay", "poll"},
    "DASH_METER": {"status", "delay", "poll"},
    "HA_SET": {"status", "delay", "poll"},
    "ICMP_SESSION": {"status", "poll"},
    "PFCWD": {"status", "delay"},
    "PG_DROP": {"status", "delay", "poll", "bulk"},
    "PG_WATERMARK": {"status", "delay", "poll", "bulk"},
    "PORT": {"status", "delay", "poll", "bulk"},
    "PORT_RATES": {"status", "delay"},
    "PORT_BUFFER_DROP": {"status", "delay", "poll", "bulk"},
    "PORT_PHY_ATTR": {"status", "delay", "poll"},
    "QUEUE": {"status", "delay", "poll", "bulk"},
    "QUEUE_WATERMARK": {"status", "delay", "poll", "bulk"},
    "RIF": {"status", "delay", "poll"},
    "RIF_RATES": {"status", "delay"},
    "ACL": {"status", "delay", "poll"},
    "FLOW_CNT_TRAP": {"status", "delay", "poll"},
    "FLOW_CNT_ROUTE": {"status", "delay", "poll"},
    "TUNNEL": {"status", "delay", "poll"},
    "WRED_ECN_QUEUE": {"status", "delay", "poll"},
    "WRED_ECN_PORT": {"status", "delay", "poll"},
    "SRV6": {"status", "delay", "poll"},
    "SWITCH": {"status", "delay", "poll"},
    "COPP_STATS": {"status", "delay", "poll"},
}


def _native_row(fields):
    row = {"FLEX_COUNTER_STATUS": "enable"}
    if "delay" in fields:
        row["FLEX_COUNTER_DELAY_STATUS"] = "true"
    if "poll" in fields:
        row["POLL_INTERVAL"] = "1000" if fields == GROUP_FIELDS["ICMP_SESSION"] else "100"
    if "bulk" in fields:
        row["BULK_CHUNK_SIZE"] = "1"
    return row


def _typed_by_name(candidate):
    return {
        entry["name"]: entry for entry in candidate[ROOT]["sonic-flex-counters"]["counter-group"]
    }


def test_all_26_pinned_groups_translate_without_dropping_supported_fields():
    assert len(GROUP_FIELDS) == 26
    raw = {
        "FLEX_COUNTER_TABLE": {name: _native_row(fields) for name, fields in GROUP_FIELDS.items()}
    }

    candidate = parse("sonic", json.dumps(raw))
    groups = _typed_by_name(candidate)
    assert set(groups) == set(GROUP_FIELDS)
    for name, fields in GROUP_FIELDS.items():
        group = groups[name]
        assert group["enabled"] is True
        assert group.get("delayed") is (True if "delay" in fields else None)
        assert group.get("poll-ms") == (
            1000 if name == "ICMP_SESSION" else 100 if "poll" in fields else None
        )
        assert group.get("bulk-size") == (1 if "bulk" in fields else None)

    rendered = json.loads(translate("sonic", candidate))
    assert rendered == raw


def test_documented_enable_disable_and_boolean_spellings_are_canonicalized():
    native = {
        "FLEX_COUNTER_TABLE": {
            "PORT": {
                "FLEX_COUNTER_STATUS": "disable",
                "FLEX_COUNTER_DELAY_STATUS": "False",
                "POLL_INTERVAL": "4294967295",
                "BULK_CHUNK_SIZE": "4294967295",
            },
            "DEBUG_COUNTER": {
                "FLEX_COUNTER_STATUS": "enable",
                "FLEX_COUNTER_DELAY_STATUS": "True",
            },
        }
    }
    candidate = parse("sonic", json.dumps(native))
    groups = _typed_by_name(candidate)
    assert groups["PORT"] == {
        "name": "PORT",
        "enabled": False,
        "delayed": False,
        "poll-ms": 4294967295,
        "bulk-size": 4294967295,
    }
    assert groups["DEBUG_COUNTER"]["delayed"] is True
    rendered = json.loads(translate("sonic", candidate))
    assert rendered["FLEX_COUNTER_TABLE"]["PORT"]["FLEX_COUNTER_DELAY_STATUS"] == "false"
    assert rendered["FLEX_COUNTER_TABLE"]["DEBUG_COUNTER"]["FLEX_COUNTER_DELAY_STATUS"] == "true"


@pytest.mark.parametrize(
    "table,name,row",
    [
        ("FLEX_COUNTER_TABLE", "NOT_A_GROUP", {"FLEX_COUNTER_STATUS": "enable"}),
        ("FLEX_COUNTER_TABLE", "PORT", {"FLEX_COUNTER_STATUS": "enabled"}),
        ("FLEX_COUNTER_TABLE", "PORT", {"FLEX_COUNTER_STATUS": "enable", "mystery": "x"}),
        (
            "FLEX_COUNTER_TABLE",
            "PORT",
            {"FLEX_COUNTER_STATUS": "enable", "BULK_CHUNK_SIZE_PER_PREFIX": "PORT:4"},
        ),
        (
            "FLEX_COUNTER_TABLE",
            "DEBUG_COUNTER",
            {"FLEX_COUNTER_STATUS": "enable", "POLL_INTERVAL": "100"},
        ),
        (
            "FLEX_COUNTER_TABLE",
            "PORT_RATES",
            {"FLEX_COUNTER_STATUS": "enable", "BULK_CHUNK_SIZE": "1"},
        ),
        ("FLEX_COUNTER_TABLE", "PORT", {"FLEX_COUNTER_STATUS": "enable", "POLL_INTERVAL": 100}),
        ("FLEX_COUNTER_TABLE", "PORT", {"FLEX_COUNTER_STATUS": "enable", "BULK_CHUNK_SIZE": 1}),
        (
            "FLEX_COUNTER_TABLE",
            "PORT",
            {"FLEX_COUNTER_STATUS": "enable", "FLEX_COUNTER_DELAY_STATUS": True},
        ),
        (
            "FLEX_COUNTER_TABLE",
            "PORT",
            {"FLEX_COUNTER_STATUS": "enable", "FLEX_COUNTER_DELAY_STATUS": "yes"},
        ),
        ("FLEX_COUNTER_TABLE", "PORT", {"FLEX_COUNTER_STATUS": "enable", "POLL_INTERVAL": "099"}),
        (
            "FLEX_COUNTER_TABLE",
            "PORT",
            {"FLEX_COUNTER_STATUS": "enable", "POLL_INTERVAL": "4294967296"},
        ),
        ("FLEX_COUNTER_TABLE", "PORT", {"FLEX_COUNTER_STATUS": "enable", "BULK_CHUNK_SIZE": "0"}),
        (
            "FLEX_COUNTER_TABLE",
            "PORT",
            {"FLEX_COUNTER_STATUS": "enable", "BULK_CHUNK_SIZE": "4294967296"},
        ),
        (
            "FLEX_COUNTER_TABLE",
            "ICMP_SESSION",
            {"FLEX_COUNTER_STATUS": "enable", "POLL_INTERVAL": "999"},
        ),
        (
            "FLEX_COUNTER_TABLE",
            "ICMP_SESSION",
            {"FLEX_COUNTER_STATUS": "enable", "POLL_INTERVAL": "30001"},
        ),
    ],
)
def test_bad_group_fields_and_ranges_fail_closed(table, name, row):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({table: {name: row}}))


@pytest.mark.parametrize(
    "row",
    [
        {"FLEX_COUNTER_STATUS": "disable", "POLL_INTERVAL": "999"},
        {"FLEX_COUNTER_STATUS": "enable", "POLL_INTERVAL": "30001"},
    ],
)
def test_icmp_poll_interval_has_its_own_yang_range(row):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({"FLEX_COUNTER_TABLE": {"ICMP_SESSION": row}}))


def test_cross_profile_translation_and_unknown_candidate_fields_are_rejected():
    native = {
        "FLEX_COUNTER_TABLE": {
            "ICMP_SESSION": {"FLEX_COUNTER_STATUS": "enable", "POLL_INTERVAL": "1000"}
        }
    }
    candidate = parse("sonic", json.dumps(native))
    with pytest.raises(ConfigError):
        translate("iosxr", candidate)
    candidate[ROOT]["sonic-flex-counters"]["extra"] = "do-not-drop"
    with pytest.raises(ConfigError):
        translate("sonic", candidate)


@pytest.mark.parametrize(
    "text",
    [
        '{"FLEX_COUNTER_TABLE":{"PORT":{"FLEX_COUNTER_STATUS":"enable"},'
        '"PORT":{"FLEX_COUNTER_STATUS":"disable"}}}',
        '{"FLEX_COUNTER_TABLE":{"PORT":{"FLEX_COUNTER_STATUS":"enable","POLL_INTERVAL":NaN}}}',
    ],
)
def test_duplicate_keys_and_nonfinite_json_are_rejected(text):
    with pytest.raises(ConfigError):
        parse("sonic", text)
