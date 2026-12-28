#!/usr/bin/env python3
"""Offline pinned-path and projection preflight for the VyOS access campaign."""

from __future__ import annotations

import sys
from pathlib import Path

from opennv_rosetta import ConfigError, inspect, parse, translate
from opennv_rosetta.sflow import Projection as SFlowProjection
from opennv_rosetta.sflow import render as render_sflow
from opennv_rosetta.vyos_bridge_filter import Projection as BridgeFilterProjection
from opennv_rosetta.vyos_bridge_filter import render as render_bridge_filter
from opennv_rosetta.vyos_paths import require_valid

EXPECTED = (
    "set interfaces bridge br10 address 192.0.2.10/29",
    "set interfaces bridge br10 member interface eth0",
    "set interfaces bridge br10 member interface eth1",
    "set firewall bridge forward filter default-action drop",
    "set firewall bridge forward filter rule 10 action accept",
    "set firewall bridge forward filter rule 10 source mac-address 02:00:00:00:aa:10",
    "set firewall bridge forward filter rule 20 action drop",
    "set firewall bridge forward filter rule 20 destination mac-address 02:00:00:00:aa:20",
    "set system sflow agent-interface br10",
    "set system sflow interface eth0",
    "set system sflow interface eth1",
    "set system sflow polling 10",
    "set system sflow sampling-rate 100",
    "set system sflow server 192.0.2.11 port 6343",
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
        raise ConfigError("Access campaign differs from its fixed safe candidate")
    require_valid(source)
    full = parse("vyos", source)
    rendered = translate("vyos", full)
    require_valid(rendered)
    if parse("vyos", rendered) != full:
        raise ConfigError("Access configuration changed during full round trip")

    bridge = BridgeFilterProjection("vyos")
    sflow = SFlowProjection("vyos")
    bridge_lines = []
    sflow_lines = []
    for statement in inspect("vyos", source).statements:
        if statement.fields[:3] == ("set", "firewall", "bridge"):
            if not bridge.consume(statement):
                raise ConfigError("Access bridge filter statement was not projected")
            bridge_lines.append(statement.command)
        elif statement.fields[:3] == ("set", "system", "sflow"):
            if not sflow.consume(statement):
                raise ConfigError("Access sFlow statement was not projected")
            sflow_lines.append(statement.command)

    bridge_data = bridge.data()
    sflow_data = sflow.data()
    if bridge_data is None or sflow_data is None:
        raise ConfigError("Access projections are incomplete")
    if set(render_sflow("vyos", sflow_data).splitlines()) != set(sflow_lines):
        raise ConfigError("Access sFlow projection did not round-trip")
    if render_bridge_filter("vyos", bridge_data).splitlines() != bridge_lines:
        raise ConfigError("Access bridge filter projection is incomplete")


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: validate.py CANDIDATE", file=sys.stderr)
        return 2
    try:
        validate(Path(sys.argv[1]))
    except (OSError, ConfigError):
        print("VyOS access campaign failed offline preflight", file=sys.stderr)
        return 1
    print("VyOS access campaign passed 14 pinned-path and projection checks.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
