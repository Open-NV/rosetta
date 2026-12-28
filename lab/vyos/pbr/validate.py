#!/usr/bin/env python3
"""Offline exact-path preflight for the isolated dual-stack PBR candidate."""

from __future__ import annotations

import sys
from pathlib import Path

from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.pbr_policy import Projection, render
from opennv_rosetta.vyos_paths import require_valid

EXPECTED = (
    "set interfaces ethernet eth0 address 192.0.2.1/29",
    "set interfaces ethernet eth0 address 2001:db8:100::1/64",
    "set policy route LAB-V4 rule 10 source address 192.0.2.0/29",
    "set policy route LAB-V4 rule 10 set table 100",
    "set policy route LAB-V4 rule 20 source address 198.51.100.0/24",
    "set policy route LAB-V4 rule 20 set table main",
    "set policy route LAB-V4 interface eth0",
    "set policy route6 LAB-V6 rule 10 source address 2001:db8:100::/64",
    "set policy route6 LAB-V6 rule 10 set table 100",
    "set policy route6 LAB-V6 rule 20 source address 2001:db8:200::/64",
    "set policy route6 LAB-V6 rule 20 set table main",
    "set policy route6 LAB-V6 interface eth0",
)


def validate(path: Path) -> None:
    source = path.read_text(encoding="utf-8")
    lines = tuple(line.strip() for line in source.splitlines() if line.strip())
    if lines != EXPECTED or any(
        not line.isprintable()
        or not line.startswith("set ")
        or any(character in line for character in "$`;&|<>\\")
        for line in lines
    ):
        raise ConfigError("PBR candidate differs from its fixed safe plan")
    require_valid(source)
    projection = Projection("vyos")
    pbr_lines = []
    for statement in inspect("vyos", source).statements:
        if statement.fields[:2] == ("set", "policy"):
            if not projection.consume(statement):
                raise ConfigError("PBR statement was not projected")
            pbr_lines.append(statement.command)
        elif statement.fields[:4] == ("set", "interfaces", "ethernet", "eth0") and statement.fields[4:5] == ("address",):
            continue
        else:
            raise ConfigError("PBR statement was not projected")
    data = projection.data()
    if data is None or render("vyos", data) != "\n".join(pbr_lines) + "\n":
        raise ConfigError("PBR configuration did not round-trip")
    if len(lines) != 12 or {
        row["name"] for row in data["route"]
    } != {"LAB-V4", "LAB-V6"}:
        raise ConfigError("PBR candidate row count or route families differ")


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: validate.py CANDIDATE", file=sys.stderr)
        return 2
    try:
        validate(Path(sys.argv[1]))
    except (OSError, ConfigError):
        print("VyOS PBR campaign failed offline preflight", file=sys.stderr)
        return 1
    print("VyOS PBR campaign passed pinned-path and typed-projection preflight.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
