"""Conservative typed projections for documented DNS resolver and forwarding settings."""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass, field

from .model import ConfigError

PROFILES = {"ios", "iosxe", "eos", "nxos", "vyos"}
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


def _vrf(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}", value):
        _fail("Invalid DNS lookup VRF")
    return value


def _source_interface(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"(?:Ethernet[0-9]+(?:/[0-9]+){0,2}|Management[0-9]+|Loopback[0-9]+|Port-Channel[0-9]+|Vlan[0-9]+)",
        value,
        re.IGNORECASE,
    ):
        _fail("Invalid DNS lookup source interface")
    return value


def _family(value):
    try:
        return "ipv4" if ipaddress.ip_address(value).version == 4 else "ipv6"
    except (ValueError, TypeError):
        _fail("Invalid DNS address family")


def validate(data: dict) -> None:
    if not isinstance(data, dict) or data.get("profile") not in PROFILES:
        _fail()
    profile = data["profile"]
    allowed = {
        "ios": {"profile", "lookup", "server-enabled"},
        "iosxe": {"profile", "lookup", "server-enabled", "dns-host-map"},
        "eos": {"profile", "proxy-enabled", "static-host", "lookup-source"},
        "nxos": {"profile", "static-host"},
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

    static_hosts = data.get("static-host", [])
    if not isinstance(static_hosts, list) or (static_hosts and profile not in {"eos", "nxos"}):
        _fail("Static DNS hosts are EOS and NX-OS-only")
    static_seen = set()
    for row in static_hosts:
        if not isinstance(row, dict) or set(row) != {"family", "name", "address"}:
            _fail("Invalid static DNS host row")
        family = row["family"]
        name = _hostname(row["name"])
        addresses = row["address"]
        if family not in {"ipv4", "ipv6"} or name != row["name"]:
            _fail("Static DNS host values must be canonical")
        if (
            not isinstance(addresses, list)
            or not addresses
            or (profile == "nxos" and len(addresses) > 6)
        ):
            _fail("Invalid static DNS host address list")
        key = (family, name)
        if key in static_seen:
            _fail("Duplicate static DNS host")
        static_seen.add(key)
        normalized = [_address(address) for address in addresses]
        if normalized != addresses or any(_family(address) != family for address in addresses):
            _fail("Static DNS addresses do not match their family")
        if len(set(addresses)) != len(addresses):
            _fail("Duplicate static DNS host address")

    lookup_sources = data.get("lookup-source", [])
    if not isinstance(lookup_sources, list) or (lookup_sources and profile != "eos"):
        _fail("DNS lookup source is EOS-only")
    seen_vrfs = set()
    for row in lookup_sources:
        if not isinstance(row, dict) or set(row) != {"vrf", "interface"}:
            _fail("Invalid DNS lookup source row")
        vrf = _vrf(row["vrf"])
        interface = _source_interface(row["interface"])
        if vrf != row["vrf"] or interface != row["interface"] or vrf in seen_vrfs:
            _fail("Duplicate or noncanonical DNS lookup source")
        seen_vrfs.add(vrf)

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

    def _append_static_host(self, family, name, addresses):
        rows = self.config.setdefault("static-host", [])
        row = next(
            (item for item in rows if item["family"] == family and item["name"] == name), None
        )
        if row is None:
            rows.append({"family": family, "name": name, "address": list(addresses)})
            return
        if any(address in row["address"] for address in addresses):
            _fail("Duplicate static DNS host address")
        if self.platform == "nxos" and len(row["address"]) + len(addresses) > 6:
            _fail("NX-OS static DNS host exceeds six addresses")
        row["address"].extend(addresses)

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
            if line.startswith(("ip host ", "ipv6 host ")):
                m = re.fullmatch(r"(ip|ipv6) host (\S+) (.+)", line)
                if not m:
                    _fail("Malformed static DNS host command")
                family = "ipv4" if m[1] == "ip" else "ipv6"
                name = _hostname(m[2])
                addresses = [_address(value) for value in m[3].split()]
                if not addresses or any(_family(value) != family for value in addresses):
                    _fail("Static DNS addresses do not match command family")
                self._append_static_host(family, name, addresses)
                return True
            if line.startswith("ip domain lookup"):
                m = re.fullmatch(r"ip domain lookup(?: vrf (\S+))? source-interface (\S+)", line)
                if not m:
                    _fail("Malformed DNS lookup source command")
                vrf = _vrf(m[1] or "default")
                interface = _source_interface(m[2])
                rows = self.config.setdefault("lookup-source", [])
                if any(row["vrf"] == vrf for row in rows):
                    _fail("Duplicate DNS lookup source")
                rows.append({"vrf": vrf, "interface": interface})
                return True
            if line in {"ip domain proxy", "no ip domain proxy"}:
                self._put("proxy-enabled", line == "ip domain proxy")
                return True
            return False
        if p == "nxos":
            if line.startswith("ip host "):
                m = re.fullmatch(r"ip host (\S+) (.+)", line)
                if not m:
                    _fail("Malformed static DNS host command")
                name = _hostname(m[1])
                addresses = [_address(value) for value in m[2].split()]
                if not addresses or len(addresses) > 6:
                    _fail("NX-OS static DNS hosts require one to six addresses")
                families = {_family(value) for value in addresses}
                if len(families) != 1:
                    _fail("NX-OS static DNS host command cannot mix address families")
                self._append_static_host(families.pop(), name, addresses)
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
    if p in {"eos", "nxos"}:
        for row in data.get("static-host", []):
            command = "ipv6 host" if row["family"] == "ipv6" and p == "eos" else "ip host"
            lines.append(f"{command} {row['name']} {' '.join(row['address'])}")
    if p == "eos":
        for row in data.get("lookup-source", []):
            vrf = "" if row["vrf"] == "default" else f" vrf {row['vrf']}"
            lines.append(f"ip domain lookup{vrf} source-interface {row['interface']}")
    if p == "vyos":
        forwarding = data.get("forwarding", {})
        for key in ("listen-address", "allow-from", "name-server"):
            for value in forwarding.get(key, []):
                lines.append(f"set service dns forwarding {key} {value}")
        if forwarding.get("no-serve-rfc1918"):
            lines.append("set service dns forwarding no-serve-rfc1918")
    return "".join(line + "\n" for line in lines)
