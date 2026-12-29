"""Check a private field register against the current checkout without importing evidence."""

from __future__ import annotations

import argparse
import csv
import json
import re
from datetime import date
from pathlib import Path

from tools.field_checks import BLANK_FIELDS, INPUT_FIELDS, OUTPUT_FIELDS, build_rows


def _result(row: dict[str, str]) -> str:
    if not any(row[k] for k in BLANK_FIELDS):
        return "pending"
    for field in BLANK_FIELDS:
        value = row[field]
        if field != "notes" and not value.strip():
            return "incomplete"
        if value.lstrip().startswith(("=", "+", "-", "@")) or "\x00" in value:
            return "invalid"
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", row["date"]):
        return "invalid"
    try:
        if date.fromisoformat(row["date"]) > date.today():
            return "invalid"
    except ValueError:
        return "invalid"
    if row["result"] not in {"pass", "fail", "blocked"} or row["rollback_verified"] not in {
        "yes",
        "no",
    }:
        return "invalid"
    return row["result"]


def review(path: Path, **filters: object) -> dict:
    """Compare only against public case identities. Never return private field text."""
    expected = {(r["platform"], r["id"]): r for r in build_rows(**filters)}
    remaining = dict(expected)
    counts = dict.fromkeys(("pending", "incomplete", "invalid", "pass", "fail", "blocked"), 0)
    findings = []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream, strict=True)
        if rows.fieldnames != list(OUTPUT_FIELDS):
            raise ValueError("Expected the original field register header")
        for row in rows:
            if None in row or None in row.values():
                raise ValueError(f"Wrong column count at line {rows.line_num}")
            original = remaining.pop((row["platform"], row["id"]), None)
            if original is None:
                raise ValueError(f"Unknown, unselected or duplicate case at line {rows.line_num}")
            changed = [k for k in INPUT_FIELDS if original[k] != row[k]]
            if changed:
                raise ValueError(f"Stale or edited {', '.join(changed)} at line {rows.line_num}")
            status = _result(row)
            counts[status] += 1
            issues = [] if status == "pass" else [status]
            if status in {"pass", "fail", "blocked"} and row["rollback_verified"] == "no":
                issues.append("rollback-unverified")
            if issues:
                findings.append(
                    {"platform": original["platform"], "id": original["id"], "issues": issues}
                )
    if remaining:
        raise ValueError(f"Missing {len(remaining)} selected cases")
    return {
        "scope": "Self-reported field results only. Evidence and deployment remain unverified.",
        "selected": len(expected),
        "results": counts,
        "offline_review_required": sum(r["offline_pass"] != "yes" for r in expected.values()),
        "open_field_checks": findings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="private CSV exported by tools.field_checks")
    parser.add_argument("--platform", action="append", help="repeat the original platform filter")
    parser.add_argument("--feature", action="append", help="repeat the original feature filter")
    args = parser.parse_args(argv)
    try:
        report = review(args.file, platforms=args.platform, features=args.feature)
    except (OSError, UnicodeError, csv.Error):
        parser.error("Cannot read a UTF-8 field register")
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))
    return int(bool(report["open_field_checks"]))


if __name__ == "__main__":
    raise SystemExit(main())
