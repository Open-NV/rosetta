#!/usr/bin/env python3
"""Pin and type-check the synthetic VyOS bridge/VLAN candidate offline."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

from opennv_rosetta import parse, translate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.vyos_paths import require_valid

EXPECTED = (
    "set interfaces bridge br100 enable-vlan",
    "set interfaces bridge br100 stp",
    "set interfaces bridge br100 hello-time 2",
    "set interfaces bridge br100 member interface eth0 allowed-vlan 10-20",
    "set interfaces bridge br100 member interface eth1 native-vlan 10",
    "set interfaces bridge br100 vif 10 address 192.0.2.1/24",
    "set interfaces bridge br100 vif 20 address 198.51.100.1/24",
    "set interfaces bridge br100 mtu 1500",
    "set interfaces bridge br101 mtu 1400",
    "set interfaces bridge br101 disable",
)
CANDIDATE_SHA256 = "235d4eb5fdae339c8b6f0c10bcb0f527b732f693b7f10b370fd2242823a95f22"
EXPECTED_INTERFACES = [
    {
        "name": "br100",
        "config": {
            "name": "br100",
            "vyos-bridge": {
                "enable-vlan": True,
                "stp": True,
                "hello-time": 2,
                "bridge-member": [
                    {"interface": "eth0", "allowed-vlan": ["10-20"]},
                    {"interface": "eth1", "native-vlan": 10},
                ],
                "bridge-vif": [
                    {"vlan-id": 10, "vif-address": ["192.0.2.1/24"]},
                    {"vlan-id": 20, "vif-address": ["198.51.100.1/24"]},
                ],
            },
            "mtu": 1500,
        },
    },
    {
        "name": "br101",
        "config": {"name": "br101", "vyos-bridge": {}, "mtu": 1400, "enabled": False},
    },
]


def validate(path: Path) -> tuple[str, ...]:
    raw = path.read_bytes()
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        raise ConfigError("Bridge VLAN candidate is not ASCII") from None
    lines = tuple(line for line in text.splitlines() if line)
    if lines != EXPECTED or text != "\n".join(EXPECTED) + "\n":
        raise ConfigError("Bridge VLAN candidate differs from its fixed allowlist")
    if hashlib.sha256(raw).hexdigest() != CANDIDATE_SHA256:
        raise ConfigError("Bridge VLAN candidate hash does not match its pin")
    if len(require_valid(text).commands) != len(EXPECTED):
        raise ConfigError("Bridge VLAN candidate statement count differs")
    model = parse("vyos", text)
    device = model["opennv-rosetta:device"]
    if device.get("interfaces", {}).get("interface") != EXPECTED_INTERFACES:
        raise ConfigError("Bridge VLAN candidate projection differs")
    if parse("vyos", translate("vyos", model)) != model:
        raise ConfigError("Bridge VLAN candidate did not round-trip")
    return lines


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: preflight.py CANDIDATE", file=sys.stderr)
        return 2
    try:
        validate(Path(sys.argv[1]))
    except (OSError, ConfigError):
        print("VyOS bridge VLAN preflight failed closed", file=sys.stderr)
        return 1
    print("Pinned VyOS bridge VLAN candidate passed offline preflight.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
