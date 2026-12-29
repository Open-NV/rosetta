#!/usr/bin/env python3
"""Preflight the fixed, documentation-address VyOS BGP candidate offline."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from opennv_rosetta.model import ConfigError
from opennv_rosetta.parsers import parse
from opennv_rosetta.references import check_references
from opennv_rosetta.render import translate
from opennv_rosetta.vyos_paths import require_valid

CANDIDATE_SHA256 = "1487588debe18dccd9801e4071b28ded65f533baff73d43836281e4c5a1dfd75"


def validate(candidate: Path) -> dict:
    expected_path = Path(__file__).with_name("expected.json")
    raw = candidate.read_bytes()
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        raise ConfigError("BGP candidate is not ASCII") from None
    if hashlib.sha256(raw).hexdigest() != CANDIDATE_SHA256:
        raise ConfigError("BGP candidate differs from its fixed digest")
    if len(require_valid(text).commands) != 15:
        raise ConfigError("BGP candidate statement count differs")
    model = parse("vyos", text)
    expected = json.loads(expected_path.read_text(encoding="ascii"))
    if model != expected:
        raise ConfigError("BGP candidate differs from its independent model oracle")
    if parse("vyos", translate("vyos", model)) != expected:
        raise ConfigError("BGP candidate did not round-trip")
    unresolved = check_references(model)
    if unresolved:
        raise ConfigError("BGP candidate contains unresolved references")
    return model


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: preflight.py CANDIDATE", file=sys.stderr)
        return 2
    try:
        validate(Path(sys.argv[1]).resolve())
    except (OSError, ConfigError, ValueError):
        print("VyOS BGP offline preflight failed closed", file=sys.stderr)
        return 1
    print("Pinned VyOS BGP candidate passed offline preflight.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
