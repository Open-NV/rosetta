"""Bounded classic IOS and autonomous IOS XE stateful NAT64 globals."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError, ip

PROFILES = {"ios", "iosxe"}
KEY = "ios-nat64"
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,62}")
PREFIX_LENGTHS = {32, 40, 48, 56, 64, 96}


def _require(
    ok: bool, message: str = "Invalid or unsupported stateful NAT64 configuration"
) -> None:
    if not ok:
        raise ConfigError(message)


def _name(value):
    _require(isinstance(value, str) and NAME.fullmatch(value) is not None, "Invalid NAT64 name")
    return value


def _network(value):
    canonical = ip(value, "network", 6)
    network = ipaddress.IPv6Network(canonical)
    _require(network.prefixlen in PREFIX_LENGTHS, "Unsupported NAT64 prefix length")
    _require(str(network) == value, "NAT64 prefix must be a canonical IPv6 network")
    return canonical


def _address(value, family):
    canonical = ip(value, family=family)
    _require(canonical == value, "NAT64 address must be canonical")
    return canonical


class Projection:
    def __init__(self, profile: str):
        _require(
            isinstance(profile, str) and profile in PROFILES,
            "Stateful NAT64 requires classic IOS or autonomous IOS XE",
        )
        self.profile = profile
        self.prefix = None
        self.pools = []
        self.mappings = []
        self.statics = []
        self.pool_names = set()
        self.mapped_acls = set()
        self.static_v6 = set()
        self.static_v4 = set()

    def consume(self, statement) -> bool:
        command, parents = statement.command, statement.parents
        if parents:
            return False
        if not command.startswith("nat64 "):
            return False
        match = re.fullmatch(
            r"nat64 prefix stateful (\S+)(?: vrf ([A-Za-z0-9_.-]{1,32}))?", command
        )
        if match:
            _require(
                self.profile == "iosxe" or match[2] is None,
                "Classic IOS NAT64 prefix has no VRF form",
            )
            if self.prefix is not None:
                raise ConfigError("Repeated NAT64 stateful prefix")
            self.prefix = {"network": _network(ip(match[1], "network", 6))}
            if match[2]:
                self.prefix["vrf"] = match[2]
            return True
        match = re.fullmatch(
            r"nat64 v4 pool ([A-Za-z][A-Za-z0-9_.-]{0,62}) ([0-9.]+) ([0-9.]+)", command
        )
        if match:
            start, end = ip(match[2], family=4), ip(match[3], family=4)
            _require(
                int(ipaddress.IPv4Address(start)) <= int(ipaddress.IPv4Address(end)),
                "NAT64 IPv4 pool range is reversed",
            )
            _require(match[1] not in self.pool_names, "Repeated NAT64 IPv4 pool")
            self.pool_names.add(match[1])
            self.pools.append({"name": _name(match[1]), "start": start, "end": end})
            return True
        match = re.fullmatch(
            r"nat64 v6v4 list ([A-Za-z][A-Za-z0-9_.-]{0,62}) pool ([A-Za-z][A-Za-z0-9_.-]{0,62})"
            r"(?: vrf ([A-Za-z0-9_.-]{1,32}) overload match-in-vrf| (overload))?",
            command,
        )
        if match:
            _require(
                self.profile == "iosxe" or match[3] is None,
                "Classic IOS NAT64 mapping has no VRF form",
            )
            row = {"acl": _name(match[1]), "pool": _name(match[2])}
            if match[3]:
                row.update({"vrf": match[3], "overload": True, "match-in-vrf": True})
            elif match[4]:
                row["overload"] = True
            _require(row["acl"] not in self.mapped_acls, "Repeated NAT64 ACL mapping")
            self.mapped_acls.add(row["acl"])
            self.mappings.append(row)
            return True
        match = re.fullmatch(r"nat64 v6v4 static ([0-9A-Fa-f:]+) ([0-9.]+)", command)
        if match:
            ipv6, ipv4 = ip(match[1], family=6), ip(match[2], family=4)
            _require(
                ipv6 not in self.static_v6 and ipv4 not in self.static_v4,
                "Conflicting NAT64 static mapping",
            )
            self.static_v6.add(ipv6)
            self.static_v4.add(ipv4)
            self.statics.append({"ipv6": ipv6, "ipv4": ipv4})
            return True
        raise ConfigError("Malformed or unsupported global NAT64 command")

    def data(self):
        if not (self.prefix or self.pools or self.mappings or self.statics):
            return None
        data = {"profile": self.profile}
        if self.prefix:
            data["stateful-prefix"] = dict(self.prefix)
        if self.pools:
            data["pool"] = list(self.pools)
        if self.mappings:
            data["dynamic-mapping"] = list(self.mappings)
        if self.statics:
            data["static-mapping"] = list(self.statics)
        validate(data)
        return data


def validate(data):
    _require(
        isinstance(data, dict)
        and isinstance(data.get("profile"), str)
        and data["profile"] in PROFILES
    )
    _require(
        set(data) <= {"profile", "stateful-prefix", "pool", "dynamic-mapping", "static-mapping"}
    )
    prefix = data.get("stateful-prefix")
    if "stateful-prefix" in data:
        _require(
            isinstance(prefix, dict) and set(prefix) <= {"network", "vrf"} and "network" in prefix
        )
        _network(prefix["network"])
        if "vrf" in prefix:
            _require(
                data["profile"] == "iosxe"
                and isinstance(prefix["vrf"], str)
                and re.fullmatch(r"[A-Za-z0-9_.-]{1,32}", prefix["vrf"])
            )
    pools = data.get("pool", [])
    _require(isinstance(pools, list))
    indexed = {}
    for row in pools:
        _require(isinstance(row, dict) and set(row) == {"name", "start", "end"})
        name = _name(row["name"])
        _require(name not in indexed, "Repeated NAT64 IPv4 pool")
        start, end = _address(row["start"], 4), _address(row["end"], 4)
        _require(
            int(ipaddress.IPv4Address(start)) <= int(ipaddress.IPv4Address(end)),
            "NAT64 IPv4 pool range is reversed",
        )
        indexed[name] = (start, end)
    mappings = data.get("dynamic-mapping", [])
    _require(isinstance(mappings, list))
    seen = set()
    for row in mappings:
        _require(
            isinstance(row, dict)
            and set(row) <= {"acl", "pool", "overload", "vrf", "match-in-vrf"}
            and {"acl", "pool"} <= set(row)
        )
        _name(row["acl"])
        pool_name = _name(row["pool"])
        _require(pool_name in indexed, "NAT64 mapping references an undeclared pool")
        scope = row.get("vrf")
        if "vrf" in row:
            _require(
                data["profile"] == "iosxe"
                and isinstance(scope, str)
                and re.fullmatch(r"[A-Za-z0-9_.-]{1,32}", scope)
                and row.get("overload") is True
                and row.get("match-in-vrf") is True,
                "IOS XE NAT64 VRF mapping requires overload and match-in-vrf",
            )
        else:
            _require("match-in-vrf" not in row, "match-in-vrf requires an IOS XE VRF mapping")
        _require(
            "overload" not in row or row["overload"] is True, "NAT64 overload is a presence flag"
        )
        key = row["acl"]
        _require(key not in seen, "Repeated NAT64 ACL mapping in one VRF")
        seen.add(key)
    if prefix and "vrf" in prefix:
        _require(
            all(row.get("vrf") == prefix["vrf"] for row in mappings),
            "NAT64 prefix and mappings must use the same VRF",
        )
    if any("vrf" in row for row in mappings):
        _require(
            prefix is not None
            and prefix.get("vrf") is not None
            and all(row.get("vrf") == prefix["vrf"] for row in mappings),
            "IOS XE VRF mapping requires a matching stateful prefix",
        )
    statics = data.get("static-mapping", [])
    _require(isinstance(statics, list))
    seen6, seen4 = set(), set()
    for row in statics:
        _require(isinstance(row, dict) and set(row) == {"ipv6", "ipv4"})
        ipv6, ipv4 = _address(row["ipv6"], 6), _address(row["ipv4"], 4)
        _require(ipv6 not in seen6 and ipv4 not in seen4, "Conflicting NAT64 static mapping")
        seen6.add(ipv6)
        seen4.add(ipv4)
        if prefix:
            _require(
                "vrf" not in prefix,
                "Cisco documents one-to-one static NAT64 as unsupported with VRF-aware NAT64",
            )
            _require(
                ipaddress.IPv6Address(ipv6) not in ipaddress.IPv6Network(prefix["network"]),
                "Static IPv6 source must be outside the NAT64 synthesis prefix",
            )
    _require(bool(prefix or pools or mappings or statics), "Empty NAT64 configuration")


def render(profile, data):
    validate(data)
    _require(profile == data["profile"], "NAT64 data requires its source profile")
    lines = []
    prefix = data.get("stateful-prefix")
    if prefix:
        suffix = f" vrf {prefix['vrf']}" if "vrf" in prefix else ""
        lines.append(f"nat64 prefix stateful {prefix['network']}{suffix}\n")
    for row in data.get("pool", []):
        lines.append(f"nat64 v4 pool {row['name']} {row['start']} {row['end']}\n")
    for row in data.get("dynamic-mapping", []):
        command = f"nat64 v6v4 list {row['acl']} pool {row['pool']}"
        if "vrf" in row:
            command += f" vrf {row['vrf']} overload match-in-vrf"
        elif row.get("overload"):
            command += " overload"
        lines.append(command + "\n")
    for row in data.get("static-mapping", []):
        lines.append(f"nat64 v6v4 static {row['ipv6']} {row['ipv4']}\n")
    return "".join(lines)
