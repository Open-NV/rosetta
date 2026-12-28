#!/usr/bin/env python3
"""Sealed offline preflight for one VyOS conntrack sizing readback."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = next(
    parent for parent in Path(__file__).resolve().parents if (parent / "opennv_rosetta").is_dir()
)
sys.path.insert(0, str(ROOT))
from opennv_rosetta import parse, translate
from opennv_rosetta.vyos_paths import require_valid

EXPECTED = "4063b7848bb131394790b5bf80af219c3d92d7e7b3da8cc6a71a4d2671abb1ba"
EXPECTED_LINES = 3


def validate(path: Path) -> list[str]:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise ValueError("conntrack candidate differs from the sealed plan")
    text = raw.decode("ascii")
    lines = text.splitlines()
    if len(lines) != EXPECTED_LINES or any(
        not line.startswith("set system conntrack ") for line in lines
    ):
        raise ValueError("conntrack candidate shape is invalid")
    if len(require_valid(text).commands) != EXPECTED_LINES:
        raise ValueError("conntrack candidate contains an invalid VyOS path")
    model = parse("vyos", text)
    if parse("vyos", translate("vyos", model)) != model:
        raise ValueError("conntrack configuration failed its typed round trip")
    conntrack = model["opennv-rosetta:device"]["resource-controls"]
    if conntrack != {
        "profile": "vyos",
        "table-size": 196608,
        "hash-size": 49152,
        "expect-table-size": 3072,
    }:
        raise ValueError("conntrack candidate model does not match the sealed values")
    return lines


def main() -> int:
    try:
        if len(sys.argv) != 2:
            raise ValueError("usage")
        rows = validate(Path(sys.argv[1]))
    except Exception:
        print("VyOS conntrack candidate failed sealed offline validation.", file=sys.stderr)
        return 1
    print(f"VyOS conntrack candidate passed offline validation ({len(rows)} statements).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
