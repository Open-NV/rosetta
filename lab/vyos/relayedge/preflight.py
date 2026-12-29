#!/usr/bin/env python3
"""Pin and type-check the documentation-address VyOS DHCPv4 relay candidate."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

from opennv_rosetta import parse, translate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.vyos_paths import require_valid

EXPECTED = (
    "set interfaces ethernet eth0 address 198.51.100.1/24",
    "set interfaces ethernet eth1 address 192.0.2.1/24",
    "set service dhcp-relay listen-interface eth1",
    "set service dhcp-relay upstream-interface eth0",
    "set service dhcp-relay server 198.51.100.2",
    "set service dhcp-relay relay-options relay-agents-packets discard",
)
CANDIDATE_SHA256 = "ce2021782e73188fc5ea62dafd19bf2d632b61121a5da5da05af6fc8772e8a70"
EXPECTED_MODEL = {
    "opennv-rosetta:device": {
        "dhcp-relay": {
            "relay": [
                {
                    "profile": "vyos",
                    "kind": "dhcp-relay-service",
                    "interface": "service",
                    "family": "ipv4",
                    "listen-interface": ["eth1"],
                    "upstream-interface": ["eth0"],
                    "servers": ["198.51.100.2"],
                    "relay-agents-packets": "discard",
                }
            ]
        },
        "interfaces": {
            "interface": [
                {
                    "name": "eth0",
                    "config": {"name": "eth0", "address": ["198.51.100.1/24"]},
                },
                {
                    "name": "eth1",
                    "config": {"name": "eth1", "address": ["192.0.2.1/24"]},
                },
            ]
        },
    }
}


def check_fixed(
    candidate: Path, expected: tuple[str, ...], digest: str, oracle: dict
) -> tuple[str, ...]:
    raw = candidate.read_bytes()
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        raise ConfigError("DHCP relay candidate is not ASCII") from None
    if text != "\n".join(expected) + "\n":
        raise ConfigError("DHCP relay candidate differs from its fixed allowlist")
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ConfigError("DHCP relay candidate hash does not match its pin")
    if len(require_valid(text).commands) != len(expected):
        raise ConfigError("DHCP relay candidate statement count differs")
    model = parse("vyos", text)
    if model != oracle:
        raise ConfigError("DHCP relay candidate projection differs")
    if parse("vyos", translate("vyos", model)) != model:
        raise ConfigError("DHCP relay candidate did not round-trip")
    return expected


def validate(candidate: Path) -> tuple[str, ...]:
    return check_fixed(candidate, EXPECTED, CANDIDATE_SHA256, EXPECTED_MODEL)


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: preflight.py CANDIDATE", file=sys.stderr)
        return 2
    try:
        validate(Path(sys.argv[1]))
    except (OSError, ConfigError):
        print("VyOS DHCP relay preflight failed closed", file=sys.stderr)
        return 1
    print("Pinned VyOS DHCP relay candidate passed offline preflight.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
