#!/usr/bin/env python3
"""Offline exact-path preflight for a fixed, isolated VyOS VXLAN/EVPN candidate."""

from __future__ import annotations

import sys
from pathlib import Path

from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.vyos_paths import require_valid
from opennv_rosetta.vyos_vxlan import Projection, render

EXPECTED = (
    "set interfaces ethernet eth0 address 192.0.2.2/24",
    "set protocols bgp system-as 64512",
    "set protocols bgp address-family l2vpn-evpn advertise-all-vni",
    "set protocols bgp address-family l2vpn-evpn flooding head-end-replication",
    "set protocols bgp address-family l2vpn-evpn vni 10110 rd 192.0.2.2:10110",
    "set protocols bgp address-family l2vpn-evpn vni 10110 route-target import 64512:10110",
    "set protocols bgp address-family l2vpn-evpn vni 10110 route-target export 64512:10110",
    "set interfaces vxlan vxlan10 parameters external",
    "set interfaces vxlan vxlan10 source-address 192.0.2.2",
    "set interfaces vxlan vxlan10 vlan-to-vni 110 vni 10110",
    "set interfaces bridge br110 member interface vxlan10",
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
        raise ConfigError("Fabric candidate differs from its fixed safe plan")
    require_valid(source)
    projection = Projection("vyos")
    projected = []
    generic = {EXPECTED[0], EXPECTED[1]}
    for statement in inspect("vyos", source).statements:
        if statement.command in generic:
            continue
        if not projection.consume(statement):
            raise ConfigError("Fabric statement was not projected")
        projected.append(statement.command)
    data = projection.data()
    reparsed = Projection("vyos")
    for statement in inspect("vyos", render("vyos", data)).statements:
        reparsed.consume(statement)
    if data is None or reparsed.data() != data:
        raise ConfigError("Fabric configuration did not round-trip")
    if len(lines) != 11 or data["evpn"]["vni"][0]["id"] != 10110:
        raise ConfigError("Fabric candidate count or VNI differs")


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: validate.py CANDIDATE", file=sys.stderr)
        return 2
    try:
        validate(Path(sys.argv[1]))
    except (OSError, ConfigError):
        print("VyOS fabric campaign failed offline preflight", file=sys.stderr)
        return 1
    print("VyOS fabric campaign passed pinned-path and typed-projection preflight.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
