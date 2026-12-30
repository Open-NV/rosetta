"""Offline subset of AsterNOS Routing & Gateway RIP CLI examples.

The profile follows the vendor's unversioned Routing & Gateway command
references. It is intentionally separate from community SONiC CONFIG_DB and
does not assert a release, SKU, or device qualification.
"""

from __future__ import annotations

import re

from .model import ConfigError

ROOT = "opennv-sonic-asternos-rip:rip"
PROFILE = "asternos-routing-gateway"
PROFILES = {PROFILE}
_HEADER = re.compile(r"router (rip|ripng)\Z")
_ETHERNET = re.compile(r"Ethernet([1-9]|1[0-6])\Z")


def _require(ok: bool) -> None:
    if not ok:
        raise ConfigError("Invalid AsterNOS RIP configuration")


def _profile(value: object) -> str:
    _require(isinstance(value, str) and value in PROFILES)
    return value


def _interface(value: object) -> str:
    _require(isinstance(value, str) and _ETHERNET.fullmatch(value) is not None)
    return value


def _timers(value: object) -> dict:
    _require(isinstance(value, dict) and set(value) == {"update", "timeout", "garbage"})
    result = {}
    for key in ("update", "timeout", "garbage"):
        item = value[key]
        _require(type(item) is int and 5 <= item <= 2147483647)
        result[key] = item
    return result


def _process(value: object, family: str) -> dict:
    _require(isinstance(value, dict))
    allowed = {"network-interface", "passive-interface", "timers", "prefix-filter"}
    if family == "rip":
        allowed.add("version")
    _require(set(value) <= allowed and "network-interface" in value)
    networks = value["network-interface"]
    _require(isinstance(networks, list) and bool(networks))
    checked_networks = [_interface(item) for item in networks]
    _require(len(set(checked_networks)) == len(checked_networks))
    result = {"network-interface": checked_networks}
    if "passive-interface" in value:
        passive = value["passive-interface"]
        _require(isinstance(passive, list) and bool(passive))
        checked_passive = [_interface(item) for item in passive]
        _require(len(set(checked_passive)) == len(checked_passive))
        _require(set(checked_passive) <= set(checked_networks))
        result["passive-interface"] = checked_passive
    if "version" in value:
        _require(family == "rip" and type(value["version"]) is int and value["version"] in (1, 2))
        result["version"] = value["version"]
    if "prefix-filter" in value:
        bindings = value["prefix-filter"]
        _require(isinstance(bindings, list) and 0 < len(bindings) <= 32)
        seen = set()
        result["prefix-filter"] = []
        for binding in bindings:
            _require(
                isinstance(binding, dict) and set(binding) == {"interface", "direction", "name"}
            )
            interface = _interface(binding["interface"])
            direction = binding["direction"]
            name = binding["name"]
            _require(interface in checked_networks and direction in ("in", "out"))
            _require((interface, direction) not in seen)
            _require(isinstance(name, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,62}", name))
            seen.add((interface, direction))
            result["prefix-filter"].append(dict(binding))
    if "timers" in value:
        result["timers"] = _timers(value["timers"])
    return result


def validate(candidate: object) -> dict:
    """Validate the closed AsterNOS Routing & Gateway representation."""
    _require(isinstance(candidate, dict) and set(candidate) == {ROOT})
    data = candidate[ROOT]
    _require(isinstance(data, dict) and set(data) <= {"profile", "ripv4", "ripng"})
    _require("profile" in data and ("ripv4" in data or "ripng" in data))
    profile = _profile(data["profile"])
    result = {"profile": profile}
    for family, key in (("rip", "ripv4"), ("ripng", "ripng")):
        if key in data:
            result[key] = _process(data[key], family)
    checked = {ROOT: result}
    _require(checked == candidate)
    return checked


def parse(text: str, profile: str) -> dict:
    """Parse documented Ethernet selector, passive, version, and timer forms."""
    profile = _profile(profile)
    _require(isinstance(text, str) and text.isascii() and 0 < len(text) <= 65536)
    text = text.replace("\r\n", "\n")
    _require("\r" not in text and not re.search(r"[^\x0a\x20-\x7e]", text))
    lines = text.splitlines()
    processes = {}
    current = None
    for index, line in enumerate(lines):
        if line == "":
            _require(index == len(lines) - 1)
            continue
        header = _HEADER.fullmatch(line)
        if header:
            current = header[1]
            key = "ripv4" if current == "rip" else "ripng"
            _require(key not in processes)
            processes[key] = {"network-interface": []}
            continue
        _require(current is not None and line.startswith(" ") and not line.startswith("  "))
        command = line[1:]
        process = processes["ripv4" if current == "rip" else "ripng"]
        _require(isinstance(process, dict))
        match = re.fullmatch(r"network ethernet ([1-9]|1[0-6])", command)
        if match:
            process["network-interface"].append("Ethernet" + match[1])
            continue
        match = re.fullmatch(r"passive-interface ethernet ([1-9]|1[0-6])", command)
        if match:
            process.setdefault("passive-interface", []).append("Ethernet" + match[1])
            continue
        match = re.fullmatch(
            r"(ipv6 )?distribute-list prefix ([A-Za-z][A-Za-z0-9_-]{0,62}) (in|out) ethernet ([1-9]|1[0-6])",
            command,
        )
        if match:
            _require(bool(match[1]) == (current == "ripng"))
            process.setdefault("prefix-filter", []).append(
                {"interface": "Ethernet" + match[4], "direction": match[3], "name": match[2]}
            )
            continue
        if command in ("version 1", "version 2") and current == "rip":
            _require("version" not in process)
            process["version"] = int(command[-1])
            continue
        match = re.fullmatch(r"timers basic ([0-9]+) ([0-9]+) ([0-9]+)", command)
        if match:
            _require("timers" not in process)
            _require(all(len(match[group]) <= 10 for group in (1, 2, 3)))
            process["timers"] = {
                "update": int(match[1]),
                "timeout": int(match[2]),
                "garbage": int(match[3]),
            }
            continue
        raise ConfigError("Invalid AsterNOS RIP configuration")
    _require(bool(processes))
    return validate({ROOT: {"profile": profile, **processes}})


def render(candidate: object) -> str:
    """Render the documented subset in deterministic family and leaf order."""
    checked = validate(candidate)[ROOT]
    lines = []
    for family, key in (("rip", "ripv4"), ("ripng", "ripng")):
        if key not in checked:
            continue
        process = checked[key]
        lines.append(f"router {family}")
        for interface in process["network-interface"]:
            lines.append(f" network ethernet {interface.removeprefix('Ethernet')}")
        if "version" in process:
            lines.append(f" version {process['version']}")
        for binding in process.get("prefix-filter", []):
            keyword = "ipv6 " if family == "ripng" else ""
            number = binding["interface"].removeprefix("Ethernet")
            lines.append(
                f" {keyword}distribute-list prefix {binding['name']} {binding['direction']} ethernet {number}"
            )
        for interface in process.get("passive-interface", []):
            lines.append(f" passive-interface ethernet {interface.removeprefix('Ethernet')}")
        if "timers" in process:
            timers = process["timers"]
            lines.append(
                f" timers basic {timers['update']} {timers['timeout']} {timers['garbage']}"
            )
    return "\n".join(lines) + "\n"
