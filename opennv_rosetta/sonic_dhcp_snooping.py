"""Offline, distribution-scoped enterprise SONiC DHCP snooping CLI."""

from __future__ import annotations

import json
import re
from copy import deepcopy
from functools import lru_cache
from ipaddress import ip_address
from pathlib import Path

from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from .model import ConfigError

ROOT = "opennv-sonic-dhcp-snooping:dhcp-snooping"
PROFILES = ("micas-4.4.0", "dell-enterprise")
_PREFIX = {"ip": "ip dhcp snooping", "ipv6": "ipv6 dhcp snooping"}
_MAC = re.compile(r"(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\Z")
_ETHERNET = r"Ethernet(0|[1-9][0-9]{0,3})"


def _require(ok: bool) -> None:
    if not ok:
        raise ConfigError("Invalid enterprise SONiC DHCP snooping configuration")


@lru_cache(maxsize=1)
def _schema() -> DataModel:
    folder = Path(__file__).with_name("yang")
    return DataModel.from_file(str(folder / "dhcp-snooping-library.json"), [str(folder)])


def _profile(value: object) -> str:
    _require(isinstance(value, str) and value in PROFILES)
    return value


def _canonical_address(value: object, family: str) -> str:
    _require(isinstance(value, str))
    _require("%" not in value)
    try:
        parsed = ip_address(value)
    except ValueError:
        raise ConfigError("Invalid DHCP snooping binding address") from None
    _require(parsed.version == (4 if family == "ip" else 6) and str(parsed) == value)
    return str(parsed)


def validate(candidate: object) -> dict:
    """Validate typed data and profile-specific relationships."""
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
        raise ConfigError("Invalid enterprise SONiC DHCP snooping YANG data") from None
    data = checked[ROOT]
    profile = _profile(data["profile"])
    families = data["family"]
    _require(bool(families))
    names = set()
    for row in families:
        family = row["name"]
        _require(family not in names)
        names.add(family)
        _require(row["enabled"] is True and bool(row["vlan"]))
        _require(
            profile == "micas-4.4.0" or "verify-mac-address" not in row and "binding" not in row
        )
        _require(row.get("verify-mac-address", False) is False)
        vlans = row["vlan"]
        _require(
            len(vlans) == len(set(vlans)) and all(type(v) is int and 1 <= v <= 4094 for v in vlans)
        )
        interfaces = row.get("trusted-interface", [])
        _require("trusted-interface" not in row or bool(interfaces))
        _require(len(interfaces) == len(set(interfaces)))
        if profile == "dell-enterprise":
            _require(all(name == "Eth 1/1" for name in interfaces) and len(vlans) == 1)
        else:
            _require(all(name != "Eth 1/1" for name in interfaces))
        bindings = row.get("binding", [])
        _require("binding" not in row or bool(bindings))
        seen = set()
        seen_addresses = set()
        seen_macs = set()
        for binding in bindings:
            address = _canonical_address(binding["address"], family)
            _require(
                not ip_address(address).is_multicast and not ip_address(address).is_unspecified
            )
            mac = binding["mac"].lower()
            _require(_MAC.fullmatch(binding["mac"]) is not None and binding["mac"] == mac)
            _require(int(mac[:2], 16) % 2 == 0 and mac != "00:00:00:00:00:00")
            _require(binding["vlan"] in vlans and 1 <= binding["vlan"] <= 4094)
            _require(binding["interface"] and re.fullmatch(_ETHERNET, binding["interface"]))
            identity = (address, mac, binding["vlan"], binding["interface"])
            _require(identity not in seen)
            address_identity = (address, binding["vlan"])
            mac_identity = (mac, binding["vlan"])
            _require(address_identity not in seen_addresses and mac_identity not in seen_macs)
            seen.add(identity)
            seen_addresses.add(address_identity)
            seen_macs.add(mac_identity)
    return checked


