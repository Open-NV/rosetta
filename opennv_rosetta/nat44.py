"""Explicit, profile-specific NAT44 mappings with strict packet selection and address families."""

from __future__ import annotations

import re
from bisect import bisect_left
from dataclasses import dataclass, field
from ipaddress import IPv4Address, IPv4Network

from .model import ConfigError, ip, text_value

ROLES = {"ios", "iosxe", "iosxe_sdwan", "nxos"}
POOLS = {"ios", "iosxe", "nxos"}
STATIC = "static-mapping"
_PORT_INTERFACE = re.compile(
    r"(?:Ethernet|FastEthernet|GigabitEthernet|TenGigabitEthernet|TwentyFiveGigE|"
    r"FortyGigabitEthernet|HundredGigE|Port-channel|Vlan|Loopback|BDI)"
    r"[0-9]+(?:/[0-9]+){0,3}(?:\.[0-9]+)?",
    re.IGNORECASE | re.ASCII,
)
DYNAMIC = "dynamic-mapping"
_MAPPING = re.compile(
    r"ip nat inside source (list|route-map) (\S+) (interface|pool) ([A-Za-z-]+ [0-9./]+|\S+)"
    r"(?: vrf (\S+))?( overload)?"
)
POOL = "address-pool"
TIMERS = "translation-timeouts"
# Render the general timer first and preserve explicit protocol overrides.
TIMER_NAMES = (
    "timeout",
    "tcp-timeout",
    "udp-timeout",
    "dns-timeout",
    "icmp-timeout",
    "syn-timeout",
    "finrst-timeout",
)
RULES = "translation-rule"
CGN = "cgn-service"
SONIC_TABLES = {"NAT_GLOBAL", "STATIC_NAT", "STATIC_NAPT", "NAT_POOL", "NAT_BINDINGS"}
DIRECTION = {"nat_type": "direction", "twice_nat_id": "twice-nat-id"}
ATTRIBUTES = {
    ("description",): "description",
    ("source", "address"): "source-address",
    ("destination", "address"): "destination-address",
    ("source", "port"): "source-port",
    ("destination", "port"): "destination-port",
    ("protocol",): "protocol",
    ("inbound-interface", "name"): "inbound-interface",
    ("outbound-interface", "name"): "outbound-interface",
    ("translation", "address"): "translation-address",
    ("translation", "port"): "translation-port",
}


def _check(condition):
    if not condition:
        raise ConfigError("Invalid, conflicting or unsupported NAT44 setting")


def _number(value):
    _check(isinstance(value, str) and re.fullmatch(r"[1-9][0-9]{0,8}", value))
    return int(value)


def _port_spans(text):
    spans = []
    for item in text.split(","):
        first, dash, last = item.partition("-")
        row = {"first": _number(first)}
        if dash:
            row["last"] = _number(last)
        spans.append(row)
    return spans


def _assign(row, key, value):
    _check(key not in row)
    row[key] = value


def _append(data, key, row):
    rows = data.setdefault(key, [])
    if key in (STATIC, DYNAMIC):
        row["position"] = len(rows) + 1
    rows.append(row)
    return True


def _range(value):
    endpoints = value.split("-")
    _check(len(endpoints) in (1, 2))
    for item in endpoints:
        _check(ip(item, family=4) == item)
    if len(endpoints) == 2:
        _check(IPv4Address(endpoints[0]) <= IPv4Address(endpoints[1]))
    return endpoints


def _mapping_options(fields, allowed):
    _check(set(fields) <= set(allowed) | set(DIRECTION))
    return {
        attr: _number(fields[k]) if k == "twice_nat_id" else fields[k]
        for k, attr in DIRECTION.items()
        if k in fields
    }


def route_map_names(statements):
    """Identify NAT selectors even when the route map precedes the NAT rule."""
    return {
        m[2]
        for s in statements
        if not s.parents
        and s.command.startswith("ip nat inside source route-map ")
        and (m := _MAPPING.fullmatch(s.command))
    }


def consume_match(row, command):
    clause = row.setdefault("nat-match", {})
    if m := re.fullmatch(r"match ip address (\S+)", command):
        _check(m[1] != "prefix-list")
        _assign(clause, "access-list", m[1])
    elif m := re.fullmatch(r"match interface ([A-Za-z-]+ [0-9./]+|\S+)", command):
        _assign(clause, "interface", m[1].replace(" ", ""))
    else:
        raise ConfigError("Unsupported NAT44 route-map condition or action")
    return True


