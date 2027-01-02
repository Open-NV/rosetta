"""Expand bounded Catalyst and EOS Ethernet interface ranges into shared interface rows."""

import re
from dataclasses import replace

from .model import ConfigError

# Cisco IOS XE documents these short forms for physical Ethernet interfaces.
# Expand them to the canonical names used by the shared interface model.
_CANONICAL = {
    "gigabitethernet": "GigabitEthernet",
    "gi": "GigabitEthernet",
    "tengigabitethernet": "TenGigabitEthernet",
    "te": "TenGigabitEthernet",
    "twentyfivegige": "TwentyFiveGigE",
    "twe": "TwentyFiveGigE",
    "fortygigabitethernet": "FortyGigabitEthernet",
    "fo": "FortyGigabitEthernet",
    "hundredgige": "HundredGigE",
    "hu": "HundredGigE",
}
_NAME = r"(?:GigabitEthernet|TenGigabitEthernet|TwentyFiveGigE|FortyGigabitEthernet|HundredGigE|Gi|Te|Twe|Fo|Hu)"
_INDEX = r"(?:0|[1-9][0-9]{0,3})"
_PORT = re.compile(
    rf"({_NAME}) *((?:{_INDEX}/){{1,3}})([1-9][0-9]{{0,3}})(?: +-[ ]*([1-9][0-9]{{0,3}}))?",
    re.I | re.ASCII,
)
_RANGE_HEADER = re.compile(r"(?ai)^interface range ")
_INTERFACE = re.compile(rf"(?ai)^interface +({_NAME}) *((?:[0-9]+/){{1,3}}[0-9]+)$")
# Restrict commands that can be duplicated. Never copy a routed address, an
# authentication stanza, a nested service instance or a session operation.
_CHILD = re.compile(
    r"(?:description .+|(?:no )?shutdown|channel-group [0-9]+ mode (?:active|passive|on)"
    r"|lacp (?:rate|timer) (?:fast|normal)|lacp port-priority [0-9]{1,5}"
    r"|switchport mode (?:access|trunk)|switchport access vlan [0-9]+"
    r"|switchport voice vlan (?:[1-9][0-9]{0,3}|name [A-Za-z0-9_.:-]{1,128}|dot1p|untagged|none)"
    r"|switchport trunk native vlan [0-9]+|switchport trunk allowed vlan [0-9,-]+)"
)
_MAX_SELECTION = 512
_MAX_EXPANDED = 65536


def ports(header):
    match = _RANGE_HEADER.match(header)
    if not match:
        raise ConfigError("Unsupported Ethernet range syntax")
    parts = re.split(" +, +", header[match.end() :])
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
            target = f"interface {_CANONICAL[m[1].casefold()]}{m[2]}{port}"
            if target in selected:
                raise ConfigError("Overlapping Ethernet ranges")
            selected[target] = None
    return tuple(selected)


def _interface_key(command):
    """Return an alias-independent key for a canonical or abbreviated port."""
    match = _INTERFACE.fullmatch(command)
    if not match:
        return command.casefold()
    numbers = "/".join((part.lstrip("0") or "0") for part in match[2].split("/"))
    return f"interface {_CANONICAL[match[1].casefold()]}{numbers}".casefold()


_EOS_RANGE = re.compile(r"interface ethernet ?([1-9][0-9]{0,3})-([1-9][0-9]{0,3})", re.I)
_EOS_SELECTION = re.compile(r"interface (?:ethernet|eth|et) ?[0-9].*[-,]", re.I)


def _eos_ports(header):
    match = _EOS_RANGE.fullmatch(header)
    if not match:
        raise ConfigError("Unsupported EOS Ethernet range")
    first, last = map(int, match.groups())
    if last <= first or last - first + 1 > _MAX_SELECTION:
        raise ConfigError("Invalid or excessive EOS Ethernet range")
    return tuple(f"interface Ethernet{i}" for i in range(first, last + 1))


# The classic IOS Instant Access guide uses a pair of VSS links. The
# second member omits the repeated media type, unlike a general port list.
_IA_LINK = r"[12]/(?:[1-9]|1[0-3])/[1-9][0-9]{0,2}"
_IA_PAIR = re.compile(
    rf"interface range TenGigabitEthernet ?({_IA_LINK}) *, +({_IA_LINK})",
    re.ASCII | re.I,
)


def expand(statements, *, eos=False, instant_access=False):
    def selected(command):
        if eos:
            return _EOS_SELECTION.match(command) is not None
        return _RANGE_HEADER.match(command) is not None

    if not any(selected(s.command) for s in statements):
        return statements
    named = {
        _interface_key(s.command)
        for s in statements
        if not s.parents and re.match(r"(?i)^interface +", s.command)
    }
    if eos:
        # Guard overlaps across both the spaced spelling and common aliases.
        named.update(
            f"interface ethernet{int(match[1])}"
            for name in tuple(named)
            if (match := re.fullmatch(r"interface (?:ethernet|eth|et) ?([0-9]{1,6})", name))
        )
    result = []
    expanded = 0
    offset = 0
    while offset < len(statements):
        header = statements[offset]
        offset += 1
        if not selected(header.command):
            result.append(header)
            continue
        if header.parents:
            raise ConfigError("Invalid interface range context")
        pair = _IA_PAIR.fullmatch(header.command) if instant_access and not eos else None
        if pair:
            targets = tuple(f"interface TenGigabitEthernet{port}" for port in pair.groups())
        else:
            targets = _eos_ports(header.command) if eos else ports(header.command)
        children = []
        while offset < len(statements) and statements[offset].parents:
            entry = statements[offset]
            if entry.parents != (header.command,) or (
                not pair
                and not _CHILD.fullmatch(entry.command)
                and (
                    eos
                    or not re.fullmatch(
                        r"(?:no )?cdp enable|cdp filter-tlv-list [A-Za-z0-9_][A-Za-z0-9_.-]{0,63}",
                        entry.command,
                    )
                )
            ):
                raise ConfigError(f"Unsupported interface range child at line {entry.index}")
            children.append(entry)
            offset += 1
        if pair and (
            len(children) != 3
            or children[0].command != "switchport"
            or children[1].command != "switchport mode fex-fabric"
            or not re.fullmatch(r"channel-group [1-9][0-9]{0,2} mode on", children[2].command)
        ):
            raise ConfigError("Expected a complete static Instant Access fabric pair")
        expanded += (len(children) + 1) * len(targets)
        if not children or expanded > _MAX_EXPANDED:
            raise ConfigError("Empty or excessive interface range expansion")
        for target in targets:
            if _interface_key(target) in named:
                raise ConfigError("Ethernet range overlaps another interface block")
            named.add(_interface_key(target))
            result.append(replace(header, command=target))
            result.extend(replace(child, parents=(target,)) for child in children)
    return tuple(result)
