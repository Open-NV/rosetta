"""Strict VyOS bonding subset for LACP and active-backup interfaces."""

from __future__ import annotations

import re

from .model import ConfigError

MODES = {"802.3ad", "active-backup"}
HASH_POLICIES = {"layer2", "layer2+3", "layer3+4", "encap2+3", "encap3+4"}


def _member_name(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"(?:eth|lan)[0-9]+", value):
        raise ConfigError("Invalid VyOS bond member")
    return value


def consume(name: str, tail: tuple[str, ...] | list[str], config: dict) -> bool:
    """Consume one explicitly modeled bonding leaf; leave common interface leaves to parser."""
    if not re.fullmatch(r"bond[0-9]+", name):
        return False
    bond = config.setdefault("vyos-bonding", {})
    if len(tail) == 2 and tail[0] == "mode" and tail[1] in MODES:
        key, value = "mode", tail[1]
    elif len(tail) == 3 and tuple(tail[:2]) == ("member", "interface"):
        members = bond.setdefault("bond-member", [])
        row = {"interface": _member_name(tail[2])}
        if row in members:
            raise ConfigError("Duplicate VyOS bond member")
        members.append(row)
        return True
    elif len(tail) == 2 and tail[0] == "min-links":
        key, value = "min-links", _unsigned(tail[1], 16)
    elif len(tail) == 2 and tail[0] == "lacp-rate" and tail[1] in {"slow", "fast"}:
        key, value = "lacp-rate", tail[1]
    elif len(tail) == 2 and tail[0] == "hash-policy" and tail[1] in HASH_POLICIES:
        key, value = "hash-policy", tail[1]
    elif len(tail) == 2 and tail[0] == "primary":
        key, value = "primary", _member_name(tail[1])
    elif (
        len(tail) == 2
        and tail[0] == "system-mac"
        and re.fullmatch(r"[0-9a-fA-F]{2}(?::[0-9a-fA-F]{2}){5}", tail[1])
    ):
        key, value = "system-mac", tail[1].lower()
    else:
        return False
    if key in bond and bond[key] != value:
        raise ConfigError("Conflicting VyOS bonding setting")
    bond[key] = value
    return True


def _unsigned(value: str, maximum: int) -> int:
    if not isinstance(value, str) or not re.fullmatch(r"0|[1-9][0-9]?", value):
        raise ConfigError("Invalid VyOS bond numeric setting")
    result = int(value)
    if result > maximum:
        raise ConfigError("VyOS bond numeric setting out of range")
    return result


def validate_interfaces(rows: list[dict]) -> None:
    owners: dict[str, int] = {}
    member_names: set[str] = set()
    for index, row in enumerate(rows, 1):
        cfg = row["config"]
        bond = cfg.get("vyos-bonding")
        if bond is None:
            continue
        if row["name"] != cfg["name"] or not re.fullmatch(r"bond[0-9]+", row["name"]):
            raise ConfigError("VyOS bonding configuration requires a bondN interface")
        mode = bond.get("mode")
        if mode not in MODES:
            raise ConfigError("VyOS bonding mode must be explicit")
        members = bond.get("bond-member", [])
        names = [entry["interface"] for entry in members]
        if not names or len(names) != len(set(names)):
            raise ConfigError("VyOS bonding requires distinct member interfaces")
        for member in names:
            _member_name(member)
            if member in owners:
                raise ConfigError("A VyOS interface cannot belong to multiple bonds")
            owners[member] = index
            member_names.add(member)
        lacp_only = {"min-links", "lacp-rate", "hash-policy", "system-mac"}
        if mode == "active-backup" and lacp_only.intersection(bond):
            raise ConfigError("LACP settings require 802.3ad mode")
        if mode == "802.3ad" and "primary" in bond:
            raise ConfigError("Primary member is supported only for active-backup")
        if "min-links" in bond:
            minimum = bond["min-links"]
            if type(minimum) is not int or not 0 <= minimum <= 16:
                raise ConfigError("Invalid VyOS min-links value")
        if "primary" in bond and bond["primary"] not in names:
            raise ConfigError("VyOS primary must name a bond member")
        if "hash-policy" in bond and bond["hash-policy"] not in HASH_POLICIES:
            raise ConfigError("Invalid VyOS bond hash policy")
        if "lacp-rate" in bond and bond["lacp-rate"] not in {"slow", "fast"}:
            raise ConfigError("Invalid VyOS LACP rate")
        if "system-mac" in bond and not re.fullmatch(
            r"[0-9a-f]{2}(?::[0-9a-f]{2}){5}", bond["system-mac"]
        ):
            raise ConfigError("Invalid VyOS bond system MAC")
    for row in rows:
        if row["name"] in member_names:
            config = row["config"]
            if config.get("address") or config.get("vrf") or config.get("vyos-bonding"):
                raise ConfigError("Bond members cannot have parent-layer configuration")


def render(base: str, bond: dict) -> list[str]:
    """Render validated native bond-specific settings in stable order."""
    lines = [f"{base} mode {bond['mode']}"]
    if "hash-policy" in bond:
        lines.append(f"{base} hash-policy {bond['hash-policy']}")
    if "lacp-rate" in bond:
        lines.append(f"{base} lacp-rate {bond['lacp-rate']}")
    if "min-links" in bond:
        lines.append(f"{base} min-links {bond['min-links']}")
    if "primary" in bond:
        lines.append(f"{base} primary {bond['primary']}")
    if "system-mac" in bond:
        lines.append(f"{base} system-mac {bond['system-mac']}")
    for member in bond.get("bond-member", []):
        lines.append(f"{base} member interface {member['interface']}")
    return lines