def parse(text: str, profile: str) -> dict:
    """Parse only the documented Micas 4.4.0 and fixture-backed Dell subset."""
    profile = _profile(profile)
    _require(isinstance(text, str) and text.isascii() and 0 < len(text) <= 65536)
    text = text.replace("\r\n", "\n")
    _require("\r" not in text and not re.search(r"[^\x0a\x20-\x7e]", text))
    rows = {}
    current_interface = None
    interface_has_command = False
    for raw in text.splitlines():
        if not raw:
            continue
        if raw.startswith(" "):
            _require(
                current_interface is not None and raw.startswith(" ") and not raw.startswith("  ")
            )
            command = raw.strip()
            family = next((f for f, p in _PREFIX.items() if command == p + " trust"), None)
            _require(family is not None and family in rows)
            trusted = rows[family].setdefault("trusted-interface", [])
            _require(current_interface not in trusted)
            trusted.append(current_interface)
            interface_has_command = True
            continue
        match = re.fullmatch(rf"interface ({_ETHERNET}|Eth 1/1)", raw)
        if match:
            _require(current_interface is None or interface_has_command)
            _require(profile == "micas-4.4.0" or match[1] == "Eth 1/1")
            current_interface = match[1]
            interface_has_command = False
            continue
        _require(current_interface is None or interface_has_command)
        current_interface = None
        family = next(
            (
                f
                for f, p in _PREFIX.items()
                if raw == p
                or raw.startswith(p + " ")
                or raw == "no " + p + " verify mac-address"
                or raw.startswith(f + " source binding ")
            ),
            None,
        )
        _require(family is not None)
        prefix = _PREFIX[family]
        _require(
            profile == "micas-4.4.0"
            or raw == prefix
            or re.fullmatch(re.escape(prefix) + r" vlan [1-9][0-9]{0,3}", raw) is not None
        )
        if family not in rows:
            rows[family] = {"name": family, "enabled": False, "vlan": []}
        row = rows[family]
        if raw == prefix:
            _require(not row["enabled"])
            row["enabled"] = True
        elif raw.startswith(prefix + " vlan "):
            values = raw.removeprefix(prefix + " vlan ").split(",")
            _require(bool(values) and all(re.fullmatch(r"[1-9][0-9]{0,3}", v) for v in values))
            _require(not row["vlan"])
            row["vlan"] = [int(v) for v in values]
        elif raw == "no " + prefix + " verify mac-address" and profile == "micas-4.4.0":
            _require("verify-mac-address" not in row)
            row["verify-mac-address"] = False
        elif profile == "micas-4.4.0" and raw.startswith(family + " source binding "):
            parts = raw.split()
            _require(
                len(parts) == 9
                and parts[5] == "vlan"
                and parts[7] == "interface"
                and re.fullmatch(r"[1-9][0-9]{0,3}", parts[6]) is not None
            )
            bindings = row.setdefault("binding", [])
            bindings.append(
                {
                    "address": parts[3],
                    "mac": parts[4].lower(),
                    "vlan": int(parts[6]),
                    "interface": parts[8],
                }
            )
        else:
            raise ConfigError("Invalid enterprise SONiC DHCP snooping configuration")
    _require(current_interface is None or interface_has_command)
    return validate({ROOT: {"profile": profile, "family": list(rows.values())}})


def render(candidate: object) -> str:
    """Render canonical, explicitly represented commands."""
    data = validate(candidate)[ROOT]
    result = []
    for row in data["family"]:
        prefix = _PREFIX[row["name"]]
        result.append(prefix)
        if row.get("verify-mac-address") is False:
            result.append("no " + prefix + " verify mac-address")
        result.append(prefix + " vlan " + ",".join(str(v) for v in row["vlan"]))
        for binding in row.get("binding", []):
            result.append(
                f"{row['name']} source binding {binding['address']} {binding['mac']} vlan {binding['vlan']} interface {binding['interface']}"
            )
        for interface in row.get("trusted-interface", []):
            result.extend((f"interface {interface}", f" {prefix} trust"))
    return "\n".join(result) + "\n"
