"""Export a blank hardware field test register from checked-in inventory."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUT_FIELDS = (
    "platform",
    "id",
    "fixture",
    "native_sha256",
    "feature",
    "lab_plan",
    "source",
    "assumption",
    "verification",
    "scope",
    "round_trip",
    "offline_pass",
    "special_handling",
    "review_codes",
    "missing_references",
)
BLANK_FIELDS = (
    "test_release",
    "sku",
    "result",
    "sanitized_evidence_ref",
    "rollback_verified",
    "date",
    "notes",
)
OUTPUT_FIELDS = INPUT_FIELDS + BLANK_FIELDS


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def _safe(value: str, field: str) -> None:
    if not isinstance(value, str):
        raise ValueError(f"Malformed field {field}")
    if value.lstrip().startswith(("=", "+", "-", "@")):
        raise ValueError(f"Spreadsheet formula in generated field: {field}")


def _fixture_index(fixtures: Path, platform: str) -> dict[str, dict[str, str]]:
    path = fixtures / "hardware" / f"{platform}.json"
    try:
        records = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read hardware fixture for {platform}") from exc
    if not isinstance(records, list):
        raise ValueError(f"Malformed hardware fixture for {platform}")
    by_id: dict[str, dict[str, str]] = {}
    for record in records:
        if not isinstance(record, dict) or not isinstance(record.get("id"), str):
            raise ValueError(f"Malformed hardware fixture record for {platform}")
        if record["id"] in by_id:
            raise ValueError(f"Duplicate fixture id: {platform}/{record['id']}")
        by_id[record["id"]] = record
    return by_id


def build_rows(
    *,
    inventory: Path = ROOT / "inventory",
    fixtures: Path = ROOT / "fixtures",
    platforms: list[str] | None = None,
    features: list[str] | None = None,
) -> list[dict[str, str]]:
    """Join hardware review rows to hash-verified native fixture entries."""
    cases = [
        row for row in _read_csv(inventory / "case-review.csv") if row["collection"] == "hardware"
    ]
    if platforms:
        unknown = set(platforms) - {row["platform"] for row in cases}
        if unknown:
            raise ValueError("Unknown platform filter")
        cases = [row for row in cases if row["platform"] in platforms]
    if features:
        unknown = set(features) - {row["feature"] for row in cases}
        if unknown:
            raise ValueError("Unknown feature filter")
        cases = [row for row in cases if row["feature"] in features]
    if not cases:
        raise ValueError("Selection is empty")

    seen: set[tuple[str, str]] = set()
    fixtures_by_platform: dict[str, dict[str, dict[str, str]]] = {}
    output = []
    for case in cases:
        platform, identifier = case["platform"], case["id"]
        if not re.fullmatch(r"[a-z][a-z0-9_]*", platform):
            raise ValueError("Invalid platform in hardware register")
        key = (platform, identifier)
        if key in seen:
            raise ValueError(f"Duplicate hardware case: {platform}/{identifier}")
        seen.add(key)
        expected_path = f"fixtures/hardware/{platform}.json"
        if case["fixture"] != expected_path:
            raise ValueError(f"Unexpected hardware fixture path for {identifier}")
        if platform not in fixtures_by_platform:
            fixtures_by_platform[platform] = _fixture_index(fixtures, platform)
        record = fixtures_by_platform[platform].get(identifier)
        if record is None:
            raise ValueError(f"Missing hardware fixture id: {platform}/{identifier}")
        native = record.get("native")
        if not isinstance(native, str):
            raise ValueError(f"Missing native input: {platform}/{identifier}")
        digest = hashlib.sha256(native.encode("utf-8")).hexdigest()
        if digest != case["native_sha256"]:
            raise ValueError(f"Stale native input hash: {platform}/{identifier}")
        if record.get("feature") != case["feature"]:
            raise ValueError(f"Fixture feature mismatch: {platform}/{identifier}")
        if not record.get("source") or record["source"] != case["source"]:
            raise ValueError(f"Fixture source mismatch for {platform}/{identifier}")
        for field in ("assumption", "scope", "verification"):
            if not isinstance(record.get(field), str) or not record[field].strip():
                raise ValueError(f"Missing {field} for {platform}/{identifier}")
        values = {
            field: record[field]
            if field in {"assumption", "verification", "scope"}
            else case[field]
            for field in INPUT_FIELDS
        }
        for field, value in values.items():
            _safe(value, field)
        output.append({**values, **dict.fromkeys(BLANK_FIELDS, "")})
    return output


def export(path: Path, **filters: object) -> int:
    """Write a new CSV register, refusing to replace an existing file."""
    rows = build_rows(**filters)
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=OUTPUT_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="new CSV path for the blank register")
    parser.add_argument("--platform", action="append", help="exact platform ID; repeatable")
    parser.add_argument("--feature", action="append", help="exact feature name; repeatable")
    args = parser.parse_args()
    try:
        count = export(args.file, platforms=args.platform, features=args.feature)
    except (ValueError, OSError, KeyError) as exc:
        parser.error(str(exc))
    print(f"Wrote {count} blank hardware test rows to {args.file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
