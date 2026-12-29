#!/usr/bin/env python3
"""Require the exact candidate embedded in the bounded guest probe."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) not in {1, 2}:
        raise SystemExit("Usage: validate.py [CANDIDATE]")
    root = Path(__file__).resolve().parent
    spec = importlib.util.spec_from_file_location("vyos_pref64_probe", root / "probe.py")
    if spec is None or spec.loader is None:
        raise SystemExit("PREF64 probe unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    expected = module.CANDIDATE.encode("ascii")
    supplied = Path(sys.argv[1] if len(sys.argv) == 2 else root / "candidate.set").read_bytes()
    if supplied != expected:
        raise SystemExit("PREF64 candidate differs from the fixed guest probe")
    print("PREF64 candidate matches fixed guest probe")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
