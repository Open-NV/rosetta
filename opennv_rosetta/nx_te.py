"""Typed Nexus 7000 NX-OS RSVP-TE dynamic tunnel subset."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError
from .native import Statement

PROFILES = {"nxos"}
_LOOPBACK = re.compile(r"Loopback(0|[1-9][0-9]{0,3})")
_ETHERNET = re.compile(r"Ethernet([0-9]{1,3}(?:/[0-9]{1,3}){1,2})")
_TUNNEL = re.compile(r"(?i:interface tunnel-te) ([0-9]{1,10})")


def _fail(message="Invalid or unsupported Nexus 7000 RSVP-TE configuration"):
    raise ConfigError(message)


def _interface(value, pattern):
    if not isinstance(value, str) or not pattern.fullmatch(value):
        _fail("Invalid RSVP-TE interface")


def validate(data):
    keys = {"profile", "mpls-te-enabled", "ospf-te", "te-interface", "te-dynamic-tunnel"}
    if not isinstance(data, dict) or data.get("profile") != "nxos" or set(data) != keys:
        _fail()
    if data["mpls-te-enabled"] is not True:
        _fail("MPLS TE feature is required")
    if not all(
        isinstance(data[key], list) for key in ("ospf-te", "te-interface", "te-dynamic-tunnel")
    ):
        _fail("Invalid Nexus TE collection")
    if data["ospf-te"]:
        if len(data["ospf-te"]) != 1:
            _fail("Only one OSPF TE process is modeled")
        row = data["ospf-te"][0]
        if not isinstance(row, dict) or set(row) != {"process", "area", "router-id"}:
            _fail("Invalid OSPF TE settings")
        if not isinstance(row["process"], str) or not re.fullmatch(
            r"[A-Za-z0-9_.-]{1,20}", row["process"]
        ):
            _fail("Invalid OSPF process identifier")
        if type(row["area"]) is not int or not 0 <= row["area"] <= 4294967295:
            _fail("Invalid OSPF TE area")
        _interface(row["router-id"], _LOOPBACK)
    if data["te-interface"] and not data["mpls-te-enabled"]:
        _fail("MPLS TE interfaces require the MPLS TE feature")
    interfaces = set()
    for row in data["te-interface"]:
        if not isinstance(row, dict) or set(row) != {"interface", "bandwidth"}:
            _fail("Invalid Ethernet TE interface")
        _interface(row["interface"], _ETHERNET)
        if row["interface"].casefold() in interfaces:
            _fail("Duplicate Ethernet TE interface")
        interfaces.add(row["interface"].casefold())
        if type(row["bandwidth"]) is not int or not 1 <= row["bandwidth"] <= 10000000:
            _fail("Invalid TE interface bandwidth")
    if data["te-dynamic-tunnel"] and not data["mpls-te-enabled"]:
        _fail("MPLS TE tunnels require the MPLS TE feature")
    if not isinstance(data["te-dynamic-tunnel"], list):
        _fail("Invalid tunnel collection")
    seen = set()
    for row in data["te-dynamic-tunnel"]:
        required = {"id", "unnumbered", "destination", "path-option", "enabled"}
        optional = {"bandwidth", "autoroute-announce"}
        if not isinstance(row, dict) or not required <= set(row) or set(row) - required - optional:
            _fail("Invalid RSVP-TE tunnel")
        if type(row["id"]) is not int or not 0 <= row["id"] <= 65503 or row["id"] in seen:
            _fail("Invalid or duplicate tunnel-te number")
        seen.add(row["id"])
        _interface(row["unnumbered"], _LOOPBACK)
        if not isinstance(row["destination"], str):
            _fail("Invalid RSVP-TE destination")
        try:
            address = ipaddress.IPv4Address(row["destination"])
        except (ValueError, TypeError):
            raise ConfigError("Invalid RSVP-TE destination") from None
        if (
            address.is_unspecified
            or address.is_multicast
            or address.is_loopback
            or address.is_reserved
        ):
            _fail("Invalid RSVP-TE destination")
        if "bandwidth" in row and (
            type(row["bandwidth"]) is not int or not 1 <= row["bandwidth"] <= 4294967295
        ):
            _fail("Invalid RSVP-TE tunnel bandwidth")
        if type(row["enabled"]) is not bool:
            _fail("Invalid tunnel enabled state")
        if "autoroute-announce" in row and row["autoroute-announce"] is not True:
            _fail("Invalid autoroute announce state")
        options = row["path-option"]
        if not isinstance(options, list) or not options:
            _fail("Dynamic tunnel requires at least one path option")
        prefs = set()
        for path in options:
            if (
                not isinstance(path, dict)
                or set(path) != {"preference"}
                or type(path["preference"]) is not int
                or not 1 <= path["preference"] <= 1000
                or path["preference"] in prefs
            ):
                _fail("Only unique dynamic path options are modeled")
            prefs.add(path["preference"])


def validate_device(data, device):
    if data["ospf-te"] and "ospf" not in device.get("system", {}).get("config", {}).get(
        "nxos-feature", []
    ):
        _fail("OSPF TE requires feature ospf")
    links = {row["interface"].casefold() for row in data["te-interface"]}
    for row in device.get("interfaces", {}).get("interface", []):
        if row["name"].casefold() in links:
            cfg = row["config"]
            if cfg.get("routed") is False or "mode" in cfg or "channel-group" in cfg:
                _fail("RSVP-TE requires a routed Ethernet link")


class Projection:
    def __init__(self, profile):
        if profile not in PROFILES:
            _fail("Unsupported RSVP-TE profile")
        self.config = {
            "profile": profile,
            "mpls-te-enabled": False,
            "ospf-te": [],
            "te-interface": [],
            "te-dynamic-tunnel": [],
        }
        self.sections = {}
        self.active_ospf = {}
        self.current_ospf = None
        self.active_interface = {}
        self.exclusive_headers = set()

    def prepare(self, statements):
        """Leave mixed Ethernet and OSPF headers with their generic owners."""
        for offset, stmt in enumerate(statements):
            if stmt.parents or not re.fullmatch(
                r"router ospf \S+|interface (?i:ethernet) ?[0-9/]+", stmt.command
            ):
                continue
            end = offset + 1
            while end < len(statements) and statements[end].parents == (stmt.command,):
                end += 1
            commands = statements[offset + 1 : end]
            if commands and all(line.command.startswith("mpls traffic-eng ") for line in commands):
                self.exclusive_headers.add(stmt.index)

    def consume(self, statement: Statement) -> bool:
        p, c = statement.parents, statement.command
        if not p and c == "feature mpls traffic-engineering":
            if self.config["mpls-te-enabled"]:
                _fail("Duplicate MPLS TE feature command")
            self.config["mpls-te-enabled"] = True
            return True
        if not p and (m := re.fullmatch(r"router ospf ([A-Za-z0-9_.-]{1,20})", c)):
            self.current_ospf = m[1]
            return statement.index in self.exclusive_headers
        if not p and statement.index in self.exclusive_headers:
            return True
        if len(p) == 1 and p[0].startswith("router ospf "):
            match = re.fullmatch(r"router ospf ([A-Za-z0-9_.-]{1,20})", p[0])
            if not match:
                return False
            if c.startswith("mpls traffic-eng "):
                if self.current_ospf != match[1]:
                    _fail("OSPF TE command has no matching router process")
                if self.active_ospf and self.active_ospf["process"] != match[1]:
                    _fail("Only one OSPF TE process is modeled")
                if not self.active_ospf:
                    self.active_ospf = {"process": match[1]}
                    self.config["ospf-te"].append(self.active_ospf)
                if m := re.fullmatch(r"mpls traffic-eng area ([0-9]{1,10})", c):
                    if "area" in self.active_ospf:
                        _fail("Duplicate OSPF TE area")
                    self.active_ospf["area"] = int(m[1])
                    return True
                if m := re.fullmatch(r"mpls traffic-eng router-id (?i:loopback) ?([0-9]{1,4})", c):
                    if "router-id" in self.active_ospf:
                        _fail("Duplicate OSPF TE router ID")
                    self.active_ospf["router-id"] = "Loopback" + str(int(m[1]))
                    return True
                _fail("Unsupported OSPF TE command")
        if not p and (m := _TUNNEL.fullmatch(c)):
            row = {"id": int(m[1]), "path-option": []}
            self.config["te-dynamic-tunnel"].append(row)
            self.sections[(c,)] = row
            return True
        if len(p) == 1 and (
            m := re.fullmatch(r"(?i:interface ethernet) ?([0-9]{1,3}(?:/[0-9]{1,3}){1,2})", p[0])
        ):
            if c == "mpls traffic-eng tunnels":
                if p in self.active_interface:
                    _fail("Duplicate Ethernet TE interface activation")
                row = {"interface": "Ethernet" + m[1]}
                self.config["te-interface"].append(row)
                self.active_interface[p] = row
                return True
            if p in self.active_interface and (
                m := re.fullmatch(r"mpls traffic-eng bandwidth ([0-9]{1,10})", c)
            ):
                row = self.active_interface[p]
                if "bandwidth" in row:
                    _fail("Duplicate Ethernet TE bandwidth")
                row["bandwidth"] = int(m[1])
                return True
        if len(p) == 1 and p in self.sections:
            row = self.sections[p]
            if m := re.fullmatch(r"(?i:ip unnumbered) (?i:loopback) ?([0-9]{1,4})", c):
                key, value = "unnumbered", "Loopback" + str(int(m[1]))
            elif m := re.fullmatch(r"(?i:destination) ([0-9.]+)", c):
                key, value = "destination", m[1]
            elif m := re.fullmatch(r"(?i:bandwidth) ([0-9]{1,10})", c):
                key, value = "bandwidth", int(m[1])
            elif m := re.fullmatch(r"(?i:path-option) ([0-9]{1,10}) dynamic", c):
                row["path-option"].append({"preference": int(m[1])})
                return True
            elif c.lower() == "autoroute announce":
                key, value = "autoroute-announce", True
            elif c.lower() == "no shutdown":
                key, value = "enabled", True
            elif c.lower() == "shutdown":
                key, value = "enabled", False
            else:
                _fail("Only dynamic RSVP-TE path options and basic tunnel leaves are modeled")
            if key in row:
                _fail("Duplicate RSVP-TE tunnel leaf")
            row[key] = value
            return True
        if (
            not p
            and c.lower().startswith(("feature mpls traffic-engineering", "interface tunnel-te"))
        ) or (p and p[0].lower().startswith("interface tunnel-te")):
            _fail("Unsupported RSVP-TE command")
        return False

    def data(self):
        if not any(
            (
                self.config["mpls-te-enabled"],
                self.config["ospf-te"],
                self.config["te-interface"],
                self.config["te-dynamic-tunnel"],
            )
        ):
            return None
        validate(self.config)
        return self.config


def render(profile, data):
    if profile != "nxos":
        _fail("Unsupported RSVP-TE profile")
    validate(data)
    lines = []
    if data["mpls-te-enabled"]:
        lines.append("feature mpls traffic-engineering")
    for row in data["ospf-te"]:
        lines.extend(
            [
                f"router ospf {row['process']}",
                f" mpls traffic-eng area {row['area']}",
                f" mpls traffic-eng router-id {row['router-id'].lower()}",
                "!",
            ]
        )
    for row in data["te-interface"]:
        lines.extend(
            [
                f"interface {row['interface']}",
                " mpls traffic-eng tunnels",
                f" mpls traffic-eng bandwidth {row['bandwidth']}",
                "!",
            ]
        )
    for row in data["te-dynamic-tunnel"]:
        lines.extend(
            [
                f"interface tunnel-te {row['id']}",
                f" ip unnumbered {row['unnumbered'].lower()}",
                f" destination {row['destination']}",
            ]
        )
        if "bandwidth" in row:
            lines.append(f" bandwidth {row['bandwidth']}")
        for path in row["path-option"]:
            lines.append(f" path-option {path['preference']} dynamic")
        if row.get("autoroute-announce"):
            lines.append(" autoroute announce")
        lines.extend([" no shutdown" if row["enabled"] else " shutdown", "!"])
    return "\n".join(lines) + "\n"
