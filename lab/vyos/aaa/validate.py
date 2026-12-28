#!/usr/bin/env python3
"""Seal and preflight the fixed, non-secret AAA lab candidate."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from opennv_rosetta.vyos_paths import require_valid

CANDIDATE = Path(__file__).with_name("candidate.set")
EXPECTED_SHA256 = "bfbe60ba628e94ed8a3de561adbac30add1518fa153335e5a28eef79afba09d5"


RADIUS = Path(__file__).with_name("radius.set")
RADIUS_SHA256 = "f00251ec779bfb78dc279ca0e72332274cfdb52b03329919b461c1462810d85a"
PLANS = {
    "aaa": (CANDIDATE, EXPECTED_SHA256, 7),
    "aaa-radius": (RADIUS, RADIUS_SHA256, 11),
}


def validate(path: Path = CANDIDATE, phase: str = "aaa") -> list[str]:
    _, digest, size = PLANS[phase]
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("candidate differs from sealed AAA plan")
    lines = data.decode("ascii").splitlines()
    if len(lines) != size or any(not line.startswith("set ") for line in lines):
        raise ValueError("candidate shape is invalid")
    if len(require_valid(data.decode("ascii")).commands) != size:
        raise ValueError("candidate contains an invalid VyOS path")
    if any(word in data.lower() for word in (b" key ", b"secret", b"password", b"username")):
        raise ValueError("candidate must not contain authentication material")
    return lines


def main() -> int:
    try:
        phase = sys.argv[2] if len(sys.argv) == 3 else "aaa"
        lines = validate(Path(sys.argv[1]) if len(sys.argv) >= 2 else CANDIDATE, phase)
        if len(sys.argv) not in (1, 2, 3):
            raise ValueError("usage")
    except Exception:
        print("VyOS AAA candidate failed sealed offline validation.", file=sys.stderr)
        return 1
    print(f"VyOS AAA candidate passed sealed offline validation ({len(lines)} statements).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
