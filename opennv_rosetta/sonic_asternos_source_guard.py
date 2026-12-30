"""Offline AsterNOS Enterprise v6 DAI/IPSG configuration examples.

This distribution-scoped adapter accepts only documented VLAN and Ethernet
configuration contexts. It does not model community SONiC CONFIG_DB or prove
support on a particular AsterNOS image/SKU.
"""

from __future__ import annotations

import json
import re
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from .model import ConfigError

ROOT = "opennv-sonic-asternos-source-guard:source-guard"
PROFILE = "asternos-enterprise-v6"
_HEADER = re.compile(r"(?:vlan ([1-9][0-9]{0,3})|interface ethernet ([1-9][0-9]{0,3}))\Z")
_DAI_TRUST = re.compile(r"arp anti-attack-check trust interface ethernet ([1-9][0-9]{0,3})\Z")
_IPV4_TRUST = re.compile(r"ipv4-source-check trust interface ethernet ([1-9][0-9]{0,3})\Z")
_IPV6_TRUST = re.compile(r"ipv6-source-check trust interface ethernet ([1-9][0-9]{0,3})\Z")
_MODES = {"enabled", "trusted"}


def _require(ok: bool) -> None:
    if not ok:
        raise ConfigError("Invalid AsterNOS v6 source-guard configuration")


def _port(value: object) -> str:
    _require(isinstance(value, str) and re.fullmatch(r"Ethernet[1-9][0-9]{0,3}", value) is not None)
    return value


@lru_cache(maxsize=1)
def _schema() -> DataModel:
    folder = Path(__file__).with_name("yang")
    return DataModel.from_file(str(folder / "asternos-source-guard-library.json"), [str(folder)])


def _id(value: object) -> int:
    _require(type(value) is int and 1 <= value <= 4094)
    return value


def validate(candidate: object) -> dict:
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
        raise ConfigError("Invalid AsterNOS v6 source-guard YANG data") from None
    data = candidate[ROOT]
    _require(isinstance(data, dict) and set(data) == {"profile", "vlan", "interface"})
    _require(data["profile"] == PROFILE)
    _require(isinstance(data["vlan"], list) and isinstance(data["interface"], list))
    _require(bool(data["vlan"] or data["interface"]))

    vlans = []
    seen_vlans: set[int] = set()
    vlan_fields = {
        "id",
        "dai",
        "dai-trusted-interfaces",
        "ipsgv4",
        "ipsgv4-trusted-interfaces",
        "ipsgv6",
        "ipsgv6-trusted-interfaces",
    }
    for row in data["vlan"]:
        _require(isinstance(row, dict) and set(row) <= vlan_fields and "id" in row)
        vid = _id(row["id"])
        _require(vid not in seen_vlans)
        seen_vlans.add(vid)
        checked = {"id": vid}
        for field in ("dai", "ipsgv4", "ipsgv6"):
            if field in row:
                _require(row[field] == "enabled")
                checked[field] = row[field]
        for field in (
            "dai-trusted-interfaces",
            "ipsgv4-trusted-interfaces",
            "ipsgv6-trusted-interfaces",
        ):
            if field in row:
                ports = row[field]
                _require(isinstance(ports, list) and bool(ports))
                checked_ports = [_port(port) for port in ports]
                _require(len(checked_ports) == len(set(checked_ports)))
                checked[field] = checked_ports
        _require(len(checked) > 1)
        vlans.append(checked)

    interfaces = []
    seen_interfaces: set[str] = set()
    for row in data["interface"]:
        _require(isinstance(row, dict) and set(row) <= {"name", "dai", "ipsgv4", "ipsgv6"})
        _require("name" in row)
        name = _port(row["name"])
        _require(name not in seen_interfaces)
        seen_interfaces.add(name)
        checked = {"name": name}
        for field in ("dai", "ipsgv4", "ipsgv6"):
            if field in row:
                _require(isinstance(row[field], str) and row[field] in _MODES)
                checked[field] = row[field]
        _require(len(checked) > 1)
        interfaces.append(checked)

    checked = {ROOT: {"profile": PROFILE, "vlan": vlans, "interface": interfaces}}
    _require(checked == candidate)
    return checked