@dataclass
class Parser:
    data: dict = field(default_factory=dict)
    rules: dict = field(default_factory=dict)

    def cli(self, os, s):
        line = s.command
        if os == "iosxr":
            return self._xr(s)
        if os == "eos":
            if not s.parents and (m := re.fullmatch(r"ip nat profile (\S+)", line)):
                return _append(self.data, DYNAMIC, {"eos-profile": m[1]})
            if len(s.parents) == 1 and (
                parent := re.fullmatch(r"ip nat profile (\S+)", s.parents[0])
            ):
                m = re.fullmatch(r"ip nat source dynamic access-list (\S+) overload", line)
                _check(m)
                row = self.data[DYNAMIC][-1]
                _check(row["eos-profile"] == parent[1])
                _assign(row, "access-list", m[1])
                row["overload"] = True
                return True
            return False
        if s.parents or os not in ROLES:
            return False
        if os in {"ios", "iosxe"} and (
            m := re.fullmatch(r"ip nat translation (\S+) (never|0|[1-9][0-9]{0,5})", line)
        ):
            _check(m[1] in TIMER_NAMES)
            _assign(
                self.data.setdefault(TIMERS, {}), m[1], "never" if m[2] == "never" else int(m[2])
            )
            return True
        if os in POOLS and (
            m := re.fullmatch(r"ip nat pool (\S+) (\S+) (\S+) (prefix-length|netmask) (\S+)", line)
        ):
            return _append(
                self.data,
                POOL,
                {
                    "name": m[1],
                    "first": m[2],
                    "last": m[3],
                    m[4]: _number(m[5]) if m[4] == "prefix-length" else m[5],
                },
            )
        if m := _MAPPING.fullmatch(line):
            selector = "access-list" if m[1] == "list" else "route-map"
            target = m[4]
            if " " in target:
                target = target.replace(" ", "")
                _check(os == "iosxe" and m[3] == "interface" and _PORT_INTERFACE.fullmatch(target))
            row = {selector: m[2], m[3]: target}
            if m[5]:
                row["vrf"] = m[5]
            if m[6]:
                row["overload"] = True
            return _append(self.data, DYNAMIC, row)
        if os in {"ios", "iosxe"} and (
            m := re.fullmatch(
                r"ip nat inside source static network ([0-9.]+) ([0-9.]+)( ?)/([1-9][0-9]?)"
                r"(?: (extendable|stateless))?",
                line,
            )
        ):
            if os == "iosxe" and not m[3]:
                raise ConfigError(
                    "Separate the IOS XE NAT network prefix from the address with a space"
                )
            row = {
                "local-address": m[1],
                "global-address": m[2],
                "network-prefix-length": int(m[4]),
            }
            if m[5]:
                row[m[5]] = True
            return _append(self.data, STATIC, row)
        if os in POOLS and (
            m := re.fullmatch(r"ip nat inside source static (\S+) (\S+)(?: vrf (\S+))?", line)
        ):
            _check(not m[3] or os == "iosxe")
            row = {"local-address": m[1], "global-address": m[2]}
            if m[3]:
                row["vrf"] = m[3]
            return _append(self.data, STATIC, row)
        if os in {"ios", "iosxe"} and (
            m := re.fullmatch(
                r"ip nat inside source static (tcp|udp) (\S+) (\d+) "
                r"(?:interface ([A-Za-z-]+ ?[0-9./]+)|(\S+)) (\d+)( extendable)?",
                line,
            )
        ):
            row = {
                "protocol": m[1],
                "local-address": m[2],
                "local-port": _number(m[3]),
                "global-port": _number(m[6]),
            }
            if m[4]:
                row["global-interface"] = m[4].replace(" ", "")
            else:
                row["global-address"] = m[5]
            if m[7]:
                row["extendable"] = True
            return _append(self.data, STATIC, row)
        return False

    def _xr(self, s):
        line = s.command
        if not s.parents:
            if m := re.fullmatch(r"service cgn (\S+)", line):
                return _append(self.data, CGN, {"name": m[1]})
            return False
        if not s.parents[0].startswith("service cgn "):
            return False
        _check(self.data.get(CGN))
        row = self.data[CGN][-1]
        _check(s.parents[0] == "service cgn " + row["name"])
        if len(s.parents) == 1:
            if m := re.fullmatch(r"service-location preferred-active (\S+)", line):
                _assign(row, "preferred-active", m[1])
            elif m := re.fullmatch(r"service-type nat44 (\S+)", line):
                _assign(row, "service-type-name", m[1])
            else:
                return False
            return True
        _check(s.parents[1] == "service-type nat44 " + row.get("service-type-name", ""))
        if len(s.parents) == 2 and (m := re.fullmatch(r"inside-vrf (\S+)", line)):
            return _append(row, "vrf-map", {"inside-vrf": m[1]})
        if len(s.parents) not in (3, 4):
            return False
        _check(row.get("vrf-map"))
        entry = row["vrf-map"][-1]
        _check(s.parents[2] == "inside-vrf " + entry["inside-vrf"])
        if len(s.parents) == 4:
            if s.parents[3] != "firewall protocol tcp":
                return False
            m = re.fullmatch(r"sequence-check(?: (0|[1-9][0-9]{0,9}))?", line)
            _check(m and "tcp-sequence-check" in entry and entry["tcp-sequence-check"] is None)
            entry["tcp-sequence-check"] = {"difference-window": int(m[1])} if m[1] else {}
        elif line == "firewall protocol tcp":
            # An unfinished header must fail validation. {} means an explicit bare check.
            _assign(entry, "tcp-sequence-check", None)
        elif line in ("filter-policy", "filter-policy ignore-port"):
            policy = "address-and-port" if line == "filter-policy" else "address-only"
            _assign(entry, "filter-policy", policy)
        elif m := re.fullmatch(
            r"map outside-vrf (\S+)(?: outsideServiceApp (\S+))? address-pool (\S+)", line
        ):
            _assign(entry, "outside-vrf", m[1])
            if m[2]:
                entry["outside-service-app"] = m[2]
            entry["address-pool"] = m[3]
        else:
            return False
        return True

    def vyos(self, words):
        if words[:2] != ("set", "nat"):
            return False
        _check(len(words) >= 6 and words[2] in {"source", "destination"} and words[3] == "rule")
        key = words[2], _number(words[4])
        if len(words) == 6:
            name = words[5]
            _check(name in {"exclude", "disable"})
            value = True
        else:
            name = ATTRIBUTES.get(tuple(words[5:-1]))
            _check(name)
            value = words[-1]
            if name in {"source-port", "destination-port"} and ("," in value or "-" in value):
                name += "-range"
                value = _port_spans(value)
            elif name.endswith("-port"):
                value = _number(value)
        if key not in self.rules:
            self.rules[key] = {"direction": key[0], "number": key[1]}
            _append(self.data, RULES, self.rules[key])
        _assign(self.rules[key], name, value)
        return True

    def sonic(self, table, key, fields):
        if table not in SONIC_TABLES:
            return False
        _check(fields and all(isinstance(v, str) and v for v in fields.values()))
        if table == "NAT_GLOBAL":
            _check(
                key == "Values"
                and set(fields)
                <= {"admin_mode", "nat_timeout", "nat_tcp_timeout", "nat_udp_timeout"}
            )
            _assign(
                self.data,
                "timeouts",
                {
                    k.replace("_", "-"): v if k == "admin_mode" else _number(v)
                    for k, v in fields.items()
                },
            )
            return True
        if table == "NAT_POOL":
            _check("nat_ip" in fields and set(fields) <= {"nat_ip", "nat_port"})
            first, *last = _range(fields["nat_ip"])
            pool = {"name": key, "first": first}
            if last:
                pool["last"] = last[0]
            if "nat_port" in fields:
                pool["ports"] = fields["nat_port"]
            return _append(self.data, POOL, pool)
        if table == "NAT_BINDINGS":
            _check("nat_pool" in fields)
            return _append(
                self.data,
                "binding",
                {"name": key, "pool": fields["nat_pool"], **_mapping_options(fields, {"nat_pool"})},
            )
        _check("local_ip" in fields)
        if table == "STATIC_NAPT":
            parts = key.split("|")
            _check(len(parts) == 3 and parts[1] in {"TCP", "UDP"} and "local_port" in fields)
            row = {
                "global-address": parts[0],
                "protocol": parts[1].lower(),
                "global-port": _number(parts[2]),
                "local-port": _number(fields["local_port"]),
                **_mapping_options(fields, {"local_ip", "local_port"}),
            }
        else:
            row = {"global-address": key, **_mapping_options(fields, {"local_ip"})}
        return _append(self.data, STATIC, {**row, "local-address": fields["local_ip"]})


