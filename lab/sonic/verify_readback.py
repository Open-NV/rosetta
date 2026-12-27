#!/usr/bin/env python3
"""Compare supplied CONFIG_DB fields and write a value-free case result."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any


def _strict_equal(expected: Any, actual: Any) -> bool:
    """Compare JSON values without Python's bool/int or int/float coercion."""
    if type(expected) is not type(actual):
        return False
    if isinstance(expected, dict):
        return expected.keys() == actual.keys() and all(
            _strict_equal(expected[key], actual[key]) for key in expected
        )
    if isinstance(expected, list):
        return len(expected) == len(actual) and all(
            _strict_equal(left, right) for left, right in zip(expected, actual, strict=True)
        )
    return expected == actual


def compare(expected: dict[str, Any], actual: dict[str, Any]) -> list[str]:
    """Return sanitized paths for missing or unequal provided CONFIG_DB fields."""
    issues: list[str] = []
    if not isinstance(expected, dict):
        return ["expected:invalid-config"]
    if not isinstance(actual, dict):
        return ["actual:invalid-config"]
    for table, rows in expected.items():
        if not isinstance(table, str) or not isinstance(rows, dict):
            issues.append("expected:invalid-table")
            continue
        actual_rows = actual.get(table)
        if not isinstance(actual_rows, dict):
            issues.append(f"{table}:missing-table")
            continue
        for key, fields in rows.items():
            if not isinstance(key, str) or not isinstance(fields, dict):
                issues.append(f"{table}:invalid-row")
                continue
            if key not in actual_rows:
                issues.append(f"{table}:{key}:missing-row")
                continue
            observed = actual_rows[key]
            if not isinstance(observed, dict):
                issues.append(f"{table}:{key}:invalid-row")
                continue
            for field, value in fields.items():
                if not isinstance(field, str):
                    issues.append(f"{table}:{key}:invalid-field")
                elif field not in observed:
                    issues.append(f"{table}:{key}:{field}:missing-field")
                elif not _strict_equal(value, observed[field]):
                    issues.append(f"{table}:{key}:{field}:unequal")
    return issues


def main() -> int:
    if len(sys.argv) != 5:
        print("usage: verify_readback.py ID EXPECTED ACTUAL RESULT", file=sys.stderr)
        return 2
    fixture_id, expected_path, actual_path, result_path = sys.argv[1:]
    if not re.fullmatch(r"sonic-[a-z0-9-]+", fixture_id):
        print("invalid fixture ID", file=sys.stderr)
        return 2
    try:
        expected = json.loads(Path(expected_path).read_text(encoding="utf-8"))
        actual = json.loads(Path(actual_path).read_text(encoding="utf-8"))
        issues = compare(expected, actual)
    except (OSError, UnicodeError, json.JSONDecodeError, TypeError, AttributeError):
        issues = ["readback:invalid-json"]
    provided_fields = 0
    if isinstance(locals().get("expected"), dict):
        provided_fields = sum(
            len(fields)
            for rows in expected.values()
            if isinstance(rows, dict)
            for fields in rows.values()
            if isinstance(fields, dict)
        )
    report = {
        "fixture_id": fixture_id,
        "status": "passed" if not issues else "failed",
        "provided_fields": provided_fields,
        "issues": issues,
        "comparison": "strict-json-value-equality; no cosmetic conversions",
    }
    Path(result_path).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{fixture_id}: {report['status']} ({len(issues)} mismatch(es)); result saved.")
    return 0 if not issues else 1


if __name__ == "__main__":
    raise SystemExit(main())
