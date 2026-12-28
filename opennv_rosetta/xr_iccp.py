"""IOS XR Ethernet multichassis LACP group definitions.

Bundle bindings are modeled on the actual Bundle-Ether parent in xr_bundle.
Partial group configurations survive projection for closed-world diagnostics.
"""

from __future__ import annotations

import re
from ipaddress import IPv4Address

from .model import ConfigError
from .xr_bundle import canonical_mac
from .xr_interfaces import ETHERNET, normalize_name

PROFILES = {"iosxr"}
_GROUP = re.compile(r"redundancy iccp group ([1-9][0-9]{0,9})")
_NUMERIC = {
    "isolation-recovery-delay": ("isolation recovery-delay", 0, 65535),
    "system-priority": ("mlacp system priority", 1, 65535),
    "node": ("mlacp node", 0, 7),
}
_FIELDS = {"id", "member-neighbor", "backbone-interface", "system-mac", *_NUMERIC}


def require(condition):
    if not condition:
        raise ConfigError("Invalid or unsupported IOS XR ICCP group setting")


def neighbor(value):
    require(isinstance(value, str))
    try:
        address = IPv4Address(value)
    except ValueError:
        raise ConfigError("Expected an IPv4 ICCP peer router ID") from None
    require(
        str(address) == value
        and not (address.is_unspecified or address.is_multicast or address.is_reserved)
    )
    return value


class Projection:
    def __init__(self, platform):
        self.platform = platform
        self.groups = {}

    def consume(self, stmt):
        line = stmt.command
        if not stmt.parents:
            if not (m := _GROUP.fullmatch(line)):
                return False
            require(line not in self.groups)
            self.groups[line] = {"id": int(m[1])}
            return True
        if stmt.parents[0] not in self.groups:
            return False
        require(len(stmt.parents) == 1)
        row = self.groups[stmt.parents[0]]
        if m := re.fullmatch(r"backbone interface (.+)", line):
            row.setdefault("backbone-interface", []).append(normalize_name(m[1]))
            return True
        if m := re.fullmatch(r"member neighbor (\S+)", line):
            key, value = "member-neighbor", neighbor(m[1])
        elif m := re.fullmatch(r"mlacp system mac (\S+)", line):
            key, value = "system-mac", canonical_mac(m[1])
        else:
            for key, (prefix, _, _) in _NUMERIC.items():
                if m := re.fullmatch(prefix + r" (0|[1-9][0-9]{0,4})", line):
                    value = int(m[1])
                    break
            else:
                raise ConfigError("Unknown IOS XR ICCP group command")
        require(key not in row)
        row[key] = value
        return True

    def data(self):
        if self.groups:
            data = {"profile": self.platform, "iccp-group": list(self.groups.values())}
            validate(data)
            return data
        return None


def lines(data):
    require(isinstance(data, dict) and data.keys() == {"profile", "iccp-group"})
    require(data["profile"] == "iosxr")
    groups = data["iccp-group"]
    require(isinstance(groups, list) and groups)
    seen = set()
    for row in groups:
        require(isinstance(row, dict) and row.keys() <= _FIELDS and len(row) > 1)
        group = row.get("id")
        require(type(group) is int and 1 <= group <= 4294967295 and group not in seen)
        seen.add(group)
        yield f"redundancy iccp group {group}"
        if "member-neighbor" in row:
            yield f" member neighbor {neighbor(row['member-neighbor'])}"
        if "backbone-interface" in row:
            ports = row["backbone-interface"]
            require(isinstance(ports, list) and ports)
            names = set()
            for port in ports:
                require(
                    isinstance(port, str) and re.fullmatch(ETHERNET, port) and port not in names
                )
                names.add(port)
                yield f" backbone interface {port}"
        if "system-mac" in row:
            require(canonical_mac(row["system-mac"]) == row["system-mac"])
            yield f" mlacp system mac {row['system-mac']}"
        for key, (prefix, lo, hi) in _NUMERIC.items():
            if key in row:
                value = row[key]
                require(type(value) is int and lo <= value <= hi)
                yield f" {prefix} {value}"
        yield "!"


def render(profile, data):
    require(profile == "iosxr")
    return "".join(line + "\n" for line in lines(data))


def validate(data):
    list(lines(data))
