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


def validate_tunnel(name, cfg):
    """Validate QinQ switchports, selective mappings and conflicting L3 roles."""
    mode = cfg.get("mode")
    if mode != "dot1q-tunnel" and not cfg.keys() & {
        "vlan-mapping",
        "eos-priority-tag-transmit",
        "eos-dot1q-ethertype",
    }:
        return
    if not re.fullmatch(
        r"(?:[A-Za-z]*Ethernet|[A-Za-z]+GigE|port-channel)\d+(?:/\d+){0,3}", name, re.I
    ):
        raise ConfigError("QinQ requires a physical Ethernet or port-channel interface")
    l3_attributes = {
        "address",
        "vrf",
        "ospfv2",
        "ospfv3",
        "eigrp",
        "isis",
        "nat44-role",
        "eos-static-nat",
        "ip-helper-address",
    }
    if cfg.get("routed") is True or cfg.keys() & l3_attributes:
        raise ConfigError("QinQ switchport cannot also have a routed Layer 3 role")
    if mode == "dot1q-tunnel" and cfg.keys() & {"trunk-allowed", "native-vlan"}:
        raise ConfigError("A tunnel port cannot have trunk attributes")
    if "eos-priority-tag-transmit" in cfg and mode != "dot1q-tunnel":
        raise ConfigError("EOS priority tagging requires a tunnel port")
    if "eos-dot1q-ethertype" in cfg:
        if cfg.get("routed") is True or not 0x600 <= int(cfg["eos-dot1q-ethertype"], 16) <= 0xFFFF:
            raise ConfigError("EOS TPID requires an Ethernet switchport and Ethernet II type")
    if "vlan-mapping" not in cfg:
        return
    if mode not in {"trunk", "dot1q-tunnel"} or not cfg["vlan-mapping"]:
        raise ConfigError("Expected selective QinQ under a tunnel or trunk port")
    if mode == "trunk" and "access-vlan" in cfg:
        raise ConfigError("A selective trunk mapping cannot also set an access VLAN")
    seen = set()
    outer = set()
    for mapping in cfg["vlan-mapping"]:
        first = mapping["customer-vlan"]
        last = mapping.get("customer-end", first)
        if "customer-end" in mapping and last <= first:
            raise ConfigError("Non-increasing customer VLAN interval")
        customers = range(first, last + 1)
        if not seen.isdisjoint(customers):
            raise ConfigError("Overlapping customer VLAN mappings")
        seen.update(customers)
        outer.add(mapping["service-vlan"])
        if "native-vlan" in cfg and first <= cfg["native-vlan"] <= last:
            raise ConfigError("Customer VLAN mapping overlaps the trunk native VLAN")
    if mode == "dot1q-tunnel" and (
        len(outer) > 1 or ("access-vlan" in cfg and cfg["access-vlan"] not in outer)
    ):
        raise ConfigError("A tunnel port uses one matching provider VLAN")
    if "trunk-allowed" in cfg and not outer <= expand(cfg["trunk-allowed"]):
        raise ConfigError("Provider VLAN is excluded by the trunk allow list")
    if "native-vlan" in cfg and cfg["native-vlan"] in outer:
        raise ConfigError("A provider VLAN mapping cannot use the trunk native VLAN")