def _pool(row, sonic):
    _check(ip(row["first"], family=4) == row["first"])
    if "last" in row:
        _range(row["first"] + "-" + row["last"])
    masks = set(row) & {"netmask", "prefix-length"}
    if sonic:
        _check(not masks and re.fullmatch(r"[A-Za-z0-9][-A-Za-z0-9_]{0,31}", row["name"]))
        if "ports" in row:
            bounds = row["ports"].split("-")
            _check(len(bounds) == 2 and 1 <= _number(bounds[0]) < _number(bounds[1]) <= 65535)
    else:
        _check(len(masks) == 1 and "last" in row and "ports" not in row)
        mask = row.get("netmask", row.get("prefix-length"))
        try:
            subnet = IPv4Network(f"{row['first']}/{mask}", strict=False)
        except ValueError:
            raise ConfigError("Invalid NAT pool mask") from None
        _check(IPv4Address(row["last"]) in subnet)
        if "netmask" in row:
            _check(mask == str(subnet.netmask) and subnet.prefixlen > 0)


def _rule(row):
    source = row["direction"] == "source"
    matched = "outbound-interface" if source else "inbound-interface"
    other = "inbound-interface" if source else "outbound-interface"
    _check(matched in row and other not in row)
    if "description" in row:
        text_value(row["description"])
    for f in ("source-address", "destination-address"):
        if f in row:
            addr = row[f]
            _check(ip(addr, "network" if "/" in addr else "host", 4) == addr)
    if any(
        k in row
        for k in (
            "source-port",
            "destination-port",
            "translation-port",
            "source-port-range",
            "destination-port-range",
        )
    ):
        _check("protocol" in row)
    for key in ("source-port-range", "destination-port-range"):
        if key in row:
            spans = row[key]
            _check(len(spans) > 1 or (len(spans) == 1 and "last" in spans[0]))
            previous = 0
            for span in sorted(spans, key=lambda s: s["first"]):
                _check(previous < span["first"])
                previous = span.get("last", span["first"])
    if "exclude" in row:
        _check(
            row["exclude"] is True
            and not (row.keys() & {"translation-address", "translation-port"})
        )
        return
    _check("translation-address" in row)
    if row["translation-address"] == "masquerade":
        _check(source)
    else:
        _range(row["translation-address"])


