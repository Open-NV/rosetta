#!/usr/bin/env python3
"""Sealed offline preflight for one VyOS offload readback."""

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

EXPECTED = "2d5bc2665d8e73f59a793a0e1bf37cc5e21df4055f376e2729540054d1f25a92"
EXPECTED_LINES = 7


def validate(path: Path) -> list[str]:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise ValueError("offload candidate differs from the sealed plan")
    text = raw.decode("ascii")
    lines = text.splitlines()
    if len(lines) != EXPECTED_LINES or any(
        not line.startswith(("set interfaces ethernet eth0 ", "set firewall flowtable LABFLOW "))
        for line in lines
    ):
        raise ValueError("offload candidate shape is invalid")
    if len(require_valid(text).commands) != EXPECTED_LINES:
        raise ValueError("offload candidate contains an invalid VyOS path")
    model = parse("vyos", text)
    if parse("vyos", translate("vyos", model)) != model:
        raise ValueError("offload configuration failed its typed round trip")
    offload = model["opennv-rosetta:device"]["vyos-offload"]
    if offload != {
        "profile": "vyos",
        "ethernet": [{"name": "eth0", "feature": ["sg", "gso", "tso", "gro"]}],
        "flowtable": [{"name": "LABFLOW", "interface": ["eth0"], "offload": "software"}],
    }:
        raise ValueError("offload candidate model does not match the sealed values")
    return lines


def main() -> int:
    try:
        if len(sys.argv) != 2:
            raise ValueError("usage")
        rows = validate(Path(sys.argv[1]))
    except Exception:
        print("VyOS offload candidate failed sealed offline validation.", file=sys.stderr)
        return 1
    print(f"VyOS offload candidate passed offline validation ({len(rows)} statements).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
