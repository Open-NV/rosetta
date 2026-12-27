#!/usr/bin/env python3
"""Preflight a tracked VyOS candidate with path and typed checks."""

from __future__ import annotations

import sys
from pathlib import Path

from opennv_rosetta import parse, translate
from opennv_rosetta.vyos_paths import require_valid


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: validate-extra.py CANDIDATE", file=sys.stderr)
        return 2
    try:
        text = Path(sys.argv[1]).read_text(encoding="utf-8")
        if not text or any(
            not line.startswith("set ")
            or not line.isprintable()
            or any(c in line for c in "$\x60;&|<>\\")
            for line in text.splitlines()
        ):
            raise ValueError
        path_result = require_valid(text)
        model = parse("vyos", text)
        rendered = translate("vyos", model)
        if parse("vyos", rendered) != model or not require_valid(rendered).valid:
            raise ValueError
    except Exception:
        print("VyOS extra candidate failed path/profile preflight", file=sys.stderr)
        return 1
    print(
        f"VyOS extra candidate passed {len(path_result.commands)} path checks and typed round-trip."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