def _sonic_conflicts(data):
    """Reject contradictory global mappings without expanding IPv4 ranges."""
    groups = {}
    for binding in data.get("binding", []):
        # Only source bindings are supported in the community design.
        _check(binding.get("direction", "snat") == "snat")
        if "twice-nat-id" in binding:
            groups.setdefault(binding["twice-nat-id"], []).append(("snat", None, True))
    static = {}
    for row in data.get(STATIC, []):
        address = IPv4Address(row["global-address"])
        port = row.get("global-port")
        # A whole-address translation and a port translation cannot coexist.
        ports = static.setdefault(address, set())
        _check(not ports or (port is not None and None not in ports))
        ports.add(port)
        if "twice-nat-id" in row:
            groups.setdefault(row["twice-nat-id"], []).append(
                (row.get("direction", "dnat"), row.get("protocol"), False)
            )
    for pair in groups.values():
        _check(len(pair) == 2 and {r[0] for r in pair} == {"snat", "dnat"})
        # The dynamic/static form is ambiguous across design revisions. Only
        # support explicit, compatible static pairs until it has been qualified.
        _check(not any(r[2] for r in pair) and pair[0][1] == pair[1][1])
    for pool in data.get(POOL, []):
        start = IPv4Address(pool["first"])
        end = IPv4Address(pool.get("last", pool["first"]))
        bounds = tuple(map(int, pool["ports"].split("-"))) if "ports" in pool else None
        for address, ports in static.items():
            if start <= address <= end:
                _check(
                    bounds
                    and None not in ports
                    and all(not bounds[0] <= port <= bounds[1] for port in ports)
                )


_EOS_STATIC = re.compile(
    r"ip nat (source|destination) static (\S+)(?: ([0-9]+))?"
    r"(?: access-list (\S+))? (\S+)(?: ([0-9]+))?(?: protocol (tcp|udp))?"
)


