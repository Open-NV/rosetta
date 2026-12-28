"""Typed, profile-scoped DHCPv4 server scopes for EOS and VyOS."""

from __future__ import annotations

import ipaddress
import re

from .dhcp_intervals import contains, has_overlap, interval_index
from .model import ConfigError

PROFILES = {"eos", "vyos"}
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,62}\Z", re.ASCII)
_MAC = re.compile(r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}\Z", re.ASCII)
_OPTIONS = {
    "default-router": "ipv4",
    "name-server": "ipv4",
    "domain-name": "name",
    "domain-search": "name",
    "ntp-server": "ipv4",
    "server-identifier": "ipv4",
}


def _fail():
    raise ConfigError("Invalid DHCP scope configuration")


def _uint(value, low, high):
    return type(value) is int and low <= value <= high


def _name(value):
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        _fail()
    return value


def _v4(value):
    if not isinstance(value, str):
        _fail()
    try:
        return str(ipaddress.IPv4Address(value))
    except ValueError:
        _fail()


def _network(value):
    if not isinstance(value, str):
        _fail()
    try:
        network = ipaddress.IPv4Network(value, strict=True)
    except ValueError:
        _fail()
    if str(network) != value or network.prefixlen > 30:
        _fail()
    return str(network)


def _domain(value):
    if not isinstance(value, str) or len(value) > 253:
        _fail()
    if not re.fullmatch(
        r"(?=.{1,253}\Z)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)(?:\.(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?))*",
        value,
        re.ASCII,
    ):
        _fail()
    return value


def _lease(value):
    if not _uint(value, 0, 0xFFFFFFFF):
        _fail()


def _eos_lease(match):
    days, hours, minutes = map(int, match.groups())
    if hours > 23 or minutes > 59:
        _fail()
    return days * 86400 + hours * 3600 + minutes * 60


def _range(start, stop):
    start, stop = _v4(start), _v4(stop)
    if int(ipaddress.IPv4Address(start)) > int(ipaddress.IPv4Address(stop)):
        _fail()
    return {"start": start, "stop": stop}


