"""Conservative typed projections for documented DNS resolver and forwarding settings."""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass, field

from .model import ConfigError

PROFILES = {"ios", "iosxe", "eos", "vyos"}
_NAME = re.compile(
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*\.?\Z"
)


def _fail(message="Invalid DNS configuration"):
    raise ConfigError(message)


def _address(value):
    if not isinstance(value, str) or "%" in value:
        _fail("Invalid DNS address")
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        _fail("Invalid DNS address")


def _prefix(value):
    if not isinstance(value, str) or "%" in value or not re.fullmatch(r"[^/]+/[0-9]{1,3}", value):
        _fail("Invalid DNS client prefix")
    try:
        return str(ipaddress.ip_network(value, strict=True))
    except ValueError:
        _fail("Invalid DNS client prefix")


def _hostname(value):
    if not isinstance(value, str) or len(value) > 253 or not _NAME.fullmatch(value):
        _fail("Invalid DNS hostname")
    return value.rstrip(".").lower()


def validate(data: dict) -> None:
    if not isinstance(data, dict) or data.get("profile") not in PROFILES:
        _fail()
    profile = data["profile"]
    allowed = {
        "ios": {"profile", "lookup", "server-enabled"},
        "iosxe": {"profile", "lookup", "server-enabled", "dns-host-map"},
        "eos": {"profile", "proxy-enabled"},
        "vyos": {"profile", "forwarding"},
    }[profile]
    if set(data) == {"profile"} or set(data) - allowed:
        _fail("DNS field is outside this profile")
    if "lookup" in data and type(data["lookup"]) is not bool:
        _fail("Invalid DNS lookup state")
    if "server-enabled" in data and (
        profile not in {"ios", "iosxe"} or type(data["server-enabled"]) is not bool
    ):
        _fail("Invalid DNS server state")
    if "proxy-enabled" in data and (profile != "eos" or type(data["proxy-enabled"]) is not bool):
        _fail("Invalid DNS proxy state")

    hosts = data.get("dns-host-map", [])
    if not isinstance(hosts, list) or (hosts and profile != "iosxe"):
        _fail("Static DNS host maps are IOS XE-only")
    host_seen = set()
    for seq, row in enumerate(hosts, 1):
        if not isinstance(row, dict) or set(row) != {"sequence", "name", "address"}:
            _fail("Invalid static DNS host row")
        if row["sequence"] != seq:
            _fail("DNS host sequence must be contiguous")
        name = _hostname(row["name"])
        address = _address(row["address"])
        if name != row["name"] or address != row["address"]:
            _fail("Static DNS values must be canonical")
        if name in host_seen:
            _fail("Duplicate static DNS hostname")
        host_seen.add(name)

    if "forwarding" in data:
        if profile != "vyos":
            _fail("DNS forwarding is VyOS-only")
        forwarding = data["forwarding"]
        if not isinstance(forwarding, dict) or set(forwarding) - {
            "listen-address",
            "allow-from",
            "name-server",
            "no-serve-rfc1918",
        }:
            _fail("Invalid DNS forwarding settings")
        if not forwarding.get("listen-address") or not forwarding.get("allow-from"):
            _fail("VyOS forwarding requires a listener and an allowed client prefix")
        for key in ("listen-address", "allow-from", "name-server"):
            values = forwarding.get(key, [])
            if not isinstance(values, list) or any(not isinstance(v, str) for v in values):
                _fail("Invalid DNS forwarding list")
            if len(values) != len(set(values)):
                _fail("Invalid DNS forwarding list")
            for value in values:
                normalized = _prefix(value) if key == "allow-from" else _address(value)
                if normalized != value:
                    _fail("DNS forwarding values must be canonical")
        listeners = {_address(v) for v in forwarding["listen-address"]}
        upstreams = {_address(v) for v in forwarding.get("name-server", [])}
        if not upstreams or listeners & upstreams:
            _fail("DNS forwarding requires distinct upstream servers")
        if "no-serve-rfc1918" in forwarding and forwarding["no-serve-rfc1918"] is not True:
            _fail("Only explicit no-serve-rfc1918 is modeled")


