#!/usr/bin/env python3
"""Offline path/arity checker for release-pinned VyOS set/delete commands."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from opennv_rosetta.model import ConfigError
from opennv_rosetta.vyos_paths import validate


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", default="-", help="command file, or - for stdin")
    args = parser.parse_args()
    try:
        text = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8")
        result = validate(text)
    except (OSError, UnicodeError, ConfigError):
        print("Invalid VyOS command file", file=sys.stderr)
        return 2

    report = {
        "valid": result.valid,
        "commands": [
            {
                "index": item.index,
                "operation": item.operation,
                "valid": item.valid,
                **({"code": item.code} if item.code else {}),
            }
            for item in result.commands
        ],
    }
    print(json.dumps(report, indent=2))
    return 0 if result.valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