def _check_subnet(row, profile):
    if not isinstance(row, dict) or not {"prefix"} <= row.keys():
        _fail()
    prefix = _network(row["prefix"])
    net = ipaddress.IPv4Network(prefix)

    def usable(address):
        return net.network_address < ipaddress.IPv4Address(address) < net.broadcast_address

    allowed = {
        "prefix",
        "range",
        "dns-server",
        "default-gateway",
        "lease",
        "name",
        "subnet-id",
        "exclude",
        "option",
        "host",
    }
    if set(row) - allowed:
        _fail()
    if profile == "vyos" and {"dns-server", "default-gateway"} & row.keys():
        _fail()
    if "name" in row:
        _name(row["name"])
    if "subnet-id" in row and not _uint(row["subnet-id"], 1, 4294967294):
        _fail()
    if "lease" in row:
        _lease(row["lease"])
        if profile == "eos" and (not row["lease"] or row["lease"] % 60):
            _fail()
    ranges = row.get("range", [])
    if not isinstance(ranges, list) or (profile == "eos" and len(ranges) > 1):
        _fail()
    for item in ranges:
        if not isinstance(item, dict):
            _fail()
        if profile == "eos":
            if set(item) != {"start", "stop"}:
                _fail()
        elif set(item) != {"id", "start", "stop"} or not _uint(item["id"], 0, 0x7FFFFFFF):
            _fail()
        low, high = _range(item["start"], item["stop"]).values()
        if not usable(low) or not usable(high):
            _fail()
    numeric_ranges = [
        (int(ipaddress.IPv4Address(item["start"])), int(ipaddress.IPv4Address(item["stop"])))
        for item in ranges
    ]
    range_index = interval_index(numeric_ranges)
    starts, ends = range_index
    if any(left_end >= right_start for left_end, right_start in zip(ends, starts[1:])):
        _fail()
    if profile == "eos" and ("range" not in row or len(ranges) != 1):
        _fail()
    for field in ("dns-server", "exclude"):
        values = row.get(field, [])
        if (
            not isinstance(values, list)
            or any(_v4(v) != v for v in values)
            or len(values) != len(set(values))
        ):
            _fail()
        if profile == "eos" and len(values) > 2:
            _fail()
        if field == "exclude" and any(not usable(v) for v in values):
            _fail()
    if "default-gateway" in row and _v4(row["default-gateway"]) != row["default-gateway"]:
        _fail()

    def in_pool(value):
        address = int(ipaddress.IPv4Address(value))
        return contains(range_index, address) and value not in row.get("exclude", [])

    if "default-gateway" in row and (
        not usable(row["default-gateway"]) or in_pool(row["default-gateway"])
    ):
        _fail()
    if profile == "vyos":
        if not ranges or "name" in row:
            _fail()
        options = row.get("option", [])
        if not isinstance(options, list):
            _fail()
        seen = set()
        values_seen = set()
        for position, option in enumerate(options, 1):
            if (
                not isinstance(option, dict)
                or set(option) != {"name", "value", "position"}
                or option["name"] not in _OPTIONS
                or not _uint(option["position"], 1, 65535)
                or option["position"] != position
            ):
                _fail()
            key = option["name"]
            value = option["value"]
            if _OPTIONS[key] == "ipv4":
                value = _v4(value)
                if key == "default-router" and (not usable(value) or in_pool(value)):
                    _fail()
            else:
                value = _domain(value)
            if key not in {"name-server", "domain-search", "ntp-server"} and key in seen:
                _fail()
            seen.add(key)
            if (key, value) in values_seen:
                _fail()
            values_seen.add((key, value))
        hosts = row.get("host", [])
        if not isinstance(hosts, list):
            _fail()
        host_names, macs, ips = set(), set(), set()
        for host in hosts:
            if not isinstance(host, dict) or set(host) != {"name", "mac", "address"}:
                _fail()
            _name(host["name"])
            if not isinstance(host["mac"], str) or not _MAC.fullmatch(host["mac"]):
                _fail()
            if _v4(host["address"]) != host["address"] or not usable(host["address"]):
                _fail()
            if host["name"] in host_names or host["mac"].lower() in macs or host["address"] in ips:
                _fail()
            host_address = int(ipaddress.IPv4Address(host["address"]))
            if contains(range_index, host_address):
                _fail()
            host_names.add(host["name"])
            macs.add(host["mac"].lower())
            ips.add(host["address"])
    elif any(key in row for key in ("subnet-id", "exclude", "option", "host")):
        _fail()


def validate(data: dict) -> None:
    if not isinstance(data, dict) or data.get("profile") not in PROFILES:
        _fail()
    profile = data["profile"]
    if set(data) - {"profile", "subnet", "global", "shared-network"}:
        _fail()
    if profile == "eos":
        if "shared-network" in data:
            _fail()
        global_data = data.get("global", {})
        if not isinstance(global_data, dict) or set(global_data) - {
            "dns-server",
            "domain-name",
            "lease",
        }:
            _fail()
        servers = global_data.get("dns-server", [])
        if not isinstance(servers, list) or len(servers) > 2 or len(servers) != len(set(servers)):
            _fail()
        for server in servers:
            _v4(server)
        if "domain-name" in global_data:
            _domain(global_data["domain-name"])
        if "lease" in global_data:
            _lease(global_data["lease"])
            if not global_data["lease"] or global_data["lease"] % 60:
                _fail()
        subnets = data.get("subnet", [])
        if not isinstance(subnets, list):
            _fail()
        if not subnets and not global_data:
            _fail()
        prefixes = set()
        for subnet in subnets:
            _check_subnet(subnet, profile)
            if subnet["prefix"] in prefixes:
                _fail()
            prefixes.add(subnet["prefix"])
        networks = [
            (int(net.network_address), int(net.broadcast_address))
            for subnet in subnets
            for net in (ipaddress.IPv4Network(subnet["prefix"]),)
        ]
        if has_overlap(networks):
            _fail()
    else:
        if "global" in data or "subnet" in data:
            _fail()
        networks = data.get("shared-network", [])
        if not isinstance(networks, list) or not networks:
            _fail()
        names, subnet_ids, prefixes = set(), set(), set()
        for network in networks:
            if not isinstance(network, dict) or set(network) - {"name", "authoritative", "subnet"}:
                _fail()
            name = _name(network.get("name"))
            if name in names or type(network.get("authoritative", False)) is not bool:
                _fail()
            if network.get("authoritative") is False:
                _fail()
            names.add(name)
            subnets = network.get("subnet")
            if not isinstance(subnets, list) or not subnets:
                _fail()
            for subnet in subnets:
                _check_subnet(subnet, profile)
                if subnet["prefix"] in prefixes or (
                    "subnet-id" in subnet and subnet["subnet-id"] in subnet_ids
                ):
                    _fail()
                prefixes.add(subnet["prefix"])
                if "subnet-id" in subnet:
                    subnet_ids.add(subnet["subnet-id"])
                range_ids = [item["id"] for item in subnet.get("range", [])]
                if len(range_ids) != len(set(range_ids)):
                    _fail()
        networks = [
            (int(net.network_address), int(net.broadcast_address))
            for shared_network in data["shared-network"]
            for subnet in shared_network["subnet"]
            for net in (ipaddress.IPv4Network(subnet["prefix"]),)
        ]
        if has_overlap(networks):
            _fail()


