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


def test_tc_to_queue_map_marks_entry_keys_dynamic_but_does_not_validate_them():
    result = validate('{"TC_TO_QUEUE_MAP":{"arbitrary-composite-key":{"tc":"3","qindex":"4"}}}')
    table = result.tables[0]
    assert table.status == "known"
    assert table.dynamic_keys
    assert [field.status for field in table.entries[0].fields] == ["known", "known"]


def test_research_acl_and_dynamic_qos_shapes_are_explicitly_unverified():
    rows = {row["id"]: row for row in _fixtures(ROOT / "fixtures/research/sonic.json")}
    for fixture_id in ("sonic-acl-table-rule", "sonic-acl-ipv6"):
        result = validate(rows[fixture_id]["native"])
        assert result.unverified_tables == 2

    result = validate(rows["sonic-qos-queue-map"]["native"])
    assert result.unverified_tables == 0
    assert result.tables[0].dynamic_keys
    assert result.tables[0].entries[0].fields
    assert all(field.status == "unverified_field" for field in result.tables[0].entries[0].fields)
    assert result.tables[1].entries[0].fields[0].status == "known"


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
