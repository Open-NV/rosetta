"""Outbound CDP filters on classic IOS and autonomous IOS XE."""

import re

from .ethernet import CATALYST
from .model import ROOT, ConfigError, validate

PROFILES = {"ios", "iosxe"}
LISTS = "cdp-tlv-list"
BINDING = "cdp-filter-tlv-list"
HEADER = "cdp tlv-list "
APPLY = "cdp filter-tlv-list "


def bind(config, line):
    if not line.startswith(APPLY):
        return False
    if BINDING in config:
        raise ConfigError("Only one CDP filter can be bound at each scope")
    config[BINDING] = line[len(APPLY) :]
    return True


def consume(profile, system, statement):
    if profile not in PROFILES:
        return False
    command = statement.command
    if not statement.parents:
        if command.startswith(HEADER):
            name = command[len(HEADER) :]
            rows = system.setdefault(LISTS, [])
            if any(row["name"] == name for row in rows):
                raise ConfigError("Repeated CDP list definition")
            rows.append({"name": name, "blocked-tlv": []})
            return True
        return bind(system, command)
    if statement.parents[0].startswith(HEADER):
        if len(statement.parents) != 1:
            raise ConfigError("Nested command in CDP list")
        row = system[LISTS][-1]
        if statement.parents[0] != HEADER + row["name"]:
            raise ConfigError("CDP list context changed")
        if command in row["blocked-tlv"]:
            raise ConfigError("Repeated CDP list member")
        row["blocked-tlv"].append(command)
        return True
    return False


def global_lines(system):
    for row in system.get(LISTS, []):
        yield HEADER + row["name"]
        for member in row["blocked-tlv"]:
            yield " " + member
        yield "!"
    if BINDING in system:
        yield APPLY + system[BINDING]


def selected_filter(candidate, port):
    """Return the configured outgoing list on a declared port, independent of CDP activation."""
    device = validate(candidate)[ROOT]
    system = device.get("system", {}).get("config", {})
    for row in device.get("interfaces", {}).get("interface", []):
        if row["name"] == port and re.fullmatch(CATALYST, port):
            config = row["config"]
            name = config.get(BINDING, system.get(BINDING))
            if name is None:
                return None
            selected = next(item for item in system[LISTS] if item["name"] == name)
            return {
                "scope": "interface" if BINDING in config else "global",
                "name": name,
                "blocked-tlv": list(selected["blocked-tlv"]),
            }
    raise ConfigError("Expected a declared physical Ethernet port")