class Projection:
    """Consume only DHCPv4 server configuration for one native profile."""

    def __init__(self, platform: str):
        if platform not in PROFILES:
            raise ConfigError("Unsupported DHCP scope profile")
        self.platform = platform
        self.config = {"profile": platform}
        self._server_seen = False
        self._ipv6_seen = False
        self._subnet_headers = set()
        self._eos_subnets = {}
        self._vyos_networks = {}
        self._vyos_subnets = {}

    def _eos_subnet(self, prefix):
        prefix = _network(prefix)
        if prefix in self._eos_subnets:
            return self._eos_subnets[prefix]
        rows = self.config.setdefault("subnet", [])
        row = {"prefix": prefix}
        rows.append(row)
        self._eos_subnets[prefix] = row
        return row

    def _vyos_network(self, name):
        rows = self.config.setdefault("shared-network", [])
        if name in self._vyos_networks:
            return self._vyos_networks[name]
        row = {"name": name, "subnet": []}
        rows.append(row)
        self._vyos_networks[name] = row
        return row

    def _vyos_subnet(self, network, prefix):
        prefix = _network(prefix)
        network_name = network["name"]
        by_prefix = self._vyos_subnets.setdefault(network_name, {})
        if prefix in by_prefix:
            return by_prefix[prefix]
        rows = network["subnet"]
        row = {"prefix": prefix, "range": []}
        rows.append(row)
        by_prefix[prefix] = row
        return row

    @staticmethod
    def _put(row, key, value):
        if key in row:
            raise ConfigError("Duplicate DHCP scope setting")
        row[key] = value

    def consume(self, statement) -> bool:
        if self.platform == "eos":
            return self._consume_eos(statement)
        return self._consume_vyos(statement)

    def _consume_eos(self, stmt):
        if not hasattr(stmt, "parents"):
            return False
        line, parents = stmt.command, stmt.parents
        if not parents and line == "dhcp server":
            if self._server_seen:
                _fail()
            self._server_seen = True
            return True
        if not parents and line.startswith("dhcp server"):
            _fail()
        if not parents or parents[0] != "dhcp server":
            return False
        if not self._server_seen:
            _fail()
        # Leave IPv6 subtrees for the DHCPv6 projection. Only the parent is shared.
        if len(parents) == 1 and (
            line.startswith("dns server ipv6 ") or (line.startswith("subnet ") and ":" in line)
        ):
            self._ipv6_seen = True
            return False
        if len(parents) > 1 and parents[1].startswith("subnet ") and ":" in parents[1]:
            return False
        if len(parents) == 1:
            if m := re.fullmatch(r"subnet ([0-9.]+/[0-9]+)", line):
                if m[1] in self._subnet_headers:
                    _fail()
                self._subnet_headers.add(m[1])
                self._eos_subnet(m[1])
                return True
            if line.startswith("subnet "):
                _fail()
        if len(parents) == 1:
            g = self.config.setdefault("global", {})
            if m := re.fullmatch(r"dns server ipv4 ([0-9.]+)(?: ([0-9.]+))?", line):
                values = [_v4(m[1])] + ([_v4(m[2])] if m[2] else [])
                existing = g.setdefault("dns-server", [])
                if len(existing) + len(values) > 2 or set(existing) & set(values):
                    _fail()
                existing.extend(values)
                return True
            if m := re.fullmatch(r"dns domain name ipv4 (\S+)", line):
                self._put(g, "domain-name", _domain(m[1]))
                return True
            if m := re.fullmatch(
                r"lease time ipv4 ([0-9]{1,10}) days ([0-9]{1,2}) hours ([0-9]{1,2}) minutes",
                line,
                re.ASCII,
            ):
                seconds = _eos_lease(m)
                _lease(seconds)
                self._put(g, "lease", seconds)
                return True
            if line.startswith(("dns ", "lease ", "disabled", "vendor-option", "tftp ")):
                _fail()
            _fail()
        if len(parents) >= 2 and (m := re.fullmatch(r"subnet ([0-9.]+/[0-9]+)", parents[1])):
            row = self._eos_subnet(m[1])
            if len(parents) == 2:
                if m := re.fullmatch(r"name (\S+)", line):
                    self._put(row, "name", _name(m[1]))
                    return True
                if m := re.fullmatch(r"range ([0-9.]+) ([0-9.]+)", line):
                    if "range" in row:
                        _fail()
                    row["range"] = [_range(m[1], m[2])]
                    return True
                if m := re.fullmatch(r"dns server(?: ipv4)? ([0-9.]+)(?: ([0-9.]+))?", line):
                    values = [_v4(m[1])] + ([_v4(m[2])] if m[2] else [])
                    existing = row.setdefault("dns-server", [])
                    if len(existing) + len(values) > 2 or set(existing) & set(values):
                        _fail()
                    existing.extend(values)
                    return True
                if m := re.fullmatch(r"default-gateway ([0-9.]+)", line):
                    self._put(row, "default-gateway", _v4(m[1]))
                    return True
                if m := re.fullmatch(
                    r"lease time ipv4 ([0-9]{1,10}) days ([0-9]{1,2}) hours ([0-9]{1,2}) minutes",
                    line,
                    re.ASCII,
                ):
                    seconds = _eos_lease(m)
                    _lease(seconds)
                    self._put(row, "lease", seconds)
                    return True
                if line.startswith(
                    ("range ", "dns ", "default-gateway", "lease ", "tftp ", "reservations")
                ):
                    _fail()
            _fail()
        _fail()

    def _consume_vyos(self, stmt):
        if not hasattr(stmt, "fields") or not isinstance(stmt.fields, tuple):
            return False
        w = stmt.fields
        if len(w) < 3 or w[0] != "set" or w[1:3] != ("service", "dhcp-server"):
            return False
        if len(w) < 4:
            _fail()
        if w[3] != "shared-network-name":
            _fail()
        if len(w) < 5:
            _fail()
        name = _name(w[4])
        row = self._vyos_network(name)
        tail = w[5:]
        if tail == ("authoritative",):
            self._put(row, "authoritative", True)
            return True
        if len(tail) >= 4 and tail[0] == "subnet":
            prefix = _network(tail[1])
            sub = self._vyos_subnet(row, prefix)
            rest = tail[2:]
            if rest[:1] == ("subnet-id",):
                if len(rest) != 2 or not re.fullmatch(r"(?:0|[1-9][0-9]{0,9})", rest[1], re.ASCII):
                    _fail()
                value = int(rest[1])
                self._put(sub, "subnet-id", value)
                return True
            if rest[:1] == ("range",):
                if (
                    len(rest) != 4
                    or not re.fullmatch(r"(?:0|[1-9][0-9]{0,9})", rest[1], re.ASCII)
                    or rest[2] not in {"start", "stop"}
                ):
                    _fail()
                ident, field, address = int(rest[1]), rest[2], _v4(rest[3])
                ranges = sub["range"]
                item = next((x for x in ranges if x["id"] == ident), None)
                if item is None:
                    item = {"id": ident}
                    ranges.append(item)
                self._put(item, field, address)
                return True
            if rest[:1] == ("exclude",) and len(rest) == 2:
                value = _v4(rest[1])
                sub.setdefault("exclude", []).append(value)
                return True
            if (
                rest[:1] == ("lease",)
                and len(rest) == 2
                and re.fullmatch(r"(?:0|[1-9][0-9]{0,9})", rest[1], re.ASCII)
            ):
                self._put(sub, "lease", int(rest[1]))
                return True
            if rest[:1] == ("option",) and len(rest) == 3:
                key = rest[1]
                if key not in _OPTIONS:
                    _fail()
                value = rest[2]
                options = sub.setdefault("option", [])
                if key not in {"name-server", "domain-search", "ntp-server"} and any(
                    x["name"] == key for x in options
                ):
                    _fail()
                if any(x["name"] == key and x["value"] == value for x in options):
                    _fail()
                option = {"position": len(options) + 1, "name": key, "value": value}
                options.append(option)
                return True
            if rest[:1] == ("static-mapping",):
                if len(rest) not in {4}:
                    _fail()
                host_name, field, value = rest[1], rest[2], rest[3]
                if field not in {"mac", "ip-address"}:
                    _fail()
                host_name = _name(host_name)
                hosts = sub.setdefault("host", [])
                host = next((x for x in hosts if x["name"] == host_name), None)
                if host is None:
                    host = {"name": host_name}
                    hosts.append(host)
                key = "mac" if field == "mac" else "address"
                self._put(host, key, value if key == "mac" else _v4(value))
                return True
        _fail()

    def data(self):
        if not self.config.get("subnet") and not self.config.get("shared-network"):
            if not self.config.get("global"):
                if self._server_seen and not self._ipv6_seen:
                    _fail()
                return None
        validate(self.config)
        return self.config