def eos_interface(cfg, line):
    match = _EOS_STATIC.fullmatch(line)
    if not match:
        return False
    rules = cfg.setdefault("eos-static-nat", [])
    rule = {
        "position": len(rules) + 1,
        "direction": match[1],
        "original-address": match[2],
        "translated-address": match[5],
    }
    if match[3] or match[6]:
        rule["original-port"] = _number(match[3])
        rule["translated-port"] = _number(match[6])
    if match[4]:
        rule["access-list"] = match[4]
    if match[7]:
        rule["protocol"] = match[7]
    rules.append(rule)
    return True


def _validate_eos_static(interface):
    cfg = interface["config"]
    rules = cfg["eos-static-nat"]
    _check(rules)
    _check(
        re.fullmatch(
            r"(?:Ethernet[0-9]+(?:/[0-9]+){0,2}|(?:Port-Channel|Vlan)[0-9]+)",
            interface["name"],
            re.I | re.ASCII,
        )
    )
    seen = set()
    for position, rule in enumerate(rules, 1):
        _check(rule["position"] == position)
        _check(("original-port" in rule) == ("translated-port" in rule))
        for side in ("original", "translated"):
            address = rule[side + "-address"]
            _check(ip(address, family=4) == address)
        key = (
            rule["direction"],
            rule["original-address"],
            rule.get("original-port"),
            rule.get("protocol"),
            rule.get("access-list"),
        )
        _check(key not in seen)
        seen.add(key)


def eos_interface_lines(cfg):
    for rule in cfg.get("eos-static-nat", []):
        line = f" ip nat {rule['direction']} static {rule['original-address']}"
        if "original-port" in rule:
            line += f" {rule['original-port']}"
        if "access-list" in rule:
            line += " access-list " + rule["access-list"]
        line += " " + rule["translated-address"]
        if "translated-port" in rule:
            line += f" {rule['translated-port']}"
        if "protocol" in rule:
            line += " protocol " + rule["protocol"]
        yield line


def _check_static_networks(rows):
    """Check both address spaces without expanding any network into hosts."""
    if not any("network-prefix-length" in row for row in rows):
        return
    for end in ("local", "global"):
        ranges = []
        for row in rows:
            if end == "global" and "global-interface" in row:
                continue
            if end == "local" and "vrf" in row:
                # Network rules have no inside VRF, so only their public side is shared.
                continue
            try:
                block = IPv4Network((row[end + "-address"], row.get("network-prefix-length", 32)))
            except ValueError as exc:
                raise ConfigError("Expected aligned IPv4 NAT44 networks") from exc
            ranges.append(
                (
                    int(block.network_address),
                    int(block.broadcast_address),
                    "network-prefix-length" in row,
                )
            )
        previous_end = -1
        previous_network = False
        for start, last, network in sorted(ranges):
            # Two single addresses may represent different TCP/UDP ports.
            _check(start > previous_end or not (network or previous_network))
            previous_end = last
            previous_network = network


