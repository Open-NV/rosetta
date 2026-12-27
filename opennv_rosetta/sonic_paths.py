"""Offline SONiC CONFIG_DB table and field presence checks."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import decode_json

MODEL_PATH = Path(__file__).with_name("yang") / "sonic-paths.json"


@dataclass(frozen=True)
class FieldResult:
    index: int
    status: str


@dataclass(frozen=True)
class EntryResult:
    index: int
    fields: tuple[FieldResult, ...]


@dataclass(frozen=True)
class TableResult:
    index: int
    status: str
    dynamic_keys: bool
    entries: tuple[EntryResult, ...]


@dataclass(frozen=True)
class ValidationResult:
    tables: tuple[TableResult, ...]

    @property
    def known_tables(self) -> int:
        return sum(table.status == "known" for table in self.tables)

    @property
    def unverified_tables(self) -> int:
        return sum(table.status == "unverified_table" for table in self.tables)

    @property
    def known_fields(self) -> int:
        return sum(
            field.status == "known"
            for table in self.tables
            for entry in table.entries
            for field in entry.fields
        )

    @property
    def unverified_fields(self) -> int:
        return sum(
            field.status == "unverified_field"
            for table in self.tables
            for entry in table.entries
            for field in entry.fields
        )

    @property
    def invalid_fields(self) -> int:
        return sum(
            field.status in {"invalid_key", "invalid_value"}
            for table in self.tables
            for entry in table.entries
            for field in entry.fields
        )


@lru_cache(maxsize=1)
def _model() -> dict[str, Any]:
    try:
        document = json.loads(MODEL_PATH.read_text(encoding="utf-8"))
        tables = document["tables"]
        if not isinstance(tables, dict) or not all(
            isinstance(name, str)
            and isinstance(record, dict)
            and isinstance(record.get("fields"), list)
            and all(isinstance(field, str) for field in record["fields"])
            for name, record in tables.items()
        ):
            raise ValueError
        for record in tables.values():
            nested = record.get("nested_map")
            if nested is not None and (
                not isinstance(nested, dict)
                or type(nested.get("key_min")) is not int
                or type(nested.get("key_max")) is not int
                or nested["key_min"] < 0
                or nested["key_min"] > nested["key_max"]
                or nested.get("value_kind") not in {"tc", "dscp", "queue-index"}
                or (
                    nested.get("value_kind") in {"tc", "dscp"}
                    and (
                        type(nested.get("value_min")) is not int
                        or type(nested.get("value_max")) is not int
                        or nested["value_min"] < 0
                        or nested["value_min"] > nested["value_max"]
                    )
                )
            ):
                raise ValueError
        if not isinstance(document.get("unverified_tables"), list):
            raise ValueError
        return document
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
        raise ConfigError("SONiC path model is unavailable or invalid") from None


def _nested_map_status(record: dict[str, Any], key: Any, value: Any) -> str:
    """Check the pinned shape and numeric domains for a known QoS map leaf."""
    spec = record.get("nested_map")
    if not isinstance(spec, dict):
        return "unverified_field"
    if not isinstance(key, str) or not key.isascii() or not key.isdecimal():
        return "unverified_field"
    if len(key) > 3:
        return "invalid_key"
    number = int(key)
    if str(number) != key:
        return "invalid_key"
    if number < spec["key_min"] or number > spec["key_max"]:
        return "invalid_key"
    if not isinstance(value, str):
        return "invalid_value"
    value_kind = spec["value_kind"]
    if value_kind == "tc":
        if (
            len(value) > 2
            or not value.isascii()
            or not value.isdecimal()
            or str(int(value)) != value
            or not spec["value_min"] <= int(value) <= spec["value_max"]
        ):
            return "invalid_value"
    elif value_kind == "dscp":
        if (
            len(value) > 2
            or not value.isascii()
            or not value.isdecimal()
            or str(int(value)) != value
            or not spec["value_min"] <= int(value) <= spec["value_max"]
        ):
            return "invalid_value"
    elif value_kind == "queue-index":
        # Pinned YANG describes queue indexes 0–9. Empty matches its optional
        # pattern but has no useful queue meaning, so keep it unresolved.
        if value == "":
            return "unverified_field"
        if len(value) != 1 or not value.isascii() or not value.isdecimal():
            return "invalid_value"
        return "known"
    else:
        return "unverified_field"
    return "known"


def validate(text: str) -> ValidationResult:
    """Classify CONFIG_DB paths and check four pinned QoS map shapes.

    Results contain only positional indexes and status codes. Input values,
    table names, entry keys, and field names are never copied into diagnostics.
    An absent path is unverified because the extracted YANG set has known gaps.
    Four QoS maps also check numeric child keys and scalar value domains.
    """
    if not isinstance(text, str) or "\x00" in text:
        raise ConfigError("Invalid SONiC CONFIG_DB JSON") from None
    try:
        data = decode_json(text)
    except (ConfigError, TypeError):
        raise ConfigError("Invalid SONiC CONFIG_DB JSON") from None
    if not isinstance(data, dict):
        raise ConfigError("SONiC CONFIG_DB root must be an object")

    tables = _model()["tables"]
    results: list[TableResult] = []
    for table_index, (table_name, entries) in enumerate(data.items(), 1):
        if not isinstance(entries, dict):
            raise ConfigError(f"SONiC CONFIG_DB table {table_index} must be an object")
        record = tables.get(table_name)
        table_status = "known" if record is not None else "unverified_table"
        field_names = set(record["fields"]) if record is not None else set()
        entry_results: list[EntryResult] = []
        for entry_index, fields in enumerate(entries.values(), 1):
            if not isinstance(fields, dict):
                raise ConfigError(f"SONiC CONFIG_DB entry {entry_index} must be an object")
            nested_map = bool(record and record.get("nested_map"))
            if nested_map and any(not isinstance(value, str) for value in fields.values()):
                raise ConfigError("SONiC QoS map entry has an unsupported value shape")
            field_results = tuple(
                FieldResult(
                    index,
                    (
                        _nested_map_status(record, name, value)
                        if nested_map
                        else "known"
                        if record is not None and name in field_names
                        else "unverified_field"
                    ),
                )
                for index, (name, value) in enumerate(fields.items(), 1)
            )
            entry_results.append(EntryResult(entry_index, field_results))
        results.append(
            TableResult(
                table_index,
                table_status,
                bool(record and record.get("dynamic_keys")),
                tuple(entry_results),
            )
        )
    return ValidationResult(tuple(results))
