"""Managed IOS XE SIG routes and tunnel pairings, separate from Controller policy."""

from __future__ import annotations

import re

from .model import ConfigError, ip
from .sdwan import is_service_vpn

PROFILES = {"iosxe_sdwan"}
_ROUTE = re.compile(r"ip sdwan route vrf (\S+) (\S+) service sig")
_SERVICE = re.compile(r"sdwan service sig vrf (\S+)")
_PAIR = re.compile(
    r"interface-pair (\S+)(?: active-interface-weight ([1-9][0-9]{0,2}))?"
    r" (\S+)(?: backup-interface-weight ([1-9][0-9]{0,2}))?"
)


def _require(ok):
    if not ok:
        raise ConfigError("Invalid or conflicting managed SIG setting")


def _service_vpn(value):
    # Use the common subset across Manager releases, excluding the management VPN.
    return is_service_vpn(value) and int(value) <= 65525


class Projection:
    def __init__(self, profile):
        _require(profile in PROFILES)
        self.state = {"profile": profile}
        self.services = {}

    def consume(self, stmt):
        parents, line = stmt.parents, stmt.command
        if not parents:
            if found := _ROUTE.fullmatch(line):
                self.state.setdefault("sig-route", []).append({"vrf": found[1], "prefix": found[2]})
                return True
            if found := _SERVICE.fullmatch(line):
                _require(line not in self.services)
                row = {"vrf": found[1]}
                self.services[line] = row
                self.state.setdefault("sig-service", []).append(row)
                return True
            return False
        if parents[0] not in self.services:
            return False
        service = self.services[parents[0]]
        if len(parents) == 1:
            _require(line == "ha-pairs" and "interface-pair" not in service)
            service["interface-pair"] = []
            return True
        _require(parents[1:] == ("ha-pairs",) and "interface-pair" in service)
        match = _PAIR.fullmatch(line)
        _require(match)
        pair = {"active": match[1], "backup": match[3]}
        for index, key in ((2, "active-weight"), (4, "backup-weight")):
            if match[index]:
                pair[key] = int(match[index])
        service["interface-pair"].append(pair)
        return True

    def data(self):
        if len(self.state) == 1:
            return None
        validate(self.state)
        return self.state


def _rows(data, key, *, optional=False):
    if optional and key not in data:
        return ()
    rows = data.get(key)
    _require(isinstance(rows, list) and rows and all(isinstance(r, dict) for r in rows))
    return rows


def validate(data):
    _require(isinstance(data, dict) and data.get("profile") == "iosxe_sdwan")
    _require(set(data) - {"profile"} and set(data) <= {"profile", "sig-route", "sig-service"})
    seen_routes = set()
    for row in _rows(data, "sig-route", optional=True):
        _require(set(row) == {"vrf", "prefix"} and _service_vpn(row["vrf"]))
        prefix = ip(row["prefix"], "network", 4)
        key = (row["vrf"], prefix)
        _require(prefix == row["prefix"] and key not in seen_routes)
        seen_routes.add(key)
    seen_services = set()
    for service in _rows(data, "sig-service", optional=True):
        _require(set(service) == {"vrf", "interface-pair"})
        vrf = service["vrf"]
        _require((vrf == "global" or _service_vpn(vrf)) and vrf not in seen_services)
        seen_services.add(vrf)
        tunnels = set()
        for pair in _rows(service, "interface-pair"):
            _require(
                {"active", "backup"}
                <= set(pair)
                <= {"active", "backup", "active-weight", "backup-weight"}
            )
            for role in ("active", "backup"):
                name = pair[role]
                _require(isinstance(name, str) and re.fullmatch(r"Tunnel[1-9][0-9]{0,9}", name))
                _require(int(name[6:]) <= 2147483647 and name not in tunnels)
                tunnels.add(name)
                key = role + "-weight"
                if key in pair:
                    _require(type(pair[key]) is int and 1 <= pair[key] <= 255)


def render(profile, data):
    _require(profile in PROFILES)
    validate(data)
    lines = [
        f"ip sdwan route vrf {row['vrf']} {row['prefix']} service sig"
        for row in data.get("sig-route", [])
    ]
    for service in data.get("sig-service", []):
        lines.extend([f"sdwan service sig vrf {service['vrf']}", " ha-pairs"])
        for pair in service["interface-pair"]:
            parts = ["  interface-pair"]
            for role in ("active", "backup"):
                parts.append(pair[role])
                if role + "-weight" in pair:
                    parts.extend([role + "-interface-weight", str(pair[role + "-weight"])])
            lines.append(" ".join(parts))
        lines.extend([" !", "!"])
    return "\n".join(lines) + "\n"


def review(data):
    issues = {"managed-sig-provider-tunnels-and-failover-review-required"}
    if "sig-route" in data:
        issues.add("managed-sig-routing-and-controller-policy-precedence-review-required")
        if any(row["prefix"] == "0.0.0.0/0" for row in data["sig-route"]):
            issues.add("managed-sig-default-route-and-loss-of-inspection-review-required")
    if any(
        "active-weight" in pair or "backup-weight" in pair
        for service in data.get("sig-service", [])
        for pair in service["interface-pair"]
    ):
        issues.add("managed-sig-ha-load-sharing-and-weights-review-required")
    return issues