def validate(device):
    data = device.get("nat44", {})
    os = data.get("profile")
    roles = {
        row["config"]["nat44-role"]["profile"]
        for row in device.get("interfaces", {}).get("interface", [])
        if "nat44-role" in row["config"]
    }
    _check(roles <= ROLES and len(roles) <= 1 and (not roles or not os or os in roles))
    for interface in device.get("interfaces", {}).get("interface", []):
        if "eos-static-nat" in interface["config"]:
            _check(not roles and os in {None, "eos"})
            _validate_eos_static(interface)
    policies = {r["route-map"] for r in data.get(DYNAMIC, []) if "route-map" in r}
    for group in device.get("routing-policy", {}).get("route-map", []):
        for statement in group["statement"]:
            if group["name"] not in policies:
                _check("nat-match" not in statement)
                continue
            _check(set(statement) == {"action", "sequence", "nat-match"})
            clause = statement["nat-match"]
            _check(clause["access-list"] != "prefix-list")
            if "interface" in clause:
                _check(_PORT_INTERFACE.fullmatch(clause["interface"]))
    if "nat44" not in device:
        return
    allowed = {
        "ios": {POOL, STATIC, DYNAMIC, TIMERS},
        "iosxe": {POOL, STATIC, DYNAMIC, TIMERS},
        "iosxe_sdwan": {DYNAMIC},
        "nxos": {POOL, STATIC, DYNAMIC},
        "iosxr": {CGN},
        "eos": {DYNAMIC},
        "vyos": {RULES},
        "sonic": {STATIC, POOL, "binding", "timeouts"},
    }
    _check(
        os in allowed
        and set(data) - {"profile"} <= allowed[os]
        and any(data.get(k) for k in allowed[os])
    )
    if os == "sonic":
        _check("timeouts" not in data or data["timeouts"])
        _check(len(data.get(POOL, [])) <= 16 and len(data.get("binding", [])) <= 16)
    for pool in data.get(POOL, []):
        _pool(pool, os == "sonic")
    for row in data.get("binding", []):
        _check(
            all(re.fullmatch(r"[A-Za-z0-9][-A-Za-z0-9_]{0,31}", row[k]) for k in ("name", "pool"))
        )
    seen = set()
    for pos, row in enumerate(data.get(STATIC, []), 1):
        _check(row["position"] == pos)
        if "vrf" in row:
            _check(
                os == "iosxe"
                and "protocol" not in row
                and row["vrf"].casefold() not in {"overload", "match-in-vrf", "vrf"}
            )
        _check(os == "sonic" or not set(row) & {"direction", "twice-nat-id"})
        mapping = set(row) & {"protocol", "local-port", "global-port"}
        _check(not mapping or (len(mapping) == 3 and os in {"ios", "iosxe", "sonic"}))
        network = "network-prefix-length" in row
        if network:
            _check(
                os in {"ios", "iosxe"}
                and not mapping
                and "vrf" not in row
                and "global-address" in row
                and 1 <= row["network-prefix-length"] <= 32
            )
        if "stateless" in row:
            _check(
                os == "iosxe" and network and row["stateless"] is True and "extendable" not in row
            )
        if "global-interface" in row or "extendable" in row:
            _check(os in {"ios", "iosxe"} and (len(mapping) == 3 or network))
            _check("global-interface" not in row or "extendable" not in row)
        for end in ("local", "global"):
            if end == "global" and "global-interface" in row:
                _check(_PORT_INTERFACE.fullmatch(row["global-interface"]))
                address = row["global-interface"].casefold()
            else:
                address = row[end + "-address"]
                _check(ip(address, family=4) == address)
            identity = (
                end,
                address,
                row.get("protocol"),
                row.get(end + "-port"),
                row.get("vrf") if end == "local" else None,
            )
            _check(identity not in seen)
            seen.add(identity)
    _check_static_networks(data.get(STATIC, []))
    if os == "sonic":
        _sonic_conflicts(data)
    seen = set()
    for pos, row in enumerate(data.get(DYNAMIC, []), 1):
        _check(row["position"] == pos)
        if "route-map" in row:
            _check(os in {"ios", "iosxe"})
            if "interface" in row:
                _check(_PORT_INTERFACE.fullmatch(row["interface"]))
        if "vrf" in row:
            _check(
                os == "iosxe" and row["vrf"].casefold() not in {"overload", "match-in-vrf", "vrf"}
            )
            if "interface" in row:
                _check(_PORT_INTERFACE.fullmatch(row["interface"]))
        if os == "eos":
            _check("eos-profile" in row and row.get("overload"))
            key = row["eos-profile"]
        else:
            _check("eos-profile" not in row)
            if os == "iosxe_sdwan" or "interface" in row:
                _check(os != "nxos" and "interface" in row and row.get("overload"))
            if os == "nxos":
                _check("pool" in row and "overload" not in row)
            key = (row.get("access-list"), row.get("route-map"), row.get("vrf"))
        _check(key not in seen)
        seen.add(key)
    for row in data.get(RULES, []):
        _rule(row)
    for service in data.get(CGN, []):
        for row in service["vrf-map"]:
            if "address-pool" in row:
                _check(ip(row["address-pool"], "network", 4) == row["address-pool"])
            check = row.get("tcp-sequence-check", {})
            if "difference-window" in check:
                _check(type(check["difference-window"]) is int)


def review_route_maps(nat, policy, issues):
    """A different source address may be deliberate, for example a loopback."""
    maps = {group["name"]: group["statement"] for group in policy.get("route-map", [])}
    for rule in nat.get(DYNAMIC, []):
        if "route-map" not in rule:
            continue
        issues.add("nat44-route-map-selection-and-return-path-review-required")
        if "interface" not in rule:
            continue
        for statement in maps.get(rule["route-map"], []):
            output = statement["nat-match"].get("interface")
            if (
                statement["action"] == "permit"
                and output
                and output.casefold() != rule["interface"].casefold()
            ):
                issues.add("nat44-match-and-address-interface-differ-review-required")


