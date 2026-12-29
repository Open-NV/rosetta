#!/usr/bin/env python3
"""Generate the compact SONiC CONFIG_DB table/field index from pinned paths."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / ".lab-cache/sources/sonic-paths.tsv"
SCHEMA = ROOT / "inventory/schema/sonic.json"
OUTPUT = ROOT / "opennv_rosetta/yang/sonic-paths.json"

# These common ACL tables are absent from the extracted paths. The pinned
# schema metadata reports missing YANG imports, so absence is not evidence that
# these tables are invalid.
UNVERIFIED_TABLES = [
    "ACL_BINDING_TABLE",
    "ACL_PORT",
    "ACL_RULE",
    "ACL_TABLE",
    "ACL_TABLE_DEFINITION",
    "ACL_INTERFACE",
]

# Dynamic CONFIG_DB child keys and scalar domains for pinned QoS mapping YANG.
NESTED_MAPS = {
    "TC_TO_PRIORITY_GROUP_MAP": {
        "key_min": 0,
        "key_max": 15,
        "value_kind": "priority-group",
        "value_min": 0,
        "value_max": 7,
    },
    "PFC_PRIORITY_TO_PRIORITY_GROUP_MAP": {
        "key_min": 0,
        "key_max": 7,
        "value_kind": "priority-group",
        "value_min": 0,
        "value_max": 7,
    },
    "MAP_PFC_PRIORITY_TO_QUEUE": {
        "key_min": 0,
        "key_max": 7,
        "value_kind": "pfc-queue",
        "value_min": 0,
        "value_max": 7,
    },
    "MPLS_TC_TO_TC_MAP": {
        "key_min": 0,
        "key_max": 7,
        "value_kind": "tc",
        "value_min": 0,
        "value_max": 15,
    },
    "DSCP_TO_FC_MAP": {
        "key_min": 0,
        "key_max": 63,
        "value_kind": "forwarding-class",
        "value_min": 0,
        "value_max": 7,
    },
    "DSCP_TO_TC_MAP": {
        "key_min": 0,
        "key_max": 63,
        "value_kind": "tc",
        "value_min": 0,
        "value_max": 15,
    },
    "DOT1P_TO_TC_MAP": {
        "key_min": 0,
        "key_max": 7,
        "value_kind": "tc",
        "value_min": 0,
        "value_max": 15,
    },
    "TC_TO_QUEUE_MAP": {"key_min": 0, "key_max": 15, "value_kind": "queue-index"},
    "TC_TO_DSCP_MAP": {
        "key_min": 0,
        "key_max": 15,
        "value_kind": "dscp",
        "value_min": 0,
        "value_max": 63,
    },
}


def generate() -> dict[str, object]:
    lines = SOURCE.read_bytes().decode("utf-8").splitlines()
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    tables: dict[str, dict[str, set[str]]] = {}
    for line_number, line in enumerate(lines, 1):
        columns = line.split("\t")
        if len(columns) != 3:
            raise ValueError(f"invalid SONiC path row {line_number}")
        source_file, path, _leaf_type = columns
        parts = path.split("/")
        if len(parts) < 3 or not all(parts):
            raise ValueError(f"invalid SONiC path row {line_number}")
        table = parts[1]
        field = parts[-1]
        record = tables.setdefault(table, {"fields": set(), "sources": set()})
        record["fields"].add(field)
        record["sources"].add(source_file)

    rendered = {
        name: {
            "fields": sorted(record["fields"]),
            "sources": sorted(record["sources"]),
            **({"dynamic_keys": True} if name in NESTED_MAPS else {}),
            **({"nested_map": NESTED_MAPS[name]} if name in NESTED_MAPS else {}),
        }
        for name, record in sorted(tables.items())
    }
    return {
        "format": 1,
        "source": schema["source"],
        "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        "path_count": len(lines),
        "table_count": len(tables),
        "tables": rendered,
        "unverified_tables": UNVERIFIED_TABLES,
        "limitations": {
            "missing_yang_imports": schema.get("pyang_error_counts", {}).get("MODULE_NOT_FOUND", 0),
            "value_validation": "nine-qos-maps-only",
            "entry_key_validation": "nine-qos-maps-only",
            "field_presence": "schema-path-presence-only-except-nine-qos-maps",
        },
    }


def _generate() -> int:
    document = generate()
    OUTPUT.write_text(
        json.dumps(document, separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        f"Wrote {OUTPUT.relative_to(ROOT)} ({document['table_count']} tables, {document['path_count']} paths)"
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", default="-", help="CONFIG_DB JSON file, or - for stdin")
    parser.add_argument(
        "--generate",
        action="store_true",
        help="regenerate the compact index from pinned local paths",
    )
    args = parser.parse_args()
    if args.generate:
        return _generate()
    from opennv_rosetta.model import ConfigError
    from opennv_rosetta.sonic_paths import validate

    try:
        text = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8")
        result = validate(text)
    except (OSError, UnicodeError, ConfigError):
        print("Invalid SONiC CONFIG_DB file", file=sys.stderr)
        return 2
    report = {
        "tables": [
            {
                "index": table.index,
                "status": table.status,
                "dynamic_keys": table.dynamic_keys,
                "entries": [
                    {
                        "index": entry.index,
                        "fields": [
                            {"index": field.index, "status": field.status} for field in entry.fields
                        ],
                    }
                    for entry in table.entries
                ],
            }
            for table in result.tables
        ],
        "summary": {
            "known_tables": result.known_tables,
            "unverified_tables": result.unverified_tables,
            "known_fields": result.known_fields,
            "unverified_fields": result.unverified_fields,
            "invalid_fields": result.invalid_fields,
        },
    }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
