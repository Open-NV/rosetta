"""Offline adapter for the documented AsterNOS Routing & Gateway RA Guard CLI.

This is scoped to the AsterNOS-VPP SONiC distribution and is distinct from
AsterNOS Enterprise v6 switching and community SONiC CONFIG_DB. It does not
model DHCPv6 guard, ND inspection, or binding lifecycle.
"""

from __future__ import annotations

import ipaddress
import json
import re
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from .model import ConfigError

ROOT = "opennv-sonic-asternos-raguard:raguard"
PROFILE = "asternos-routing-gateway-v6.1"
_HEADER = re.compile(r"(?:vlan ([1-9][0-9]{0,3})|interface ethernet ([1-9][0-9]{0,3}))\Z")
_MAC = re.compile(r"[0-9a-f]{2}(?::[0-9a-f]{2}){5}\Z")
_MAX_TEXT = 65536
_MAX_VLANS = 64
_MAX_INTERFACES = 128
_MAX_LIST_ITEMS = 64


def _require(ok: bool) -> None:
    if not ok:
        raise ConfigError("Invalid AsterNOS Routing & Gateway RA Guard configuration")


@lru_cache(maxsize=1)
def _schema() -> DataModel:
    folder = Path(__file__).with_name("yang")
    return DataModel.from_file(str(folder / "asternos-raguard-library.json"), [str(folder)])


def _ipv6_address(value: object) -> str:
    _require(isinstance(value, str))
    try:
        address = ipaddress.IPv6Address(value)
    except ValueError:
        raise ConfigError("Invalid AsterNOS RA Guard IPv6 address") from None
    _require(str(address) == value.lower())
    return str(address)


def _ipv6_prefix(value: object) -> str:
    _require(isinstance(value, str))
    try:
        prefix = ipaddress.IPv6Network(value, strict=False)
    except ValueError:
        raise ConfigError("Invalid AsterNOS RA Guard IPv6 prefix") from None
    _require(str(prefix) == value.lower())
    return str(prefix)


def _list(value: object, item_check) -> list[str]:
    _require(isinstance(value, list) and 1 <= len(value) <= _MAX_LIST_ITEMS)
    result = [item_check(item) for item in value]
    _require(len(result) == len(set(result)))
    return result


def validate(candidate: object) -> dict:
    """Validate typed AsterNOS Routing & Gateway RA Guard configuration."""
    _require(isinstance(candidate, dict) and set(candidate) == {ROOT})
    try:
        node = _schema().from_raw(deepcopy(candidate))
        node.validate(ctype=ContentType.config)
        checked = node.raw_value()
        _require(json.dumps(checked, sort_keys=True) == json.dumps(candidate, sort_keys=True))
    except (
        YangsonException,
        TypeError,
        AttributeError,
        ValueError,
        KeyError,
        IndexError,
        RecursionError,
    ):
        raise ConfigError("Invalid AsterNOS RA Guard YANG data") from None

    data = checked[ROOT]
    _require(data["profile"] == PROFILE)
    _require(isinstance(data.get("vlan", []), list) and isinstance(data.get("interface", []), list))
    vlans = data.get("vlan", [])
    interfaces = data.get("interface", [])
    _require(bool(vlans or interfaces))
    _require(("vlan" not in data or vlans) and ("interface" not in data or interfaces))
    _require(len(vlans) <= _MAX_VLANS and len(interfaces) <= _MAX_INTERFACES)

    seen_vlans: set[int] = set()
    for row in vlans:
        _require(isinstance(row, dict) and set(row) <= {"id", "policy"} and "id" in row)
        _require("policy" in row)
        _require(type(row["id"]) is int and 1 <= row["id"] <= 4094 and row["id"] not in seen_vlans)
        seen_vlans.add(row["id"])
        if "policy" in row:
            policy = row["policy"]
            _require(isinstance(policy, dict) and bool(policy))
            _require(
                set(policy)
                <= {
                    "src-ip",
                    "src-mac",
                    "hop-limit-high",
                    "hop-limit-low",
                    "managed-flag",
                    "other-flag",
                    "prefix",
                    "router-pref-max",
                }
            )
            if "src-ip" in policy:
                addresses = _list(policy["src-ip"], _ipv6_address)
                _require(all(_ipv6_address(addr) == addr for addr in addresses))
            if "src-mac" in policy:
                macs = _list(policy["src-mac"], lambda item: item)
                _require(all(isinstance(mac, str) and _MAC.fullmatch(mac) for mac in macs))
            if "prefix" in policy:
                prefixes = _list(policy["prefix"], _ipv6_prefix)
                _require(all(_ipv6_prefix(prefix) == prefix for prefix in prefixes))
            for field in ("hop-limit-high", "hop-limit-low"):
                if field in policy:
                    _require(type(policy[field]) is int and 0 <= policy[field] <= 255)
            for field in ("managed-flag", "other-flag"):
                if field in policy:
                    _require(policy[field] in ("on", "off"))
            if "router-pref-max" in policy:
                _require(policy["router-pref-max"] in ("low", "medium", "high"))

    seen_interfaces: set[str] = set()
    for row in interfaces:
        _require(isinstance(row, dict) and set(row) == {"name", "role"})
        name = row["name"]
        _require(isinstance(name, str) and re.fullmatch(r"Ethernet[1-9][0-9]{0,3}", name))
        _require(name not in seen_interfaces and row["role"] in ("user", "router", "hybrid"))
        seen_interfaces.add(name)
    return checked


