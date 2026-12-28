"""Strict EOS named interface tracking object declarations."""

from __future__ import annotations

import re

from .model import ConfigError

FIELD = "eos-track"
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}")
NUMBER = r"(?:0|[1-9][0-9]{0,4})"
INTERFACE_IDS = {
    "ethernet": re.compile(NUMBER + r"(?:/" + NUMBER + r"){0,2}"),
    "loopback": re.compile(NUMBER),
    "management": re.compile(NUMBER),
    "port-channel": re.compile(NUMBER),
    "vlan": re.compile(NUMBER),
    "vxlan": re.compile(NUMBER),
}
TRACK = re.compile(
    r"track ([A-Za-z0-9][A-Za-z0-9_.-]{0,31}) interface "
    r"(ethernet|loopback|management|port-channel|vlan|vxlan) ?"
    r"([A-Za-z0-9/]+) (line-protocol)",
    re.IGNORECASE,
)
NUMERIC_TRACK = re.compile(r"track [0-9]+ interface ")


def _require(condition: bool) -> None:
    if not condition:
        raise ConfigError("Invalid EOS named interface tracking object")


def _canonical_interface(kind: str, number: str) -> str:
    kind = kind.lower()
    grammar = INTERFACE_IDS[kind]
    _require(grammar.fullmatch(number) is not None)
    return kind.title() + number


def _validate_rows(rows) -> None:
    _require(isinstance(rows, list) and rows)
    seen = set()
    for row in rows:
        _require(isinstance(row, dict) and set(row) == {"name", "interface", "mode"})
        name, interface, mode = row["name"], row["interface"], row["mode"]
        _require(isinstance(name, str) and NAME.fullmatch(name) is not None)
        _require(isinstance(interface, str) and mode == "line-protocol")
        match = re.fullmatch(
            r"(Ethernet|Loopback|Management|Port-Channel|Vlan|Vxlan)(.+)", interface
        )
        _require(match is not None)
        kind, number = match.groups()
        _require(_canonical_interface(kind, number) == interface)
        _require(name not in seen)
        seen.add(name)


def consume(line: str, system: dict) -> bool:
    """Consume one top-level EOS track declaration into ``system``.

    Numeric IOS-style ``track <id> interface ...`` statements are left for the
    existing first-hop redundancy parser. Other malformed named tracking input
    fails closed instead of disappearing as an unmodeled EOS command.
    """
    if not isinstance(line, str):
        return False
    if line.startswith(("track ", "no track ", "default track ")):
        _require(isinstance(system, dict))
    if line.startswith(("no track ", "default track ")):
        raise ConfigError("EOS tracking deletion is not represented by this adapter")
    if not line.startswith("track "):
        return False
    if NUMERIC_TRACK.match(line):
        return False
    match = TRACK.fullmatch(line)
    _require(match is not None)
    name, kind, number, mode = match.groups()
    row = {
        "name": name,
        "interface": _canonical_interface(kind, number),
        "mode": mode.lower(),
    }
    if FIELD in system:
        _validate_rows(system[FIELD])
        _require(all(existing["name"] != name for existing in system[FIELD]))
        system[FIELD].append(row)
    else:
        system[FIELD] = [row]
    return True


def validate(system: dict) -> None:
    """Validate only the EOS tracking extension in a system configuration."""
    _require(isinstance(system, dict))
    if FIELD in system:
        _validate_rows(system[FIELD])


def lines(system: dict) -> list[str]:
    """Render the validated EOS tracking declarations in stored order."""
    validate(system)
    result = []
    for row in system.get(FIELD, []):
        kind_number = re.fullmatch(
            r"(Ethernet|Loopback|Management|Port-Channel|Vlan|Vxlan)(.+)",
            row["interface"],
        )
        _require(kind_number is not None)
        kind, number = kind_number.groups()
        result.append(f"track {row['name']} interface {kind.lower()} {number} {row['mode']}")
    return result
