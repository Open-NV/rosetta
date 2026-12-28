#!/usr/bin/env python3
"""Offline exact-candidate, pinned-path, and typed-projection preflight."""

from __future__ import annotations

import sys
from pathlib import Path

from opennv_rosetta import parse, translate
from opennv_rosetta.dhcp_scopes import Projection as DHCPProjection
from opennv_rosetta.dhcp_scopes import render as render_dhcp
from opennv_rosetta.dhcp_scopes import validate as validate_dhcp
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.rpki import Projection as RPKIProjection
from opennv_rosetta.rpki import render as render_rpki
from opennv_rosetta.rpki import validate as validate_rpki
from opennv_rosetta.vyos_paths import require_valid

EXPECTED = (
    "set interfaces ethernet eth0 address 192.0.2.1/24",
    "set service dhcp-server shared-network-name LAB-DHCP authoritative",
    "set service dhcp-server shared-network-name LAB-DHCP subnet 192.0.2.0/24 subnet-id 10",
    "set service dhcp-server shared-network-name LAB-DHCP subnet 192.0.2.0/24 range 0 start 192.0.2.100",
    "set service dhcp-server shared-network-name LAB-DHCP subnet 192.0.2.0/24 range 0 stop 192.0.2.150",
    "set service dhcp-server shared-network-name LAB-DHCP subnet 192.0.2.0/24 option default-router 192.0.2.1",
    "set service dhcp-server shared-network-name LAB-DHCP subnet 192.0.2.0/24 option name-server 192.0.2.53",
    "set service dhcp-server shared-network-name LAB-DHCP subnet 192.0.2.0/24 option domain-name lab.invalid",
    "set service dhcp-server shared-network-name LAB-DHCP subnet 192.0.2.0/24 lease 3600",
    "set protocols rpki cache '198.51.100.20' port '3323'",
    "set protocols rpki cache '198.51.100.20' preference '100'",
    "set protocols rpki cache '203.0.113.20' port '3323'",
    "set protocols rpki cache '203.0.113.20' preference '200'",
    "set protocols rpki polling-period '600'",
)


def validate(path: Path) -> tuple[dict, dict]:
    source = path.read_text(encoding="utf-8")
    lines = tuple(line.strip() for line in source.splitlines() if line.strip())
    if lines != EXPECTED or any(
        not line.isprintable() or any(character in line for character in "$`;&|<>\\")
        for line in lines
    ):
        raise ConfigError("DHCP and RPKI candidate differs from its fixed safe plan")
    require_valid(source)
    model = parse("vyos", source)
    rendered = translate("vyos", model)
    require_valid(rendered)
    if parse("vyos", rendered) != model:
        raise ConfigError("Combined Ethernet, DHCP and RPKI model did not round-trip")

    dhcp = DHCPProjection("vyos")
    rpki = RPKIProjection("vyos")
    for statement in inspect("vyos", source).statements:
        if statement.command == EXPECTED[0]:
            continue
        handled = dhcp.consume(statement)
        handled = rpki.consume(statement) or handled
        if not handled:
            raise ConfigError("Candidate contains an unprojected statement")
    dhcp_data, rpki_data = dhcp.data(), rpki.data()
    if dhcp_data is None or rpki_data is None:
        raise ConfigError("Candidate omitted a required DHCP or RPKI subtree")
    validate_dhcp(dhcp_data)
    validate_rpki(rpki_data)

    reparsed_dhcp = DHCPProjection("vyos")
    for statement in inspect("vyos", render_dhcp("vyos", dhcp_data)).statements:
        reparsed_dhcp.consume(statement)
    reparsed_rpki = RPKIProjection("vyos")
    for statement in inspect("vyos", render_rpki("vyos", rpki_data)).statements:
        reparsed_rpki.consume(statement)
    if reparsed_dhcp.data() != dhcp_data or reparsed_rpki.data() != rpki_data:
        raise ConfigError("DHCP or RPKI projection did not round-trip")
    if (
        len(lines) != 14
        or dhcp_data["shared-network"][0]["subnet"][0]["range"][0]
        != {"id": 0, "start": "192.0.2.100", "stop": "192.0.2.150"}
        or len(rpki_data["cache"]) != 2
    ):
        raise ConfigError("Candidate statement count or expected values differ")
    return dhcp_data, rpki_data


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: validate.py CANDIDATE", file=sys.stderr)
        return 2
    try:
        validate(Path(sys.argv[1]))
    except (OSError, ConfigError):
        print("VyOS DHCP and RPKI campaign failed offline preflight.", file=sys.stderr)
        return 1
    print("VyOS DHCP and RPKI candidate passed pinned-path and typed preflight.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