def _review_static_vrfs(nat, ports, issues):
    """Check the shared outside table expected by the static VRF examples."""
    scoped = [row for row in nat.get(STATIC, []) if "vrf" in row]
    if not scoped:
        return
    roles = {
        (port["nat44-role"]["side"], port.get("vrf")) for port in ports if "nat44-role" in port
    }
    if any(("inside", row["vrf"]) not in roles for row in scoped):
        issues.add("nat44-static-vrf-inside-interface-review-required")
    if ("outside", None) not in roles:
        issues.add("nat44-static-global-outside-interface-review-required")

    # Whole-address mappings can compete with an interface address, a published
    # service or a pool in use. Keep the input intact for operator review.
    public = {row["global-address"] for row in scoped}
    occupied = {
        address.split("/", 1)[0]
        for port in ports
        if "vrf" not in port
        for address in port.get("address", [])
    }
    occupied.update(
        row["global-address"]
        for row in nat[STATIC]
        if "protocol" in row and "global-address" in row
    )
    used = {row["pool"] for row in nat.get(DYNAMIC, []) if "pool" in row}
    warning = "nat44-static-public-address-overlap-review-required"
    if public & occupied:
        issues.add(warning)
    elif used:
        addresses = sorted(map(IPv4Address, public))
        for pool in nat.get(POOL, []):
            if pool["name"] in used:
                start = bisect_left(addresses, IPv4Address(pool["first"]))
                if start < len(addresses) and addresses[start] <= IPv4Address(pool["last"]):
                    issues.add(warning)
                    break


def _review_static_networks(nat, ports, issues):
    blocks = [
        IPv4Network((row["global-address"], row["network-prefix-length"]))
        for row in nat.get(STATIC, [])
        if "network-prefix-length" in row
    ]
    if not blocks:
        return
    issues.add("nat44-static-network-return-route-review-required")
    occupied = sorted(
        IPv4Address(address.split("/")[0])
        for port in ports
        if "vrf" not in port
        for address in port.get("address", [])
        if ":" not in address
    )
    used = {row.get("pool") for row in nat.get(DYNAMIC, [])}
    pools = [
        (IPv4Address(pool["first"]), IPv4Address(pool["last"]))
        for pool in nat.get(POOL, [])
        if pool["name"] in used
    ]
    for block in blocks:
        index = bisect_left(occupied, block.network_address)
        if (index < len(occupied) and occupied[index] in block) or any(
            first <= block.broadcast_address and block.network_address <= last
            for first, last in pools
        ):
            issues.add("nat44-static-public-address-overlap-review-required")
            return


def review_interfaces(nat, ports, issues):
    """Flag suspect address selection without resolving a dynamic address to a literal."""
    by_name = {port["name"].casefold(): port["config"] for port in ports}
    _review_static_vrfs(nat, by_name.values(), issues)
    _review_static_networks(nat, by_name.values(), issues)
    # An address source can be a loopback, so only an explicit inside role
    # triggers a side warning. Missing names are handled by reference checks.
    for key, leaf, kind in (
        (DYNAMIC, "interface", "overload"),
        (STATIC, "global-interface", "static"),
    ):
        for mapping in nat.get(key, []):
            port = by_name.get(mapping.get(leaf, "").casefold(), {})
            if port.get("nat44-role", {}).get("side") == "inside":
                issues.add(f"nat44-{kind}-uses-inside-address-review-required")
    fixed = {
        (row["global-address"], row["protocol"], row["global-port"])
        for row in nat.get(STATIC, [])
        if "global-address" in row and "protocol" in row
    }
    for row in nat.get(STATIC, []):
        if "global-interface" not in row:
            continue
        port = by_name.get(row["global-interface"].casefold(), {})
        if any(
            (address.split("/", 1)[0], row["protocol"], row["global-port"]) in fixed
            for address in port.get("address", [])
        ):
            issues.add("nat44-interface-and-address-port-overlap-review-required")


def _sonic_options(row):
    return {key: str(row[name]) for key, name in DIRECTION.items() if name in row}


