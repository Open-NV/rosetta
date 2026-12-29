"""Managed IOS XE transport detection and application measurement options."""

import re

from .model import ConfigError

SECTIONS = {
    "app-route": {"multiplier": (1, 6), "poll-interval": (1, 0xFFFFFFFF)},
    "enhanced-app-route": {
        "enable": None,
        "pfr-poll-interval": (10000, 0xFFFFFFFF),
        "pfr-multiplier": (1, 0xFFFFFFFF),
        "ignore-local-loss": None,
    },
    "sla-dampening": {"enable": None, "multiplier": (1, 0xFFFFFFFF)},
}
COLOR = {"hello-interval": (100, 310000), "multiplier": (1, 60), "pmtu-discovery": None}


def _put(group, name, value):
    if name in group:
        raise ConfigError("Repeated SD-WAN BFD setting")
    group[name] = value


def _option(group, fields, command):
    key, _, raw = command.partition(" ")
    if key not in fields:
        return False
    bounds = fields[key]
    if bounds is None:
        if command != key:
            return False
        value = True
    else:
        if not re.fullmatch(r"[1-9][0-9]{0,9}", raw):
            return False
        value = int(raw)
        if not bounds[0] <= value <= bounds[1]:
            raise ConfigError("SD-WAN BFD timer or multiplier outside supported range")
    _put(group, key, value)
    return True


def _color(state, color, command):
    colors = state.setdefault("bfd-color", {})
    if not command:
        _put(colors, color, {"color": color})
        return True
    row = colors.setdefault(color, {"color": color})
    if command == "no pmtu-discovery":
        _put(row, "pmtu-discovery", False)
        return True
    return _option(row, COLOR, command)


def check_headers(statements):
    """An inline setting later in the file cannot fill an empty CLI section."""
    pending = None
    for stmt in statements:
        if pending and stmt.parents != pending:
            raise ConfigError("Empty managed BFD section")
        pending = None
        command = stmt.command
        if (not stmt.parents and (command == "bfd" or re.fullmatch(r"bfd color \S+", command))) or (
            stmt.parents == ("bfd",)
            and (command in SECTIONS or re.fullmatch(r"color \S+", command))
        ):
            pending = (*stmt.parents, command)
    if pending:
        raise ConfigError("Empty managed BFD section")


def parse_statement(state, stmt):
    """Check parents before combining a nested form with its inline equivalent."""
    parents, line = stmt.parents, stmt.command
    if not parents and line == "bfd":
        _put(state, "bfd-root", True)
        return True
    if not parents and line == "no bfd enhanced-app-route enable":
        _put(state.setdefault("bfd-enhanced-app-route", {}), "enable", False)
        return True
    if parents and parents[0] == "bfd":
        if len(parents) == 1:
            path = line
        elif len(parents) == 2 and (
            parents[1] in SECTIONS or re.fullmatch(r"color \S+", parents[1])
        ):
            path = parents[1] + " " + line
        else:
            return False
    elif len(parents) == 1 and re.fullmatch(r"bfd color \S+", parents[0]):
        path = parents[0][4:] + " " + line
    elif not parents and line.startswith("bfd "):
        path = line[4:]
    else:
        return False
    if match := re.fullmatch(r"color (\S+)(?: (.+))?", path):
        return _color(state, match[1], match[2])
    section, _, command = path.partition(" ")
    if section not in SECTIONS:
        return False
    key = "bfd-" + section
    if not command:
        if parents != ("bfd",):
            return False
        _put(state, key, {})
        return True
    group = state.setdefault(key, {})
    return _option(group, SECTIONS[section], command)


def validate(state):
    for section in SECTIONS:
        if state.get("bfd-" + section) == {}:
            raise ConfigError("Empty SD-WAN application measurement section")
    enhanced = state.get("bfd-enhanced-app-route", {})
    if enhanced.get("enable") is False and len(enhanced) > 1:
        raise ConfigError("Disabled enhanced app-route has enable-dependent options")


def lines(wan):
    for section, fields in SECTIONS.items():
        group = wan.get("bfd-" + section, {})
        for key, bounds in fields.items():
            if key in group:
                value = group[key]
                prefix = "no " if value is False else ""
                suffix = "" if bounds is None else f" {value}"
                yield f"{prefix}bfd {section} {key}{suffix}"