def parse(text: str) -> dict:
    """Parse a strict subset of the AsterNOS Enterprise v6 CLI reference."""
    _require(isinstance(text, str) and text.isascii() and 0 < len(text) <= 65536)
    text = text.replace("\r\n", "\n")
    _require("\r" not in text and not re.search(r"[^\x0a\x20-\x7e]", text))
    lines = text.splitlines()
    _require(len(lines) <= 4096 and all(len(line) <= 4096 for line in lines))
    vlans: list[dict] = []
    interfaces: list[dict] = []
    current: dict | None = None
    scope: str | None = None
    for line in lines:
        if line == "":
            continue
        header = _HEADER.fullmatch(line)
        if header:
            if header[1] is not None:
                current = {"id": int(header[1])}
                vlans.append(current)
                scope = "vlan"
            else:
                current = {"name": "Ethernet" + header[2]}
                interfaces.append(current)
                scope = "interface"
            continue
        _require(current is not None and line.startswith(" "))
        command = line[1:]
        if command == "arp anti-attack-check enable":
            _require("dai" not in current)
            current["dai"] = "enabled"
        elif command == "ipv4-source-check enable":
            _require("ipsgv4" not in current)
            current["ipsgv4"] = "enabled"
        elif command == "ipv6-source-check enable":
            _require("ipsgv6" not in current)
            current["ipsgv6"] = "enabled"
        elif match := _DAI_TRUST.fullmatch(command):
            _require(scope == "vlan")
            current.setdefault("dai-trusted-interfaces", []).append("Ethernet" + match[1])
        elif match := _IPV4_TRUST.fullmatch(command):
            _require(scope == "vlan")
            current.setdefault("ipsgv4-trusted-interfaces", []).append("Ethernet" + match[1])
        elif match := _IPV6_TRUST.fullmatch(command):
            _require(scope == "vlan")
            current.setdefault("ipsgv6-trusted-interfaces", []).append("Ethernet" + match[1])
        elif command == "ipv4-source-check trusted":
            _require(scope == "interface" and "ipsgv4" not in current)
            current["ipsgv4"] = "trusted"
        elif command == "ipv6-source-check trusted":
            _require(scope == "interface" and "ipsgv6" not in current)
            current["ipsgv6"] = "trusted"
        elif command == "arp anti-attack-check trusted":
            _require(scope == "interface" and "dai" not in current)
            current["dai"] = "trusted"
        else:
            raise ConfigError("Invalid AsterNOS v6 source-guard configuration")
    return validate({ROOT: {"profile": PROFILE, "vlan": vlans, "interface": interfaces}})


def render(candidate: object) -> str:
    """Render canonical documented v6 command blocks."""
    checked = validate(candidate)[ROOT]
    result: list[str] = []
    for row in checked["vlan"]:
        result.append(f"vlan {row['id']}")
        if row.get("dai") == "enabled":
            result.append(" arp anti-attack-check enable")
        for port in row.get("dai-trusted-interfaces", []):
            result.append(
                f" arp anti-attack-check trust interface ethernet {port.removeprefix('Ethernet')}"
            )
        for field, command in (("ipsgv4", "ipv4-source-check"), ("ipsgv6", "ipv6-source-check")):
            if row.get(field) == "enabled":
                result.append(f" {command} enable")
        for field, command in (
            ("ipsgv4-trusted-interfaces", "ipv4-source-check"),
            ("ipsgv6-trusted-interfaces", "ipv6-source-check"),
        ):
            for port in row.get(field, []):
                result.append(
                    f" {command} trust interface ethernet {port.removeprefix('Ethernet')}"
                )
    for row in checked["interface"]:
        result.append(f"interface ethernet {row['name'].removeprefix('Ethernet')}")
        for field, command in (
            ("dai", "arp anti-attack-check"),
            ("ipsgv4", "ipv4-source-check"),
            ("ipsgv6", "ipv6-source-check"),
        ):
            if field in row:
                result.append(f" {command} {'enable' if row[field] == 'enabled' else 'trusted'}")
    return "\n".join(result) + "\n"
