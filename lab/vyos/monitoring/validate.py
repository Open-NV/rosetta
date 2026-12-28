#!/usr/bin/env python3
"""Sealed offline preflight for the passive VyOS monitoring candidate."""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = next(
    parent
    for parent in Path(__file__).resolve().parents
    if (parent / "opennv_rosetta").is_dir()
)
sys.path.insert(0, str(ROOT))
from opennv_rosetta import parse, translate
from opennv_rosetta.vyos_paths import require_valid

EXPECTED = "7dc11a688b84cffdaad28ccb5d8fe6d836c89221314c2289d6fc7bfc44dd2e43"
EXPECTED_LINES = 3


def validate(path: Path) -> list[str]:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise ValueError("monitoring candidate differs from the sealed plan")
    text = raw.decode("ascii")
    lines = text.splitlines()
    if len(lines) != EXPECTED_LINES or any(not line.startswith("set service monitoring ") for line in lines):
        raise ValueError("monitoring candidate shape is invalid")
    if len(require_valid(text).commands) != EXPECTED_LINES:
        raise ValueError("monitoring candidate contains an invalid VyOS path")
    model = parse("vyos",text)
    if parse("vyos", translate("vyos", model)) != model:
        raise ValueError("monitoring configuration failed its typed round trip")
    return lines


def main() -> int:
    try:
        if len(sys.argv) != 2:
            raise ValueError("usage")
        rows = validate(Path(sys.argv[1]))
    except Exception:
        print("VyOS monitoring candidate failed sealed offline validation.", file=sys.stderr)
        return 1
    print(f"VyOS monitoring candidate passed offline validation ({len(rows)} statements).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
