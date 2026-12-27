#!/usr/bin/env python3
"""Compatibility entrypoint for the shared policy/OSPFv3 sanitizer."""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

if len(sys.argv) != 3:
    print("Usage: sanitize-policy-capture.py SCRATCH CAPTURE_DIR", file=sys.stderr)
    raise SystemExit(2)

shared = Path(__file__).with_name("sanitize-config-capture.py")
sys.argv = [str(shared), sys.argv[1], sys.argv[2], "policy"]
runpy.run_path(str(shared), run_name="__main__")
