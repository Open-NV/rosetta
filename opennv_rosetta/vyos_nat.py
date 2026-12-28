"""Explicit rolling VyOS NAT64 and deterministic carrier-grade NAT configuration."""

import re
import shlex
from heapq import heappop, heappush
from ipaddress import IPv4Address, IPv4Network, IPv6Network

from .model import ConfigError, ip, text_value

PROFILES = {"vyos"}
PROTOCOLS = {"tcp", "udp", "icmp"}
POOL_NAME = re.compile(r"[-_a-zA-Z0-9][a-zA-Z0-9_.+-]{0,127}")


def _check(condition):
    if not condition:
        raise ConfigError("Invalid or conflicting VyOS NAT64 or CGNAT configuration")


def _bounded(value, low, high):
    _check(type(value) is int and low <= value <= high)
    return value


def _number(value, high=999999):
    _check(isinstance(value, str) and re.fullmatch(r"[1-9][0-9]{0,9}", value))
    return _bounded(int(value), 1, high)


def _put(row, key, value):
    _check(key not in row)
    row[key] = value


def _name(value):
    _check(isinstance(value, str) and POOL_NAME.fullmatch(value))
    return value


def _ports(value, *, require_range=False):
    _check(isinstance(value, str))
    match = re.fullmatch(r"([1-9][0-9]{0,4})(?:-([1-9][0-9]{0,4}))?", value)
    _check(match and (not require_range or match[2] is not None))
    first, last = int(match[1]), int(match[2] or match[1])
    _check(1 <= first <= last <= 65535)
    return first, last


def _ipv4_bounds(value, *, allow_address=False, allow_range=False):
    _check(isinstance(value, str))
    if "/" in value:
        _check(ip(value, "network", 4) == value)
        block = IPv4Network(value)
        return int(block.network_address), int(block.broadcast_address)
    if "-" in value and allow_range:
        items = value.split("-")
        _check(len(items) == 2 and all(ip(item, family=4) == item for item in items))
        first, last = map(lambda item: int(IPv4Address(item)), items)
        _check(first <= last)
        return first, last
    _check(allow_address and ip(value, family=4) == value)
    point = int(IPv4Address(value))
    return point, point


def _port_mask(first, last):
    return ((1 << (last - first + 1)) - 1) << first


def _check_allocations(allocations):
    """Sweep inclusive address ranges, tracking ports in a bounded 65536-bit set."""
    expiry = []
    occupied = 0
    for (start, end), (low, high) in sorted(allocations):
        # Before each insertion all active ranges cover start, so their
        # ports are disjoint. We can remove each expired interval once.
        while expiry and expiry[0][0] < start:
            _, left, right = heappop(expiry)
            occupied ^= _port_mask(left, right)
        ports = _port_mask(low, high)
        _check(not occupied & ports)
        occupied |= ports
        heappush(expiry, (end, low, high))


def _rows(data, key, fields, required, index):
    rows = data.get(key)
    _check(isinstance(rows, list) and rows)
    indexed = {}
    for row in rows:
        _check(isinstance(row, dict) and required <= row.keys() <= fields)
        identifier = row[index]
        _check(isinstance(identifier, (str, int)) and identifier not in indexed)
        indexed[identifier] = row
    return indexed


def _optional_metadata(row):
    if "description" in row:
        text_value(row["description"])
        _check(len(row["description"]) <= 128)
    if "disabled" in row:
        _check(row["disabled"] is True)


def _nat64(data):
    _check(isinstance(data, dict) and set(data) == {"nat64-rule"})
    rules = _rows(
        data,
        "nat64-rule",
        {"number", "source-prefix", "mark", "description", "disabled", "nat64-pool"},
        {"number", "source-prefix", "nat64-pool"},
        "number",
    )
    # VyOS generates Jool netfilter instances, of which only one is supported
    # per network namespace. The model has no namespace selector.
    _check(len(rules) == 1)
    for row in rules.values():
        _bounded(row["number"], 1, 999999)
        _optional_metadata(row)
        prefix = row["source-prefix"]
        _check(ip(prefix, "network", 6) == prefix)
        network = IPv6Network(prefix)
        _check(network.prefixlen == 96 and network.network_address.packed[8] == 0)
        if "mark" in row:
            _bounded(row["mark"], 1, 2147483647)
        pools = _rows(
            row,
            "nat64-pool",
            {"number", "address", "port-range", "protocol", "description", "disabled"},
            {"number", "address", "port-range"},
            "number",
        )
        active = []
        for pool in pools.values():
            _bounded(pool["number"], 1, 999999)
            _optional_metadata(pool)
            addresses = _ipv4_bounds(pool["address"], allow_address=True)
            ports = _ports(pool["port-range"])
            protocols = pool.get("protocol")
            if protocols is not None:
                _check(
                    isinstance(protocols, list)
                    and protocols
                    and all(isinstance(value, str) and value in PROTOCOLS for value in protocols)
                    and protocols == sorted(set(protocols))
                )
            if not pool.get("disabled"):
                active.append((addresses, ports, set(protocols or PROTOCOLS)))
        for protocol in PROTOCOLS:
            _check_allocations(
                (bounds, ports) for bounds, ports, protocols in active if protocol in protocols
            )


