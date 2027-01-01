"""Explicit dynamic source learning on Catalyst VLANs and EOS VLANs or switchports."""

import re

from .model import ConfigError
from .switching import expand

PROFILES = {"ios", "iosxe", "eos"}
_CISCO = re.compile(r"(no )?mac address-table learning vlan ([0-9,-]+(?:, [0-9,-]+)*)")
_VLAN = re.compile(r"vlan ([0-9,-]+)")
_PORT = re.compile(r"(?:Ethernet[1-9][0-9]{0,3}(?:/[0-9]{1,4}){0,2}|Port-Channel[1-9][0-9]{0,5})")
_EOS = "mac address learning"
_SWITCH = "switchport " + _EOS


def _require(condition):
    if not condition:
        raise ConfigError("Invalid or conflicting MAC learning scope or setting")


def validate(data):
    _require(isinstance(data, dict) and set(data) <= {"profile", "vlan", "interface"})
    profile = data.get("profile")
    _require(isinstance(profile, str) and profile in PROFILES and len(data) > 1)
    for scope, key in (("vlan", "vlan-id"), ("interface", "name")):
        if scope not in data:
            continue
        rows = data[scope]
        _require(isinstance(rows, list) and rows)
        seen = set()
        for row in rows:
            _require(isinstance(row, dict) and set(row) == {key, "enabled"})
            _require(type(row["enabled"]) is bool)
            value = row[key]
            if scope == "vlan":
                _require(type(value) is int and (2 if profile == "iosxe" else 1) <= value <= 4094)
            else:
                _require(profile == "eos" and isinstance(value, str) and _PORT.fullmatch(value))
            _require(value not in seen)
            seen.add(value)


def validate_device(data, device):
    validate(data)
    if data["profile"] == "eos":
        vlans = {r["vlan-id"] for r in device.get("vlans", {}).get("vlan", [])}
        ports = {r["name"]: r["config"] for r in device.get("interfaces", {}).get("interface", [])}
        _require(all(row["vlan-id"] in vlans for row in data.get("vlan", [])))
        for row in data.get("interface", []):
            name = row["name"]
            _require(name in ports and not ports[name].get("routed"))


class Projection:
    def __init__(self, profile):
        self.profile = profile
        self.vlans = {}
        self.ports = {}

    def consume(self, stmt):
        line = stmt.command
        if not stmt.parents and self.profile in {"ios", "iosxe"}:
            if not (match := _CISCO.fullmatch(line)):
                return False
            tags, enabled = expand(match[2].replace(", ", ",")), not match[1]
        elif self.profile == "eos" and len(stmt.parents) == 1:
            parent = stmt.parents[0]
            if line in {_SWITCH, "no " + _SWITCH} and parent.startswith("interface "):
                name = parent.removeprefix("interface ")
                _require(name not in self.ports and _PORT.fullmatch(name))
                self.ports[name] = line == _SWITCH
                return True
            if line not in {_EOS, "no " + _EOS} or not (match := _VLAN.fullmatch(parent)):
                return False
            tags, enabled = expand(match[1]), line == _EOS
        else:
            return False
        _require(tags.isdisjoint(self.vlans))
        self.vlans.update(dict.fromkeys(tags, enabled))
        return True

    def data(self):
        if not self.vlans and not self.ports:
            return None
        data = {"profile": self.profile}
        if self.vlans:
            data["vlan"] = [
                {"vlan-id": vid, "enabled": value} for vid, value in sorted(self.vlans.items())
            ]
        if self.ports:
            data["interface"] = [
                {"name": name, "enabled": value} for name, value in sorted(self.ports.items())
            ]
        validate(data)
        return data


def _command(line, enabled):
    return line if enabled else "no " + line


def vlan_commands(profile, data):
    _require(profile == data["profile"] == "eos")
    return {r["vlan-id"]: [_command(_EOS, r["enabled"])] for r in data.get("vlan", [])}


def interface_commands(profile, data):
    _require(profile == data["profile"])
    return {r["name"]: [_command(_SWITCH, r["enabled"])] for r in data.get("interface", [])}


def render(profile, data):
    """Keep Catalyst overrides global. EOS entries go in existing VLAN and port stanzas."""
    validate(data)
    _require(profile == data["profile"])
    if profile == "eos":
        return ""
    return "".join(
        _command(f"mac address-table learning vlan {r['vlan-id']}\n", r["enabled"])
        for r in data["vlan"]
    )
