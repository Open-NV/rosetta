"""Cisco IOS and IOS XE physical Ethernet carrier-delay configuration."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"ios", "iosxe"}
_KINDS = (
    "FastEthernet",
    "GigabitEthernet",
    "TenGigabitEthernet",
    "TwentyFiveGigE",
    "FortyGigabitEthernet",
    "HundredGigE",
    "TwoHundredGigE",
    "FourHundredGigE",
    "Ethernet",
)
_KIND = "|".join(sorted(_KINDS, key=len, reverse=True))
_IFACE = re.compile(rf"(?i:({_KIND})) ?([0-9]+(?:/[0-9]+)*)", re.ASCII)
_HEADER = re.compile(r"(?i:interface) (.+)", re.ASCII)
_COMMAND = re.compile(r"carrier-delay(?: (.*))?", re.ASCII)


def _require(ok, message="Invalid or unsupported Cisco carrier-delay configuration"):
    if not ok:
        raise ConfigError(message)


def _interface(value):
    if not isinstance(value, str):
        return None
    match = _IFACE.fullmatch(value)
    if not match:
        return None
    return match[1] + match[2]


def _timer(direction, unit, value):
    _require(direction in {"both", "up", "down"})
    _require(unit in {"seconds", "milliseconds"})
    limit = 60 if unit == "seconds" else 1000
    _require(type(value) is int and 0 <= value <= limit)
    return {"direction": direction, "unit": unit, "value": value}


class Projection:
    def __init__(self, profile):
        _require(profile in PROFILES, "Cisco carrier-delay supports IOS and IOS XE")
        self.profile = profile
        self.interfaces = {}

    def consume(self, stmt):
        parents, command = stmt.parents, stmt.command
        if len(parents) != 1:
            return False
        header = _HEADER.fullmatch(parents[0])
        if not header:
            return False
        name = _interface(header[1])
        if name is None:
            return False
        if not command.startswith("carrier-delay"):
            return False
        match = _COMMAND.fullmatch(command)
        _require(match is not None, "Malformed Cisco carrier-delay command")
        args = (match[1] or "").split()
        direction = "both"
        if args and args[0] in {"up", "down"}:
            _require(self.profile == "iosxe", "Asymmetric carrier-delay requires IOS XE")
            direction, args = args[0], args[1:]
        _require(len(args) in (1, 2), "Malformed Cisco carrier-delay command")
        if len(args) == 1:
            unit, raw = "seconds", args[0]
        else:
            _require(args[0] == "msec", "Malformed Cisco carrier-delay unit")
            unit, raw = "milliseconds", args[1]
        _require(re.fullmatch(r"0|[1-9][0-9]{0,3}", raw), "Malformed carrier-delay value")
        timer = _timer(direction, unit, int(raw))
        row = self.interfaces.setdefault(name, [])
        _require(
            all(existing["direction"] != direction for existing in row),
            "Duplicate Cisco carrier-delay direction",
        )
        _require(
            not row or (direction != "both" and row[0]["direction"] != "both"),
            "Conventional and asymmetric carrier-delay cannot be combined",
        )
        row.append(timer)
        return True

    def data(self):
        if not self.interfaces:
            return None
        result = {
            "profile": self.profile,
            "interface": [
                {"name": name, "timer": sorted(timers, key=lambda item: item["direction"])}
                for name, timers in sorted(self.interfaces.items())
            ],
        }
        validate(result)
        return result


def validate(data):
    _require(
        isinstance(data, dict)
        and set(data) == {"profile", "interface"}
        and data["profile"] in PROFILES
        and isinstance(data["interface"], list)
        and data["interface"],
    )
    names = set()
    for row in data["interface"]:
        _require(isinstance(row, dict) and set(row) == {"name", "timer"})
        name = _interface(row["name"])
        _require(
            name and name == row["name"] and name.casefold() not in names,
            "Duplicate or invalid interface",
        )
        names.add(name.casefold())
        _require(isinstance(row["timer"], list) and row["timer"])
        directions = set()
        for timer in row["timer"]:
            _require(isinstance(timer, dict) and set(timer) == {"direction", "unit", "value"})
            _timer(timer["direction"], timer["unit"], timer["value"])
            direction = timer["direction"]
            _require(direction not in directions, "Duplicate carrier-delay direction")
            directions.add(direction)
            _require(direction == "both" or data["profile"] == "iosxe")
        _require(
            "both" not in directions or directions == {"both"},
            "Conventional and asymmetric carrier-delay cannot be combined",
        )


def validate_device(data, device):
    validate(data)
    available = {}
    rows = device.get("interfaces", {}).get("interface", [])
    _require(isinstance(rows, list), "Invalid declared interface inventory")
    for row in rows:
        _require(isinstance(row, dict) and isinstance(row.get("name"), str))
        name = _interface(row["name"])
        if name:
            key = name.casefold()
            _require(key not in available, "Ambiguous declared Ethernet interface")
            available[key] = name
    for row in data["interface"]:
        _require(
            available.get(row["name"].casefold()) == row["name"],
            "Carrier-delay interface is not declared",
        )


def interface_commands(profile, data):
    validate(data)
    _require(profile == data["profile"], "Carrier-delay profile mismatch")
    result = {}
    for row in data["interface"]:
        commands = []
        for timer in row["timer"]:
            prefix = "carrier-delay"
            if timer["direction"] != "both":
                prefix += " " + timer["direction"]
            value = str(timer["value"])
            if timer["unit"] == "milliseconds":
                value = "msec " + value
            commands.append(prefix + " " + value)
        result[row["name"]] = commands
    return result


def render_definitions(profile, data):
    # The shared renderer emits each setting inside its existing interface.
    validate(data)
    _require(profile == data["profile"], "Carrier-delay profile mismatch")
    return ""


def render(profile, data):
    if data is None:
        return ""
    commands = interface_commands(profile, data)
    return "".join(
        f"interface {name}\n" + "".join(f" {command}\n" for command in lines)
        for name, lines in commands.items()
    )
