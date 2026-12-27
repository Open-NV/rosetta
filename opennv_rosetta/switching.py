"""Deterministic normalization of trunk lists in complete configuration fragments."""

import re
from itertools import groupby

from .model import ConfigError

VLAN_UNIVERSE = frozenset(range(1, 4095))
SWITCHES = frozenset(("ios", "iosxe", "nxos", "eos"))


def expand(expression):
    if expression == "all":
        return VLAN_UNIVERSE
    if expression == "none":
        return frozenset()
    if not isinstance(expression, str) or len(expression) > 20480:
        raise ConfigError("Invalid trunk VLAN expression")
    values = set()
    for part in expression.split(","):
        if not (m := re.fullmatch(r"([1-9][0-9]{0,3})(?:-([1-9][0-9]{0,3}))?", part)):
            raise ConfigError("Invalid trunk VLAN interval")
        low, high = int(m[1]), int(m[2] or m[1])
        if not 1 <= low <= high <= 4094:
            raise ConfigError("Trunk VLAN outside valid range")
        block = range(low, high + 1)
        if not values.isdisjoint(block):
            raise ConfigError("Overlapping VLAN intervals")
        values.update(block)
    return frozenset(values)


def compact(values):
    if not values:
        return "none"
    if values == VLAN_UNIVERSE:
        return "all"
    ranges = []
    for _, run in groupby(enumerate(sorted(values)), lambda pair: pair[1] - pair[0]):
        members = [value for _, value in run]
        ranges.append(str(members[0]) if len(members) == 1 else f"{members[0]}-{members[-1]}")
    return ",".join(ranges)


def allowed_vlans(expression, previous=None):
    """Apply edits only after the source supplied its own explicit base list."""
    op, sep, operands = expression.partition(" ")
    if not sep:
        result = expand(expression)
    else:
        if op not in {"except", "remove", "add"} or operands in ("all", "none"):
            raise ConfigError("Invalid trunk VLAN modifier")
        changes = expand(operands)
        if op == "except":
            result = VLAN_UNIVERSE - changes
        else:
            if previous is None:
                raise ConfigError("Relative trunk edit without a known base")
            base = expand(previous)
            return compact(base | changes if op == "add" else base - changes)
    canonical = compact(result)
    if previous is not None and previous != canonical:
        raise ConfigError("Conflicting absolute trunk VLAN lists")
    return canonical


def trunk_commands(expression):
    """Keep long allow lists below the native command-line length."""
    parts = expression.split(",")
    line = " switchport trunk allowed vlan "
    for i, interval in enumerate(parts):
        if len(line) + len(interval) > 180:
            yield line
            line = " switchport trunk allowed vlan add "
        elif i:
            line += ","
        line += interval
    yield line
