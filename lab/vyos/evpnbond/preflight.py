#!/usr/bin/env python3
"""Pin the isolated declaration-only VyOS EVPN bond candidate."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

from opennv_rosetta import parse, translate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.vyos_paths import require_valid

EXPECTED = (
    "set interfaces bonding bond0 mode 802.3ad",
    "set interfaces bonding bond0 member interface eth1",
    "set interfaces bonding bond0 evpn es-id 42",
    "set interfaces bonding bond0 evpn es-sys-mac 02:01:01:01:01:01",
    "set interfaces bonding bond0 evpn es-df-pref 10",
)
CANDIDATE_SHA256 = "bbe559882afbc89ae160ef7fd9d5ec87508e9120be8ac4b1a25e6177c7f5b48d"


def validate(path: Path) -> tuple[str, ...]:
    raw = path.read_bytes()
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        raise ConfigError("EVPN bond candidate is not ASCII") from None
    lines = tuple(line for line in text.splitlines() if line)
    if lines != EXPECTED or text != "\n".join(EXPECTED) + "\n":
        raise ConfigError("EVPN bond candidate differs from its fixed allowlist")
    if hashlib.sha256(raw).hexdigest() != CANDIDATE_SHA256:
        raise ConfigError("EVPN bond candidate hash does not match its pin")
    if len(require_valid(text).commands) != len(EXPECTED):
        raise ConfigError("EVPN bond candidate statement count differs")
    device = parse("vyos", text)["opennv-rosetta:device"]
    (interface,) = device["interfaces"]["interface"]
    if interface["name"] != "bond0" or interface["config"]["vyos-bonding"] != {
        "mode": "802.3ad",
        "bond-member": [{"interface": "eth1"}],
        "evpn-mh": {
            "es-id": 42,
            "es-sys-mac": "02:01:01:01:01:01",
            "es-df-pref": 10,
        },
    }:
        raise ConfigError("EVPN bond candidate projection differs")
    if (
        parse("vyos", translate("vyos", {"opennv-rosetta:device": device}))["opennv-rosetta:device"]
        != device
    ):
        raise ConfigError("EVPN bond candidate did not round-trip")
    return lines


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: preflight.py CANDIDATE", file=sys.stderr)
        return 2
    try:
        validate(Path(sys.argv[1]))
    except (OSError, ConfigError):
        print("VyOS EVPN bond preflight failed closed", file=sys.stderr)
        return 1
    print("Pinned VyOS EVPN bond candidate passed offline preflight.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
