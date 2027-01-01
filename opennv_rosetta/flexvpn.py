"""Scoped local address pools and IKEv2 authorization pool bindings."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError, ip

PROFILES = {"ios", "iosxe"}
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,62}")


def _require(ok, message="Invalid or unsupported FlexVPN pool configuration"):
    if not ok:
        raise ConfigError(message)


def _name(value):
    _require(isinstance(value, str) and NAME.fullmatch(value) is not None, "Invalid FlexVPN name")
    return value


def _ip(value, family):
    result = ip(value, family=family)
    _require(result == value, "FlexVPN pool address must be canonical")
    return result


def _v6_prefix(value):
    network = ipaddress.IPv6Network(ip(value, kind="network", family=6))
    _require(str(network) == value, "FlexVPN IPv6 pool prefix must be canonical")
    return network


class Projection:
    def __init__(self, profile):
        _require(
            isinstance(profile, str) and profile in PROFILES,
            "FlexVPN pool support requires classic IOS or autonomous IOS XE",
        )
        self.profile = profile
        self.pools = {}
        self.policies = {}
        self.bindings = None

    def prepare(self, statements):
        """DHCPv6 delegates from the same global IPv6 local pool command."""
        self.bindings = set()
        for stmt in statements:
            if len(stmt.parents) == 1 and re.fullmatch(
                r"crypto ikev2 authorization policy \S+", stmt.parents[0]
            ):
                if match := re.fullmatch(r"(ipv6 )?pool (\S+)", stmt.command):
                    self.bindings.add((bool(match[1]), match[2]))

    def consume(self, statement):
        command, parents = statement.command, statement.parents
        if not parents:
            if match := re.fullmatch(r"crypto ikev2 authorization policy (\S+)", command):
                name = _name(match[1])
                _require(name not in self.policies, "Repeated IKEv2 authorization policy")
                self.policies[name] = {}
                return True
            match = re.fullmatch(r"ip local pool (\S+) (\S+) (\S+)", command)
            if match:
                if self.bindings is not None and (False, match[1]) not in self.bindings:
                    return False
                name, first, last = _name(match[1]), _ip(match[2], 4), _ip(match[3], 4)
                _require(
                    int(ipaddress.IPv4Address(first)) <= int(ipaddress.IPv4Address(last)),
                    "FlexVPN IPv4 pool range is reversed",
                )
                _require(name not in self.pools, "Repeated FlexVPN pool")
                self.pools[name] = {"family": "ipv4", "start": first, "end": last}
                return True
            match = re.fullmatch(r"ipv6 local pool (\S+) (\S+)/(\d{1,3}) (\d{1,3})", command)
            if match:
                if self.bindings is not None and (True, match[1]) not in self.bindings:
                    return False
                name = _name(match[1])
                network = _v6_prefix(f"{match[2].lower()}/{match[3]}")
                length = int(match[4])
                _require(str(length) == match[4])
                _require(
                    0 <= length <= 128 and length >= network.prefixlen,
                    "Invalid FlexVPN IPv6 assigned prefix length",
                )
                _require(name not in self.pools, "Repeated FlexVPN pool")
                self.pools[name] = {
                    "family": "ipv6",
                    "prefix": str(network),
                    "assigned-prefix-length": length,
                }
                return True
            return False

        if len(parents) == 1:
            parent = re.fullmatch(r"crypto ikev2 authorization policy (\S+)", parents[0])
            if parent:
                name = _name(parent[1])
                if command.startswith("pool "):
                    match = re.fullmatch(r"pool (\S+)", command)
                    _require(match is not None, "Unsupported IKEv2 IPv4 pool command")
                    self._bind(name, "ipv4", match[1])
                    return True
                if command.startswith("ipv6 pool "):
                    match = re.fullmatch(r"ipv6 pool (\S+)", command)
                    _require(match is not None, "Unsupported IKEv2 IPv6 pool command")
                    self._bind(name, "ipv6", match[1])
                    return True
        return False

    def _bind(self, policy, family, pool):
        _name(pool)
        _require(policy in self.policies, "Missing IKEv2 authorization policy header")
        row = self.policies[policy]
        key = family + "-pool"
        _require(key not in row, "Repeated IKEv2 authorization pool binding")
        row[key] = pool

    def data(self):
        if not self.pools and not self.policies:
            return None
        return {
            "profile": self.profile,
            "pool": [{"name": n, **v} for n, v in self.pools.items()],
            "authorization-policy": [{"name": n, **v} for n, v in self.policies.items()],
        }


def validate(data):
    _require(isinstance(data, dict) and set(data) == {"profile", "pool", "authorization-policy"})
    _require(
        isinstance(data["profile"], str) and data["profile"] in PROFILES,
        "Unsupported FlexVPN profile",
    )
    _require(isinstance(data["pool"], list) and isinstance(data["authorization-policy"], list))
    pools = {}
    for row in data["pool"]:
        _require(isinstance(row, dict) and "name" in row and "family" in row)
        name = _name(row["name"])
        _require(name not in pools, "Repeated FlexVPN pool")
        if row["family"] == "ipv4":
            _require(set(row) == {"name", "family", "start", "end"})
            start, end = _ip(row["start"], 4), _ip(row["end"], 4)
            _require(int(ipaddress.IPv4Address(start)) <= int(ipaddress.IPv4Address(end)))
        elif row["family"] == "ipv6":
            _require(set(row) == {"name", "family", "prefix", "assigned-prefix-length"})
            network = _v6_prefix(row["prefix"])
            length = row["assigned-prefix-length"]
            _require(type(length) is int and network.prefixlen <= length <= 128)
        else:
            raise ConfigError("Unsupported FlexVPN pool address family")
        pools[name] = row["family"]
    policies = set()
    for row in data["authorization-policy"]:
        _require(
            isinstance(row, dict)
            and set(row) <= {"name", "ipv4-pool", "ipv6-pool"}
            and "name" in row
            and len(row) > 1
        )
        name = _name(row["name"])
        _require(name not in policies, "Repeated IKEv2 authorization policy")
        for family in ("ipv4", "ipv6"):
            if family + "-pool" in row:
                pool = _name(row[family + "-pool"])
                _require(
                    pools.get(pool) == family,
                    "IKEv2 authorization policy pool reference is missing or wrong family",
                )
        policies.add(name)
    used = {
        row[k]
        for row in data["authorization-policy"]
        for k in ("ipv4-pool", "ipv6-pool")
        if k in row
    }
    _require(
        bool(policies) and set(pools) == used, "Each FlexVPN pool needs an authorization binding"
    )


def validate_device(data, device):
    """Disallow address reuse across policies and DHCPv6 prefix delegation."""
    families = {4: [], 6: []}
    names = set()
    for pool in data["pool"]:
        names.add(pool["name"])
        if pool["family"] == "ipv4":
            first, last = ipaddress.IPv4Address(pool["start"]), ipaddress.IPv4Address(pool["end"])
            families[4].append((first, last))
        else:
            network = _v6_prefix(pool["prefix"])
            families[6].append((network.network_address, network.broadcast_address))
    for pool in device.get("dhcpv6", {}).get("local-pool", []):
        _require(pool["name"] not in names, "Duplicate VPN and delegated pool name")
        network = _v6_prefix(pool["prefix"])
        families[6].append((network.network_address, network.broadcast_address))
    for pool in device.get("dhcpv6", {}).get("server-pool", []):
        for entry in pool.get("static-delegation", []):
            network = ipaddress.IPv6Network(entry["prefix"])
            families[6].append((network.network_address, network.broadcast_address))
    for ranges in families.values():
        ranges.sort()
        _require(all(a[1] < b[0] for a, b in zip(ranges, ranges[1:])), "Overlapping local pools")


def render(profile, data):
    validate(data)
    _require(profile == data["profile"], "FlexVPN data requires its source profile")
    lines = []
    for row in data["pool"]:
        if row["family"] == "ipv4":
            lines.append(f"ip local pool {row['name']} {row['start']} {row['end']}\n")
        else:
            lines.append(
                f"ipv6 local pool {row['name']} {row['prefix']} {row['assigned-prefix-length']}\n"
            )
    for row in data["authorization-policy"]:
        lines.append(f"crypto ikev2 authorization policy {row['name']}\n")
        if "ipv4-pool" in row:
            lines.append(f" pool {row['ipv4-pool']}\n")
        if "ipv6-pool" in row:
            lines.append(f" ipv6 pool {row['ipv6-pool']}\n")
        lines.append("!\n")
    return "".join(lines)
