"""Typed IOS XE Catalyst SD-WAN WAAS AppNav service insertion subset."""

from __future__ import annotations

import re
from ipaddress import IPv4Address

from .ios_te import ETHERNET
from .model import ConfigError
from .native import Statement

PROFILES = {"iosxe_sdwan"}
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_TUNNEL = re.compile(r"Tunnel[0-9]+")
_PORT_CHANNEL = re.compile(r"Port-channel[0-9]+(?:\.[0-9]+)?")


def _fail():
    raise ConfigError("Invalid or unsupported managed WAAS configuration")


def _once(row, key, value):
    if key in row:
        _fail()
    row[key] = value


def _name(value):
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        _fail()
    return value


def _ipv4(value):
    try:
        if not isinstance(value, str):
            raise ValueError
        address = IPv4Address(value)
        if (
            address.is_multicast
            or address.is_unspecified
            or address.is_loopback
            or address.is_reserved
        ):
            raise ValueError
        return str(address)
    except ValueError:
        _fail()


class Projection:
    def __init__(self, profile):
        if profile not in PROFILES:
            _fail()
        self.profile = profile
        self.controllers = []
        self.nodes = []
        self.context = None
        self.intercepts = []
        self._sections = {}
        self._owned_headers = set()

    def prepare(self, statements):
        """Reserve only bare group definitions directly referenced by WAAS/1."""
        for statement in statements:
            if statement.parents == ("service-insertion service-context waas/1",) and re.fullmatch(
                r"(appnav-controller-group|service-node-group) (\S+)", statement.command
            ):
                self._owned_headers.add("service-insertion " + statement.command)

    def consume(self, statement: Statement) -> bool:
        parents, line = statement.parents, statement.command
        if not parents:
            if line in {
                "service-insertion service-context waas/1",
                "no service-insertion service-context waas/1",
            }:
                if line.startswith("no "):
                    _fail()
                if self.context is not None:
                    _fail()
                self.context = {"id": 1}
                self._sections[line] = self.context
                return True
            if line.startswith("service-insertion service-context waas/"):
                _fail()
            if line.removeprefix("no ").startswith("service-insertion waas interface "):
                match = re.fullmatch(r"(no )?service-insertion waas interface (\S+)", line)
                if not match:
                    _fail()
                interface = match[2]
                self.intercepts.append({"interface": interface, "enabled": match[1] is None})
                return True
            if line.removeprefix("no ").startswith("service-insertion waas"):
                _fail()
            if line in self._owned_headers:
                if line in self._sections:
                    _fail()
                match = re.fullmatch(
                    r"service-insertion (appnav-controller-group|service-node-group) (\S+)", line
                )
                if not match:
                    _fail()
                row = {"name": _name(match[2])}
                if match[1] == "appnav-controller-group":
                    row["controller"] = []
                    self.controllers.append(row)
                else:
                    row["node-address"] = []
                    self.nodes.append(row)
                self._sections[line] = row
                return True
            return False

        if len(parents) == 1 and parents[0] in self._sections:
            header = parents[0]
            row = self._sections[header]
            if header == "service-insertion service-context waas/1":
                if match := re.fullmatch(
                    r"(appnav-controller-group|service-node-group) (\S+)", line
                ):
                    key, name = match.groups()
                    if key == "appnav-controller-group":
                        _once(row, "controller-group", _name(name))
                    else:
                        values = row.setdefault("node-group", [])
                        if name in values:
                            _fail()
                        values.append(_name(name))
                    return True
                if match := re.fullmatch(r"service-policy (\S+)", line):
                    _once(row, "service-policy", _name(match[1]))
                    return True
                if line == "enable":
                    _once(row, "enabled", True)
                    return True
                _fail()
            if header.startswith("service-insertion appnav-controller-group "):
                match = re.fullmatch(r"appnav-controller (\S+) vrf (\S+)", line)
                if not match:
                    _fail()
                address, vrf = _ipv4(match[1]), _name(match[2])
                if any(item["address"] == address for item in row["controller"]):
                    _fail()
                if row["controller"] and row["controller"][0]["vrf"] != vrf:
                    _fail()
                row["controller"].append({"address": address, "vrf": vrf})
                return True
            if header.startswith("service-insertion service-node-group "):
                match = re.fullmatch(r"service-node (\S+)", line)
                if not match:
                    _fail()
                address = _ipv4(match[1])
                if address in row["node-address"]:
                    _fail()
                row["node-address"].append(address)
                return True
        if any(parent in self._sections for parent in parents):
            _fail()
        return False

    def data(self):
        if not self.context and not self.controllers and not self.nodes and not self.intercepts:
            return None
        result = {"profile": self.profile}
        if self.controllers:
            result["controller-group"] = self.controllers
        if self.nodes:
            result["node-group"] = self.nodes
        if self.context:
            result["waas-context"] = [self.context]
        if self.intercepts:
            result["intercept"] = self.intercepts
        return result


def validate(data):
    """Check values and cross-group limits after YANG validation."""
    if data["profile"] not in PROFILES:
        _fail()
    contexts = data.get("waas-context", [])
    context = contexts[0] if contexts else {}
    for group in data.get("controller-group", []):
        if _name(group["name"]) != context.get("controller-group"):
            _fail()
        addresses = {_ipv4(row["address"]) for row in group["controller"]}
        vrfs = {_name(row["vrf"]) for row in group["controller"]}
        if len(vrfs) != 1 or len(addresses) != len(group["controller"]):
            _fail()
    # Bare groups are shared with AppQoE. Only a WAAS context establishes
    # ownership. Missing definitions are reported separately as references.
    seen = set()
    for group in data.get("node-group", []):
        if _name(group["name"]) not in context.get("node-group", []):
            _fail()
        for address in group["node-address"]:
            if _ipv4(address) in seen:
                _fail()
            seen.add(address)
    if len(seen) > 32:
        _fail()
    for row in contexts:
        _name(row["controller-group"])
        _name(row["service-policy"])
        for name in row["node-group"]:
            _name(name)
    for row in data.get("intercept", []):
        if not any(
            pattern.fullmatch(row["interface"]) for pattern in (ETHERNET, _TUNNEL, _PORT_CHANNEL)
        ):
            _fail()


def render(profile, data):
    validate(data)
    if profile != data["profile"]:
        _fail()
    lines = []
    for row in data.get("controller-group", []):
        lines.append(f"service-insertion appnav-controller-group {row['name']}")
        lines.extend(
            f" appnav-controller {item['address']} vrf {item['vrf']}" for item in row["controller"]
        )
        lines.append("!")
    for row in data.get("node-group", []):
        lines.append(f"service-insertion service-node-group {row['name']}")
        lines.extend(f" service-node {address}" for address in row["node-address"])
        lines.append("!")
    for row in data.get("waas-context", []):
        lines.append("service-insertion service-context waas/1")
        lines.append(f" appnav-controller-group {row['controller-group']}")
        lines.extend(f" service-node-group {name}" for name in row["node-group"])
        lines.append(f" service-policy {row['service-policy']}")
        lines.append(" enable")
        lines.append("!")
    for row in data.get("intercept", []):
        command = "" if row["enabled"] else "no "
        lines.append(f"{command}service-insertion waas interface {row['interface']}")
    return "\n".join(lines) + "\n"
