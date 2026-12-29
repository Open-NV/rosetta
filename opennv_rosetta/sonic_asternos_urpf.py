"""Version-scoped AsterNOS uRPF CLI examples, separate from community SONiC.

This module validates local snippets only. It does not connect to a switch or
claim that a documented CLI command is available on an unverified SKU/build.
"""

from __future__ import annotations

import re

from .model import ConfigError

ROOT = "opennv-sonic-asternos-urpf:urpf"
V5 = "asternos-enterprise-v5"
V6 = "asternos-enterprise-v6"
PROFILES = {V5, V6}
_HEADER = re.compile(r"interface ethernet ([1-9][0-9]{0,3})\Z")


def _require(ok: bool) -> None:
    if not ok:
        raise ConfigError("Invalid AsterNOS uRPF configuration")


def _profile(value: object) -> str:
    _require(isinstance(value, str) and value in PROFILES)
    return value


def _name(value: object) -> str:
    _require(isinstance(value, str) and re.fullmatch(r"Ethernet[1-9][0-9]{0,3}", value) is not None)
    return value


def validate(candidate: object) -> dict:
    """Validate the closed, versioned local representation."""
    _require(isinstance(candidate, dict) and set(candidate) == {ROOT})
    data = candidate[ROOT]
    _require(isinstance(data, dict) and set(data) == {"profile", "interface"})
    profile = _profile(data["profile"])
    rows = data["interface"]
    _require(isinstance(rows, list) and bool(rows))
    seen: set[str] = set()
    result = []
    allowed = {"strict", "loose"} | ({"disabled"} if profile == V5 else set())
    for row in rows:
        _require(isinstance(row, dict) and set(row) == {"name", "mode"})
        name = _name(row["name"])
        mode = row["mode"]
        _require(isinstance(mode, str) and mode in allowed and name not in seen)
        seen.add(name)
        result.append({"name": name, "mode": mode})
    checked = {ROOT: {"profile": profile, "interface": result}}
    _require(checked == candidate)
    return checked


def parse(text: str, profile: str) -> dict:
    """Parse only the documented AsterNOS Ethernet-interface uRPF subset."""
    profile = _profile(profile)
    _require(isinstance(text, str) and text.isascii() and 0 < len(text) <= 65536)
    text = text.replace("\r\n", "\n")
    _require("\r" not in text and not re.search(r"[^\x0a\x20-\x7e]", text))
    lines = text.splitlines()
    rows = []
    index = 0
    while index < len(lines):
        if lines[index] == "" and index == len(lines) - 1:
            break
        header = _HEADER.fullmatch(lines[index])
        _require(header is not None and index + 1 < len(lines))
        command = lines[index + 1]
        if command in {" ip urpf strict", " ip urpf loose"}:
            mode = command.removeprefix(" ip urpf ")
        elif command == " no ip urpf" and profile == V5:
            mode = "disabled"
        else:
            raise ConfigError("Invalid AsterNOS uRPF configuration")
        rows.append({"name": "Ethernet" + header[1], "mode": mode})
        index += 2
        if index < len(lines) and lines[index] == "":
            index += 1
    return validate({ROOT: {"profile": profile, "interface": rows}})


def render(candidate: object) -> str:
    """Render canonical CLI for the validated vendor/version profile."""
    checked = validate(candidate)[ROOT]
    result = []
    for row in checked["interface"]:
        result.append(f"interface ethernet {row['name'].removeprefix('Ethernet')}")
        if row["mode"] == "disabled":
            result.append(" no ip urpf")
        else:
            result.append(f" ip urpf {row['mode']}")
    return "\n".join(result) + "\n"
