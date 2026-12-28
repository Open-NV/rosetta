"""Expand bounded Catalyst Ethernet interface ranges into shared interface rows."""

import re
from dataclasses import replace

from .model import ConfigError

# Range notation is input syntax. Each explicit port retains its own native type.
_NAME = r"(?:GigabitEthernet|TenGigabitEthernet|TwentyFiveGigE|FortyGigabitEthernet|HundredGigE)"
_INDEX = r"(?:0|[1-9][0-9]{0,3})"
_PORT = re.compile(
    rf"({_NAME}) *((?:{_INDEX}/){{1,3}})([1-9][0-9]{{0,3}})(?: +-[ ]*([1-9][0-9]{{0,3}}))?"
)
_HEADER = "interface range "
# Restrict commands that can be duplicated. Never copy a routed address, an
# authentication stanza, a nested service instance or a session operation.
_CHILD = re.compile(
    r"(?:description .+|(?:no )?shutdown|channel-group [0-9]+ mode (?:active|passive|on)"
    r"|switchport mode (?:access|trunk)|switchport access vlan [0-9]+"
    r"|switchport trunk native vlan [0-9]+|switchport trunk allowed vlan [0-9,-]+)"
)
_MAX_SELECTION = 512
_MAX_EXPANDED = 65536


def ports(header):
    parts = re.split(" +, +", header[len(_HEADER) :])
    if len(parts) > 5:
        raise ConfigError("Too many interface ranges")
    selected = {}
    for part in parts:
        m = _PORT.fullmatch(part)
        if not m:
            raise ConfigError("Unsupported Ethernet range syntax")
        first, last = int(m[3]), int(m[4] or m[3])
        if (m[4] and last <= first) or last - first + 1 > _MAX_SELECTION - len(selected):
            raise ConfigError("Invalid or excessive Ethernet range")
        for port in range(first, last + 1):
            target = f"interface {m[1]}{m[2]}{port}"
            if target in selected:
                raise ConfigError("Overlapping Ethernet ranges")
            selected[target] = None
    return tuple(selected)


def expand(statements):
    if not any(s.command.startswith(_HEADER) for s in statements):
        return statements
    named = {
        s.command.casefold()
        for s in statements
        if not s.parents and s.command.startswith("interface ")
    }
    result = []
    expanded = 0
    offset = 0
    while offset < len(statements):
        header = statements[offset]
        offset += 1
        if not header.command.startswith(_HEADER):
            result.append(header)
            continue
        if header.parents:
            raise ConfigError("Invalid interface range context")
        targets = ports(header.command)
        children = []
        while offset < len(statements) and statements[offset].parents:
            entry = statements[offset]
            if entry.parents != (header.command,) or not _CHILD.fullmatch(entry.command):
                raise ConfigError(f"Unsupported interface range child at line {entry.index}")
            children.append(entry)
            offset += 1
        expanded += (len(children) + 1) * len(targets)
        if not children or expanded > _MAX_EXPANDED:
            raise ConfigError("Empty or excessive interface range expansion")
        for target in targets:
            if target.casefold() in named:
                raise ConfigError("Ethernet range overlaps another interface block")
            named.add(target.casefold())
            result.append(replace(header, command=target))
            result.extend(replace(child, parents=(target,)) for child in children)
    return tuple(result)
