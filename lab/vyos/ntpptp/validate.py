#!/usr/bin/env python3
"""Sealed offline preflight for the passive VyOS ntpptp candidate."""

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

EXPECTED = "7b886c3b0fdb41d7e01a68c8c7e95ae96f91682d8958b714d6ab22295472b3cc"
EXPECTED_LINES = 4


def validate(path: Path) -> list[str]:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise ValueError("ntpptp candidate differs from the sealed plan")
    text = raw.decode("ascii")
    lines = text.splitlines()
    if len(lines) != EXPECTED_LINES or any(
        not line.startswith("set service ntp ") for line in lines
    ):
        raise ValueError("ntpptp candidate shape is invalid")
    if len(require_valid(text).commands) != EXPECTED_LINES:
        raise ValueError("ntpptp candidate contains an invalid VyOS path")
    model = parse("vyos", text)
    if parse("vyos", translate("vyos", model)) != model:
        raise ValueError("ntpptp configuration failed its typed round trip")
    return lines


def main() -> int:
    try:
        if len(sys.argv) != 2:
            raise ValueError("usage")
        rows = validate(Path(sys.argv[1]))
    except Exception:
        print("VyOS ntpptp candidate failed sealed offline validation.", file=sys.stderr)
        return 1
    print(f"VyOS ntpptp candidate passed offline validation ({len(rows)} statements).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