def config_db(data):
    tables = {}
    if "timeouts" in data:
        tables["NAT_GLOBAL"] = {
            "Values": {k.replace("-", "_"): str(v) for k, v in data["timeouts"].items()}
        }
    for pool in data.get(POOL, []):
        row = {"nat_ip": pool["first"] + ("-" + pool["last"] if "last" in pool else "")}
        if "ports" in pool:
            row["nat_port"] = pool["ports"]
        tables.setdefault("NAT_POOL", {})[pool["name"]] = row
    for binding in data.get("binding", []):
        tables.setdefault("NAT_BINDINGS", {})[binding["name"]] = {
            "nat_pool": binding["pool"],
            **_sonic_options(binding),
        }
    for mapping in data.get(STATIC, []):
        table = "STATIC_NAT"
        key = mapping["global-address"]
        fields = {"local_ip": mapping["local-address"], **_sonic_options(mapping)}
        if "protocol" in mapping:
            table = "STATIC_NAPT"
            key += "|" + mapping["protocol"].upper() + "|" + str(mapping["global-port"])
            fields["local_port"] = str(mapping["local-port"])
        tables.setdefault(table, {})[key] = fields
    return tables


def lines(data):
    timers = data.get(TIMERS, {})
    for name in TIMER_NAMES:
        if name in timers:
            yield f"ip nat translation {name} {timers[name]}"
    for row in data.get(POOL, []):
        mask = "netmask" if "netmask" in row else "prefix-length"
        yield f"ip nat pool {row['name']} {row['first']} {row['last']} {mask} {row[mask]}"
    for row in data.get(STATIC, []):
        start = "ip nat inside source static "
        if "network-prefix-length" in row:
            yield (
                start
                + f"network {row['local-address']} {row['global-address']} /{row['network-prefix-length']}"
                + (" extendable" if row.get("extendable") else "")
                + (" stateless" if row.get("stateless") else "")
            )
        elif "protocol" in row:
            target = (
                "interface " + row["global-interface"]
                if "global-interface" in row
                else row["global-address"]
            )
            yield (
                start
                + f"{row['protocol']} {row['local-address']} {row['local-port']} "
                + f"{target} {row['global-port']}"
                + (" extendable" if row.get("extendable") else "")
            )
        else:
            line = start + row["local-address"] + " " + row["global-address"]
            if "vrf" in row:
                line += " vrf " + row["vrf"]
            yield line
    for row in data.get(DYNAMIC, []):
        if "eos-profile" in row:
            yield "ip nat profile " + row["eos-profile"]
            yield " ip nat source dynamic access-list " + row["access-list"] + " overload"
            yield "!"
        else:
            kind = "pool" if "pool" in row else "interface"
            selector = (
                "route-map " + row["route-map"]
                if "route-map" in row
                else "list " + row["access-list"]
            )
            yield (
                f"ip nat inside source {selector} {kind} "
                + row[kind]
                + (" vrf " + row["vrf"] if "vrf" in row else "")
                + (" overload" if row.get("overload") else "")
            )
    for row in data.get(RULES, []):
        prefix = f"set nat {row['direction']} rule {row['number']} "
        for flag in ("disable", "exclude"):
            if row.get(flag):
                yield prefix + flag
        for words, key in ATTRIBUTES.items():
            if key + "-range" in row:
                value = ",".join(
                    str(span["first"]) + ("-" + str(span["last"]) if "last" in span else "")
                    for span in row[key + "-range"]
                )
                yield prefix + " ".join(words) + " " + value
            elif key in row:
                value = str(row[key])
                if key == "description":
                    value = "'" + value + "'"
                yield prefix + " ".join(words) + " " + value
    for service in data.get(CGN, []):
        yield "service cgn " + service["name"]
        if "preferred-active" in service:
            yield " service-location preferred-active " + service["preferred-active"]
        yield " service-type nat44 " + service["service-type-name"]
        for row in service["vrf-map"]:
            yield "  inside-vrf " + row["inside-vrf"]
            if "outside-vrf" in row:
                suffix = (
                    " outsideServiceApp " + row["outside-service-app"]
                    if "outside-service-app" in row
                    else ""
                )
                yield f"   map outside-vrf {row['outside-vrf']}{suffix} address-pool {row['address-pool']}"
            if "filter-policy" in row:
                suffix = " ignore-port" if row["filter-policy"] == "address-only" else ""
                yield "   filter-policy" + suffix
            if "tcp-sequence-check" in row:
                window = row["tcp-sequence-check"].get("difference-window")
                yield "   firewall protocol tcp"
                yield "    sequence-check" + (f" {window}" if window is not None else "")
                yield "   !"
            yield "  !"
        yield " !"
        yield "!"