def render(platform: str, data: dict) -> str:
    if platform not in PROFILES:
        raise ConfigError("Unsupported DHCP scope profile")
    validate(data)
    if data["profile"] != platform:
        raise ConfigError("DHCP scope profile mismatch")
    lines = []
    if platform == "eos":
        lines.append("dhcp server")
        g = data.get("global", {})
        if g.get("dns-server"):
            lines.append("   dns server ipv4 " + " ".join(g["dns-server"]))
        if "domain-name" in g:
            lines.append("   dns domain name ipv4 " + g["domain-name"])
        if "lease" in g:
            days, rem = divmod(g["lease"], 86400)
            hours, rem = divmod(rem, 3600)
            minutes = rem // 60
            lines.append(f"   lease time ipv4 {days} days {hours} hours {minutes} minutes")
        for subnet in data.get("subnet", []):
            lines.append(f"   subnet {subnet['prefix']}")
            if "name" in subnet:
                lines.append(f"      name {subnet['name']}")
            item = subnet["range"][0]
            lines.append(f"      range {item['start']} {item['stop']}")
            if subnet.get("dns-server"):
                lines.append("      dns server " + " ".join(subnet["dns-server"]))
            if "default-gateway" in subnet:
                lines.append(f"      default-gateway {subnet['default-gateway']}")
            if "lease" in subnet:
                days, rem = divmod(subnet["lease"], 86400)
                hours, rem = divmod(rem, 3600)
                minutes = rem // 60
                lines.append(f"      lease time ipv4 {days} days {hours} hours {minutes} minutes")
    else:
        for network in data["shared-network"]:
            head = f"set service dhcp-server shared-network-name {network['name']}"
            if network.get("authoritative"):
                lines.append(head + " authoritative")
            for subnet in network["subnet"]:
                sub = f"{head} subnet {subnet['prefix']}"
                if "subnet-id" in subnet:
                    lines.append(f"{sub} subnet-id {subnet['subnet-id']}")
                if "lease" in subnet:
                    lines.append(f"{sub} lease {subnet['lease']}")
                for item in subnet.get("range", []):
                    lines.append(f"{sub} range {item['id']} start {item['start']}")
                    lines.append(f"{sub} range {item['id']} stop {item['stop']}")
                for value in subnet.get("exclude", []):
                    lines.append(f"{sub} exclude {value}")
                for option in subnet.get("option", []):
                    lines.append(f"{sub} option {option['name']} {option['value']}")
                for host in subnet.get("host", []):
                    lines.append(f"{sub} static-mapping {host['name']} mac {host['mac']}")
                    lines.append(
                        f"{sub} static-mapping {host['name']} ip-address {host['address']}"
                    )
    return "".join(line + "\n" for line in lines)