def _cgnat(data):
    _check(
        isinstance(data, dict)
        and {"internal-pool", "external-pool", "cgnat-rule"}
        <= data.keys()
        <= {"log-allocation", "internal-pool", "external-pool", "cgnat-rule"}
    )
    if "log-allocation" in data:
        _check(data["log-allocation"] is True)
    internal = _rows(
        data,
        "internal-pool",
        {"name", "internal-range"},
        {"name", "internal-range"},
        "name",
    )
    external = _rows(
        data,
        "external-pool",
        {"name", "external-range", "external-port-range", "per-user-port-limit"},
        {"name", "external-range"},
        "name",
    )
    rules = _rows(
        data,
        "cgnat-rule",
        {"number", "source-pool", "translation-pool"},
        {"number", "source-pool", "translation-pool"},
        "number",
    )
    inside_bounds = {}
    outside_bounds = {}
    for name, row in internal.items():
        _name(name)
        ranges = row["internal-range"]
        _check(
            isinstance(ranges, list) and ranges and all(isinstance(value, str) for value in ranges)
        )
        _check(len(set(ranges)) == len(ranges))
        inside_bounds[name] = [_ipv4_bounds(value, allow_range=True) for value in ranges]
    for name, row in external.items():
        _name(name)
        ranges = _rows(row, "external-range", {"range", "sequence"}, {"range"}, "range")
        outside_bounds[name] = []
        for value, entry in ranges.items():
            outside_bounds[name].append(_ipv4_bounds(value, allow_range=True))
            if "sequence" in entry:
                _bounded(entry["sequence"], 1, 999999)
        _ports(row.get("external-port-range", "1024-65535"), require_range=True)
        _bounded(row.get("per-user-port-limit", 2000), 1, 65535)

    used_inside = set()
    used_outside = set()
    allocated_ports = {}
    for row in rules.values():
        _bounded(row["number"], 1, 999999)
        source = _name(row["source-pool"])
        target = _name(row["translation-pool"])
        _check(source in internal and source not in used_inside)
        _check(target in external and target not in used_outside)
        used_inside.add(source)
        used_outside.add(target)
        port_range = _ports(
            external[target].get("external-port-range", "1024-65535"), require_range=True
        )
        allocated_ports[target] = port_range
        per_user = external[target].get("per-user-port-limit", 2000)
        ports_per_address = port_range[1] - port_range[0] + 1
        subscriber_count = sum(last - first + 1 for first, last in inside_bounds[source])
        address_count = sum(last - first + 1 for first, last in outside_bounds[target])
        _check(subscriber_count <= address_count * (ports_per_address // per_user))

    # Upstream CGNAT allocates deterministic address/port blocks from all
    # configured addresses, including each prefix's endpoint addresses.
    # All inside addresses reserve the full port space. External pools
    # may share addresses only when their external ports are disjoint.
    allocations = [(bounds, (1, 65535)) for name in used_inside for bounds in inside_bounds[name]]
    allocations.extend(
        (bounds, allocated_ports[name]) for name in used_outside for bounds in outside_bounds[name]
    )
    _check_allocations(allocations)


def validate(data):
    _check(
        isinstance(data, dict)
        and data.get("profile") == "vyos"
        and 1 < len(data)
        and data.keys() <= {"profile", "nat64", "cgnat"}
    )
    if "nat64" in data:
        _nat64(data["nat64"])
    if "cgnat" in data:
        _cgnat(data["cgnat"])


class Projection:
    def __init__(self, profile):
        _check(profile == "vyos")
        self.profile = profile
        self.nat64_rules = {}
        self.nat64_pools = {}
        self.cgnat_rules = {}
        self.internal = {}
        self.external = {}
        self.external_ranges = {}
        self.log_allocation = False

    def consume(self, stmt):
        words = stmt.fields
        if words[1:2] == ("nat64",):
            _check(words[0] == "set")
            self._nat64(words[2:])
            return True
        if words[1:3] == ("nat", "cgnat"):
            _check(words[0] == "set")
            self._cgnat(words[3:])
            return True
        return False

    def _nat64(self, words):
        match words:
            case ("source", "rule", value, *tail):
                number = _number(value)
                row = self.nat64_rules.setdefault(number, {"number": number})
                match tail:
                    case ["source", "prefix", prefix]:
                        _put(row, "source-prefix", ip(prefix, "network", 6))
                    case ["match", "mark", value]:
                        _put(row, "mark", _number(value, 2147483647))
                    case ["description", value]:
                        _put(row, "description", text_value(value))
                    case ["disable"]:
                        _put(row, "disabled", True)
                    case ["translation", "pool", value, *rest]:
                        pool_number = _number(value)
                        pool = self.nat64_pools.setdefault(number, {}).setdefault(
                            pool_number, {"number": pool_number}
                        )
                        match rest:
                            case ["address", value]:
                                _ipv4_bounds(value, allow_address=True)
                                _put(pool, "address", value)
                            case ["port", value]:
                                _ports(value)
                                _put(pool, "port-range", value)
                            case ["protocol", ("tcp" | "udp" | "icmp") as protocol]:
                                protocols = pool.setdefault("protocol", [])
                                _check(protocol not in protocols)
                                protocols.append(protocol)
                                protocols.sort()
                            case ["description", value]:
                                _put(pool, "description", text_value(value))
                            case ["disable"]:
                                _put(pool, "disabled", True)
                            case _:
                                _check(False)
                    case _:
                        _check(False)
            case _:
                _check(False)

    def _cgnat(self, words):
        match words:
            case ("log-allocation",):
                _check(not self.log_allocation)
                self.log_allocation = True
            case ("pool", "internal", name, "range", value):
                row = self.internal.setdefault(_name(name), {"name": name, "internal-range": []})
                _ipv4_bounds(value, allow_range=True)
                _check(value not in row["internal-range"])
                row["internal-range"].append(value)
            case ("pool", "external", name, *tail):
                row = self.external.setdefault(_name(name), {"name": name})
                match tail:
                    case ["range", value, *rest]:
                        _ipv4_bounds(value, allow_range=True)
                        ranges = self.external_ranges.setdefault(name, {})
                        _check(value not in ranges)
                        entry = {"range": value}
                        match rest:
                            case []:
                                pass
                            case ["seq", sequence]:
                                entry["sequence"] = _number(sequence)
                            case _:
                                _check(False)
                        ranges[value] = entry
                    case ["external-port-range", value]:
                        _ports(value, require_range=True)
                        _put(row, "external-port-range", value)
                    case ["per-user-limit", "port", value]:
                        _put(row, "per-user-port-limit", _number(value, 65535))
                    case _:
                        _check(False)
            case ("rule", value, ("source" | "translation") as side, "pool", name):
                number = _number(value)
                row = self.cgnat_rules.setdefault(number, {"number": number})
                _put(row, f"{side}-pool", _name(name))
            case _:
                _check(False)

    def data(self):
        result = {"profile": self.profile}
        if self.nat64_rules:
            for number, pools in self.nat64_pools.items():
                self.nat64_rules[number]["nat64-pool"] = list(pools.values())
            result["nat64"] = {"nat64-rule": list(self.nat64_rules.values())}
        if self.internal or self.external or self.cgnat_rules or self.log_allocation:
            for name, ranges in self.external_ranges.items():
                self.external[name]["external-range"] = list(ranges.values())
            result["cgnat"] = {
                "internal-pool": list(self.internal.values()),
                "external-pool": list(self.external.values()),
                "cgnat-rule": list(self.cgnat_rules.values()),
            }
            if self.log_allocation:
                result["cgnat"]["log-allocation"] = True
        if len(result) == 1:
            return None
        validate(result)
        return result


def _metadata_lines(base, row):
    if "description" in row:
        yield f"{base} description {shlex.quote(row['description'])}"
    if row.get("disabled"):
        yield f"{base} disable"


def render(profile, data):
    _check(profile == "vyos")
    validate(data)
    lines = []
    for row in data.get("nat64", {}).get("nat64-rule", []):
        base = f"set nat64 source rule {row['number']}"
        lines.extend(_metadata_lines(base, row))
        lines.append(f"{base} source prefix {row['source-prefix']}")
        if "mark" in row:
            lines.append(f"{base} match mark {row['mark']}")
        for pool in row["nat64-pool"]:
            stem = f"{base} translation pool {pool['number']}"
            lines.extend(_metadata_lines(stem, pool))
            lines.append(f"{stem} address {pool['address']}")
            lines.append(f"{stem} port {pool['port-range']}")
            for protocol in pool.get("protocol", []):
                lines.append(f"{stem} protocol {protocol}")
    cgnat = data.get("cgnat", {})
    for row in cgnat.get("internal-pool", []):
        base = f"set nat cgnat pool internal {row['name']}"
        for value in row["internal-range"]:
            lines.append(f"{base} range {value}")
    for row in cgnat.get("external-pool", []):
        base = f"set nat cgnat pool external {row['name']}"
        if "external-port-range" in row:
            lines.append(f"{base} external-port-range {row['external-port-range']}")
        if "per-user-port-limit" in row:
            lines.append(f"{base} per-user-limit port {row['per-user-port-limit']}")
        for entry in row["external-range"]:
            line = f"{base} range {entry['range']}"
            if "sequence" in entry:
                line += f" seq {entry['sequence']}"
            lines.append(line)
    for row in cgnat.get("cgnat-rule", []):
        base = f"set nat cgnat rule {row['number']}"
        lines.append(f"{base} source pool {row['source-pool']}")
        lines.append(f"{base} translation pool {row['translation-pool']}")
    if cgnat.get("log-allocation"):
        lines.append("set nat cgnat log-allocation")
    return "\n".join(lines) + "\n"