def _parse_csv(value: str, checker) -> list[str]:
    parts = [part.strip() for part in value.split(",")]
    _require(all(parts))
    return _list(parts, checker)


def parse(text: str) -> dict:
    """Parse a strict subset of the AsterNOS Routing & Gateway RA Guard CLI."""
    _require(isinstance(text, str) and text.isascii() and 0 < len(text) <= _MAX_TEXT)
    text = text.replace("\r\n", "\n")
    _require("\r" not in text and not re.search(r"[^\x0a\x20-\x7e]", text))
    vlans: list[dict] = []
    interfaces: list[dict] = []
    current: dict | None = None
    scope: str | None = None
    seen_vlan_ids: set[int] = set()
    seen_interface_names: set[str] = set()
    for line in text.splitlines():
        if not line:
            continue
        header = _HEADER.fullmatch(line)
        if header:
            if header[1] is not None:
                vlan_id = int(header[1])
                _require(1 <= vlan_id <= 4094 and vlan_id not in seen_vlan_ids)
                seen_vlan_ids.add(vlan_id)
                current = {"id": vlan_id}
                vlans.append(current)
                scope = "vlan"
            else:
                name = "Ethernet" + header[2]
                _require(name not in seen_interface_names)
                seen_interface_names.add(name)
                current = {"name": name}
                interfaces.append(current)
                scope = "interface"
            continue
        _require(current is not None and line.startswith(" "))
        command = line[1:]
        if scope == "interface":
            match = re.fullmatch(r"raguard role (user|router|hybrid)", command)
            _require(match is not None and "role" not in current)
            current["role"] = match[1]
            continue

        policy = current.setdefault("policy", {})
        match = re.fullmatch(r"raguard policy src-ip (.+)", command)
        if match:
            _require("src-ip" not in policy)
            policy["src-ip"] = _parse_csv(match[1], _ipv6_address)
            continue
        match = re.fullmatch(r"raguard policy src-mac (.+)", command)
        if match:
            _require("src-mac" not in policy)
            macs = _parse_csv(match[1].lower(), lambda item: item)
            _require(all(_MAC.fullmatch(mac) for mac in macs))
            policy["src-mac"] = macs
            continue
        match = re.fullmatch(r"raguard policy (hop-limit-high|hop-limit-low) ([0-9]+)", command)
        if match:
            field = match[1]
            _require(field not in policy)
            value = int(match[2])
            _require(0 <= value <= 255)
            policy[field] = value
            continue
        match = re.fullmatch(r"raguard policy (managed-flag|other-flag) (on|off)", command)
        if match:
            _require(match[1] not in policy)
            policy[match[1]] = match[2]
            continue
        match = re.fullmatch(r"raguard policy prefix (.+)", command)
        if match:
            _require("prefix" not in policy)
            policy["prefix"] = _parse_csv(match[1], _ipv6_prefix)
            continue
        match = re.fullmatch(r"raguard policy router-pref-max (low|medium|high)", command)
        _require(match is not None and "router-pref-max" not in policy)
        policy["router-pref-max"] = match[1]

    # A VLAN header with no rule is not an effective policy and must not
    # silently become a drop-all hybrid policy.
    _require(all("policy" in row and row["policy"] for row in vlans))
    model = {"profile": PROFILE}
    if vlans:
        model["vlan"] = vlans
    if interfaces:
        model["interface"] = interfaces
    return validate({ROOT: model})


def render(candidate: object) -> str:
    """Render a typed model as canonical AsterNOS Routing & Gateway CLI."""
    data = validate(candidate)[ROOT]
    result: list[str] = []
    for row in data.get("vlan", []):
        result.append(f"vlan {row['id']}")
        policy = row["policy"]
        for field in ("src-ip", "src-mac"):
            if field in policy:
                result.append(f" raguard policy {field} {','.join(policy[field])}")
        for field in ("hop-limit-high", "hop-limit-low"):
            if field in policy:
                result.append(f" raguard policy {field} {policy[field]}")
        for field in ("managed-flag", "other-flag"):
            if field in policy:
                result.append(f" raguard policy {field} {policy[field]}")
        if "prefix" in policy:
            result.append(f" raguard policy prefix {','.join(policy['prefix'])}")
        if "router-pref-max" in policy:
            result.append(f" raguard policy router-pref-max {policy['router-pref-max']}")
    for row in data.get("interface", []):
        result.append(f"interface ethernet {row['name'].removeprefix('Ethernet')}")
        result.append(f" raguard role {row['role']}")
    return "\n".join(result) + "\n"