@dataclass
class Projection:
    platform: str
    config: dict = field(init=False)

    def __post_init__(self):
        if self.platform not in PROFILES:
            _fail("Unsupported DNS profile")
        self.config = {"profile": self.platform}

    def _put(self, key, value):
        if key in self.config and self.config[key] != value:
            _fail("Conflicting DNS settings")
        self.config[key] = value

    def _append(self, key, row):
        rows = self.config.setdefault(key, [])
        if any(
            {k: v for k, v in old.items() if k != "sequence"}
            == {k: v for k, v in row.items() if k != "sequence"}
            for old in rows
        ):
            _fail("Duplicate DNS setting")
        row["sequence"] = len(rows) + 1
        rows.append(row)

    def consume(self, statement) -> bool:
        if statement.parents:
            return False
        line = statement.command
        p = self.platform
        if p in {"ios", "iosxe"}:
            if line in {"ip domain lookup", "no ip domain lookup"}:
                self._put("lookup", line == "ip domain lookup")
                return True
            if line in {"ip dns server", "no ip dns server"}:
                self._put("server-enabled", line == "ip dns server")
                return True
            if p == "iosxe" and line.startswith("ip host"):
                m = re.fullmatch(r"ip host (\S+) (\S+)", line)
                if not m:
                    _fail("Malformed static DNS host command")
                name = _hostname(m[1])
                self._append("dns-host-map", {"name": name, "address": _address(m[2])})
                return True
            return False
        if p == "eos":
            if line in {"ip domain proxy", "no ip domain proxy"}:
                self._put("proxy-enabled", line == "ip domain proxy")
                return True
            return False
        if p == "vyos":
            if not line.startswith("set service dns forwarding "):
                return False
            fields = statement.fields
            prefix = ["set", "service", "dns", "forwarding"]
            if not isinstance(fields, (list, tuple)) or list(fields[:4]) != prefix:
                _fail("Malformed VyOS DNS forwarding command")
            tail = fields[4:]
            if tuple(tail) == ("no-serve-rfc1918",):
                forwarding = self.config.setdefault("forwarding", {})
                if "no-serve-rfc1918" in forwarding:
                    _fail("Duplicate DNS forwarding setting")
                forwarding["no-serve-rfc1918"] = True
                return True
            if len(tail) != 2 or tail[0] not in {"listen-address", "allow-from", "name-server"}:
                _fail("Malformed VyOS DNS forwarding command")
            key = tail[0]
            value = _prefix(tail[1]) if key == "allow-from" else _address(tail[1])
            forwarding = self.config.setdefault("forwarding", {})
            rows = forwarding.setdefault(key, [])
            if value in rows:
                _fail("Duplicate DNS forwarding value")
            rows.append(value)
            return True
        return False

    def data(self):
        if set(self.config) == {"profile"}:
            return None
        validate(self.config)
        return self.config


def render(profile: str, data: dict) -> str:
    validate(data)
    if profile != data["profile"]:
        _fail("DNS profile mismatch")
    lines = []
    p = profile
    if p in {"ios", "iosxe"} and "lookup" in data:
        lines.append("ip domain lookup" if data["lookup"] else "no ip domain lookup")
    if p in {"ios", "iosxe"} and "server-enabled" in data:
        lines.append("ip dns server" if data["server-enabled"] else "no ip dns server")
    if p == "iosxe":
        for row in data.get("dns-host-map", []):
            lines.append(f"ip host {row['name']} {row['address']}")
    if p == "eos" and "proxy-enabled" in data:
        lines.append("ip domain proxy" if data["proxy-enabled"] else "no ip domain proxy")
    if p == "vyos":
        forwarding = data.get("forwarding", {})
        for key in ("listen-address", "allow-from", "name-server"):
            for value in forwarding.get(key, []):
                lines.append(f"set service dns forwarding {key} {value}")
        if forwarding.get("no-serve-rfc1918"):
            lines.append("set service dns forwarding no-serve-rfc1918")
    return "".join(line + "\n" for line in lines)
