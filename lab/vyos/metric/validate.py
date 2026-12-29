#!/usr/bin/env python3
"""Pinned-path preflight for isolated VyOS route-map metric variants."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = next(
    parent for parent in Path(__file__).resolve().parents if (parent / "opennv_rosetta").is_dir()
)
sys.path.insert(0, str(ROOT))
from opennv_rosetta.vyos_paths import require_valid  # noqa: E402

VALUES = ("0", "75", "4294967295", "+10", "-10", "rtt", "+rtt", "-rtt")
EXPECTED = tuple(
    line
    for name, value in zip(
        (
            "LAB-METRIC-ABS-0",
            "LAB-METRIC-ABS-75",
            "LAB-METRIC-ABS-MAX",
            "LAB-METRIC-INC-10",
            "LAB-METRIC-DEC-10",
            "LAB-METRIC-RTT",
            "LAB-METRIC-INC-RTT",
            "LAB-METRIC-DEC-RTT",
        ),
        VALUES,
        strict=True,
    )
    for line in (
        f"set policy route-map {name} rule 10 set metric {value}",
        f"set policy route-map {name} rule 10 action permit",
    )
)


def validate(path: Path) -> tuple[str, ...]:
    text = path.read_text(encoding="ascii")
    lines = tuple(line for line in text.splitlines() if line)
    if lines != EXPECTED:
        raise ValueError("metric candidate differs from the fixed eight-variant plan")
    if len(require_valid(text).commands) != len(EXPECTED):
        raise ValueError("metric candidate contains an invalid VyOS command path")
    return lines


def main() -> int:
    try:
        if len(sys.argv) != 2:
            raise ValueError("usage")
        lines = validate(Path(sys.argv[1]))
    except (OSError, UnicodeError, ValueError):
        print("VyOS metric candidate failed fixed-plan preflight.", file=sys.stderr)
        return 1
    print(f"VyOS metric candidate passed pinned-path preflight ({len(lines)} statements).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
