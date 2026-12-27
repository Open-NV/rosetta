import json
from pathlib import Path

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.sonic_paths import validate

ROOT = Path(__file__).parents[2]


def _fixtures(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "path",
    [ROOT / "fixtures/typed/sonic.json", ROOT / "fixtures/hardware/sonic.json"],
)
def test_sonic_native_fixtures_use_known_tables_and_fields(path):
    for row in _fixtures(path):
        result = validate(row["native"])
        assert result.unverified_tables == 0, row["id"]
        assert result.unverified_fields == 0, row["id"]


def test_known_and_unverified_names_are_distinguished_without_echoing_input():
    text = json.dumps(
        {
            "PORT": {"Ethernet0": {"mtu": "9000", "invented-field": "sensitive-value"}},
            "ACL_TABLE": {"LAB-PRIVATE-KEY": {"type": "L3"}},
        }
    )
    result = validate(text)
    assert [item.status for item in result.tables] == ["known", "unverified_table"]
    assert result.tables[0].entries[0].fields[0].status == "known"
    assert result.tables[0].entries[0].fields[1].status == "unverified_field"
    assert result.tables[1].entries[0].fields[0].status == "unverified_field"
    assert "sensitive-value" not in repr(result)
    assert "LAB-PRIVATE-KEY" not in repr(result)
    assert "invented-field" not in repr(result)


def test_tc_to_queue_map_checks_numeric_child_keys_and_values():
    result = validate('{"TC_TO_QUEUE_MAP":{"LAB":{"3":"4"}}}')
    table = result.tables[0]
    assert table.status == "known"
    assert table.dynamic_keys
    assert [field.status for field in table.entries[0].fields] == ["known"]


def test_research_acl_and_dynamic_qos_shapes_are_explicitly_unverified():
    rows = {row["id"]: row for row in _fixtures(ROOT / "fixtures/research/sonic.json")}
    for fixture_id in ("sonic-acl-table-rule", "sonic-acl-ipv6"):
        result = validate(rows[fixture_id]["native"])
        assert result.unverified_tables == 2

    result = validate(rows["sonic-qos-queue-map"]["native"])
    assert result.unverified_tables == 0
    assert result.tables[0].dynamic_keys
    assert result.tables[0].entries[0].fields
    assert all(field.status == "known" for field in result.tables[0].entries[0].fields)
    assert result.tables[1].entries[0].fields[0].status == "known"


@pytest.mark.parametrize(
    ("table", "key", "value"),
    [
        ("DSCP_TO_TC_MAP", "0", "0"),
        ("DSCP_TO_TC_MAP", "63", "7"),
        ("DSCP_TO_TC_MAP", "3", "15"),
        ("DOT1P_TO_TC_MAP", "7", "7"),
        ("TC_TO_QUEUE_MAP", "15", "9"),
        ("TC_TO_DSCP_MAP", "7", "63"),
    ],
)
def test_qos_maps_accept_pinned_numeric_boundaries(table, key, value):
    result = validate(json.dumps({table: {"LAB": {key: value}}}))
    assert result.tables[0].entries[0].fields[0].status == "known"


@pytest.mark.parametrize(
    ("table", "key", "value", "status"),
    [
        ("DSCP_TO_TC_MAP", "64", "0", "invalid_key"),
        ("DOT1P_TO_TC_MAP", "8", "0", "invalid_key"),
        ("TC_TO_QUEUE_MAP", "16", "0", "invalid_key"),
        ("TC_TO_QUEUE_MAP", "03", "0", "invalid_key"),
        ("TC_TO_QUEUE_MAP", "3", "10", "invalid_value"),
        ("TC_TO_DSCP_MAP", "0", "64", "invalid_value"),
        ("DSCP_TO_TC_MAP", "1", "16", "invalid_value"),
        ("DSCP_TO_TC_MAP", "1", "05", "invalid_value"),
        ("TC_TO_QUEUE_MAP", "composite-key", "0", "unverified_field"),
        ("TC_TO_QUEUE_MAP", "3", "", "unverified_field"),
    ],
)
def test_qos_maps_reject_out_of_range_and_keep_unknown_variants_unverified(
    table, key, value, status
):
    result = validate(json.dumps({table: {"LAB": {key: value}}}))
    assert result.tables[0].entries[0].fields[0].status == status


@pytest.mark.parametrize("value", [{"nested": "0"}, ["0"], None, 1])
def test_qos_maps_reject_unsupported_child_shapes(value):
    text = json.dumps({"DSCP_TO_TC_MAP": {"LAB": {"0": value}}})
    with pytest.raises(ConfigError, match="unsupported value shape"):
        validate(text)


def test_qos_maps_bound_extreme_decimal_strings_without_echoing_them():
    extreme = "9" * 5000
    result = validate(json.dumps({"DSCP_TO_TC_MAP": {"LAB": {extreme: "0"}}}))
    assert result.tables[0].entries[0].fields[0].status == "invalid_key"
    assert extreme not in repr(result)


@pytest.mark.parametrize(
    "text",
    [
        "not-json",
        "[]",
        '{"PORT":null}',
        '{"PORT":{"Ethernet0":null}}',
        '{"PORT":{"Ethernet0":{"mtu":"1500","mtu":"9000"}}}',
        '{"PORT":{"Ethernet0":{"mtu":NaN}}}',
        '{"PORT":{"Ethernet0":{"mtu":Infinity}}}',
    ],
)
def test_malformed_shapes_have_safe_errors(text):
    with pytest.raises(ConfigError):
        validate(text)
