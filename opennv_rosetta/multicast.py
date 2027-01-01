"""Profile-specific multicast routing, receiver membership and discovery."""

from __future__ import annotations

import re
from ipaddress import ip_address, ip_network

from .model import ConfigError, ip, text_value
from .policy import decimal
from .sdwan import is_service_vpn

IOS = {"ios", "iosxe"}
EDGE = IOS | {"eos", "nxos"}
PROFILES = EDGE | {"iosxr", "iosxe_sdwan", "vyos"}
QUERIER = {
    "address": "querier-address",
    "max-response-time": "querier-max-response-time",
    "query-interval": "querier-query-interval",
    "tcn query count": "querier-tcn-count",
    "tcn query interval": "querier-tcn-interval",
    "timer expiry": "querier-expiry",
    "version": "querier-version",
}
VY_TIMERS = {"join-prune-interval", "keep-alive-timer", "register-suppress-time", "packets"}
VY_LISTENER = {
    "ipv4": {
        "version": "version",
        "query-interval": "query-interval",
        "query-max-response-time": "response-deciseconds",
    },
    "ipv6": {
        "version": "version",
        "interval": "query-interval",
        "max-response-time": "response-milliseconds",
        "last-member-query-count": "last-member-count",
        "last-member-query-interval": "last-member-milliseconds",
    },
}


_ETHERNET_NAMES = {
    name.lower(): name
    for name in (
        "FastEthernet",
        "GigabitEthernet",
        "TenGigabitEthernet",
        "TwentyFiveGigE",
        "FortyGigabitEthernet",
        "HundredGigE",
    )
}


def router_port(name):
    """Canonicalize long-form Catalyst physical and aggregate interface names."""
    channel = re.fullmatch(r"Port-channel ?([1-9][0-9]?)", name, re.ASCII | re.I)
    if channel and int(channel[1]) <= 48:
        return "Port-channel" + channel[1]
    physical = re.fullmatch(r"([a-zA-Z]+) ?([0-9]{1,3}(?:/[0-9]{1,3}){1,3})", name)
    if not physical or physical[1].lower() not in _ETHERNET_NAMES:
        raise ConfigError("Expected a switched Ethernet multicast router port")
    return _ETHERNET_NAMES[physical[1].lower()] + physical[2]


def number(value):
    return decimal(value, 4294967295)


def put(row, key, value):
    if key in row:
        raise ConfigError("Duplicate multicast setting")
    row[key] = value


def add(row, key, value):
    values = row.setdefault(key, [])
    if value in values:
        raise ConfigError("Duplicate multicast value")
    values.append(value)


def item(table, collection, **keys):
    rows = table.setdefault(collection, [])
    for row in rows:
        if all(row[k] == v for k, v in keys.items()):
            return row
    rows.append(keys)
    return keys


def rp(row, address, prefix=None, acl=None, override=False):
    count = len(row.get("static-rp", []))
    existing = item(row, "static-rp", address=address)
    if len(row["static-rp"]) == count and not (prefix and "group-prefix" in existing):
        raise ConfigError("Conflicting RP selection")
    if prefix:
        add(existing, "group-prefix", prefix)
    if acl:
        put(existing, "group-list", acl)
    if override:
        put(existing, "override", True)


def group(link, kind, address, source):
    current = link.get("multicast-group", [])
    previous = len(current)
    row = item(link, "multicast-group", kind=kind, address=address)
    if len(link["multicast-group"]) == previous and (not source or "source" not in row):
        raise ConfigError("Ambiguous multicast membership")
    if source:
        add(row, "source", source)


def check_ip(value, family, multicast=False, network=False):
    if ip(value, "network" if network else "host", family) != value:
        raise ConfigError("Use canonical multicast addresses and prefixes")
    parsed = ip_network(value) if network else ip_address(value)
    if parsed.is_multicast != multicast or (
        not network
        and (
            parsed.is_unspecified
            or parsed.is_loopback
            or parsed.is_link_local
            and family == 4
            or value == "255.255.255.255"
        )
    ):
        raise ConfigError("Multicast address role mismatch")


class Projection:
    def __init__(self, platform):
        self.platform = platform
        self.tree = {}
        self.seen = set()
        self.pending = None

    def instance(self, vrf=None, family="ipv4"):
        if vrf == "default":
            raise ConfigError("Reserved default multicast VRF")
        return item(self.tree, "multicast-instance", vrf=vrf or "default", family=family)

    def data(self):
        if self.pending:
            raise ConfigError("Empty multicast section")
        if self.tree:
            return {"profile": self.platform, **self.tree}
        return None

    def consume(self, s):
        platform = self.platform
        if platform == "sonic":
            return False
        if self.pending and self.pending != s.parents:
            raise ConfigError("Empty multicast section")
        self.pending = None
        path = (*s.parents, s.command)
        if platform == "vyos":
            if s.fields[0] != "set" or s.fields[1:3] not in {
                ("protocols", "pim"),
                ("protocols", "pim6"),
                ("protocols", "igmp-proxy"),
                ("protocols", "static"),
                ("interfaces", "bridge"),
            }:
                return False
            path = s.fields
            ok = self.vyos(path[1:])
        elif platform == "iosxr":
            ok = self.xr(path)
        elif platform == "eos" and path[0] in {
            "router pim sparse-mode",
            "router multicast",
            "router msdp",
        }:
            ok = self.eos(path)
        elif platform in EDGE:
            ok = self.edge(path)
        elif platform == "iosxe_sdwan":
            ok = self.managed(path)
        else:
            return False
        if ok and not self.pending:
            if path in self.seen:
                raise ConfigError("Repeated multicast statement")
            self.seen.add(path)
        return ok

    def section(self, path):
        self.pending = path
        return True

    def managed(self, path):
        """The managed service-VPN interface and routing command subset."""
        line = path[-1]
        if len(path) == 1:
            if line == "ip igmp ssm-map query dns":
                put(self.instance(), "ssm-map-query-dns", True)
                return True
            if match := re.fullmatch(r"ip multicast-routing vrf (\S+) distributed", line):
                if not is_service_vpn(match[1]):
                    raise ConfigError("Multicast requires a managed service VPN")
                put(self.instance(match[1]), "routing", "distributed")
                return True
        if len(path) == 2 and (port := re.fullmatch(r"interface (\S+)", path[0])):
            if line == "ip pim sparse-mode":
                link = item(self.instance(), "multicast-link", interface=port[1])
                put(link, "pim-mode", "sparse-mode")
                return True
            if match := re.fullmatch(r"ip igmp version ([23])", line):
                link = item(self.instance(), "multicast-link", interface=port[1])
                put(link, "version", int(match[1]))
                return True
        return False

    def edge(self, path):
        p = self.platform
        line = path[-1]
        if len(path) == 2:
            if p == "nxos" and (v := re.fullmatch(r"vlan configuration ([0-9]+)", path[0])):
                if line not in {"ip igmp snooping", "no ip igmp snooping"}:
                    return False
                put(
                    item(self.tree, "snooping-vlan", **{"vlan-id": number(v[1])}),
                    "enabled",
                    not line.startswith("no "),
                )
                return True
            if not (port := re.fullmatch(r"interface (\S+)", path[0])):
                return False

            def link():
                return item(self.instance(), "multicast-link", interface=port[1])

            pim = "pim ipv4" if p == "eos" else "ip pim"
            if m := re.fullmatch(pim + r" (sparse-mode|dense-mode|sparse-dense-mode)", line):
                if p not in IOS and m[1] != "sparse-mode":
                    return False
                put(link(), "pim-mode", m[1])
            elif p == "iosxe" and line == "ip pim passive":
                put(link(), "pim-mode", "passive")
            elif m := re.fullmatch(pim + r" dr-priority ([0-9]+)", line):
                put(link(), "dr-priority", number(m[1]))
            elif p == "eos" and (m := re.fullmatch(r"pim ipv4 hello interval ([0-9]+)", line)):
                put(link(), "hello-interval", number(m[1]))
            elif m := re.fullmatch(r"ip igmp (version|query-interval) ([0-9]+)", line):
                put(link(), m[1], number(m[2]))
            elif p in IOS and (
                m := re.fullmatch(
                    r"ip igmp (join-group|static-group) (\S+)(?: source (\S+))?", line
                )
            ):
                group(link(), m[1], m[2], m[3])
            else:
                return False
            return True
        if len(path) != 1:
            return False
        if p in IOS and (
            m := re.fullmatch(r"ip multicast-routing(?: vrf (\S+))?( distributed)?", line)
        ):
            put(self.instance(m[1]), "routing", "distributed" if m[2] else "enabled")
        elif p == "eos" and (m := re.fullmatch(r"ip pim rp-address (\S+) (\S+)", line)):
            # 4.35.8M rewrites this accepted alias as a hierarchical RP.
            rp(self.instance(), m[1], m[2])
        elif p in IOS | {"nxos"} and (
            m := re.fullmatch(
                r"ip pim(?: vrf (\S+))? rp-address (\S+)(?: (?!override$)(\S+))?( override)?", line
            )
        ):
            if p == "nxos" and (m[1] or m[3] or m[4]):
                return False
            rp(self.instance(m[1]), m[2], acl=m[3], override=bool(m[4]))
        elif p in IOS and line == "ip pim ssm default":
            put(self.instance(), "ssm-default", True)
        elif p in IOS and line == "ip igmp ssm-map query dns":
            put(self.instance(), "ssm-map-query-dns", True)
        elif p == "nxos" and re.fullmatch(r"vlan configuration [0-9]+", line):
            return self.section(path)
        elif line in {"ip igmp snooping", "no ip igmp snooping"}:
            put(self.tree, "igmp-snooping", not line.startswith("no "))
        elif (
            p == "iosxe"
            and (m := re.fullmatch(r"ip igmp snooping vlan ([0-9]+) querier (.+) (\S+)", line))
            and m[2] in QUERIER
        ):
            put(
                item(self.tree, "snooping-vlan", **{"vlan-id": number(m[1])}),
                QUERIER[m[2]],
                m[3] if m[2] == "address" else number(m[3]),
            )
        elif p in IOS and (
            m := re.fullmatch(
                r"(no )?ip igmp snooping vlan ([0-9]+) (?:immediate-leave|mrouter interface (.+))",
                line,
            )
        ):
            row = item(self.tree, "snooping-vlan", **{"vlan-id": number(m[2])})
            if m[3] is None:
                put(row, "immediate-leave", not m[1])
            else:
                port = item(row, "static-router-port", interface=router_port(m[3]))
                put(port, "configured", not m[1])
        elif p != "nxos" and (
            m := re.fullmatch(r"(no )?ip igmp snooping vlan ([0-9]+)( querier)?", line)
        ):
            put(
                item(self.tree, "snooping-vlan", **{"vlan-id": number(m[2])}),
                "querier" if m[3] else "enabled",
                not m[1],
            )
        elif p in IOS | {"nxos"} and (
            m := re.fullmatch(r"ip msdp peer (\S+) connect-source (\S+)", line)
        ):
            put(
                item(self.tree.setdefault("msdp", {}), "msdp-peer", address=m[1]),
                "connect-source",
                m[2],
            )
        elif p in IOS | {"nxos"} and (m := re.fullmatch(r"ip msdp originator-id (\S+)", line)):
            put(self.tree.setdefault("msdp", {}), "originator-id", m[1])
        else:
            return False
        return True

    def eos(self, path):
        root = path[0]
        if len(path) == 1 or (len(path) == 2 and root != "router msdp" and path[1] == "ipv4"):
            return self.section(path)
        if root == "router msdp":
            if not (peer := re.fullmatch(r"peer (\S+)", path[1])):
                return False
            row = item(self.tree.setdefault("msdp", {}), "msdp-peer", address=peer[1])
            if len(path) == 2:
                return True
            if len(path) != 3:
                return False
            if path[-1] == "disabled":
                put(row, "disabled", True)
            elif path[-1].startswith("description "):
                put(row, "description", text_value(path[-1][12:]))
            else:
                return False
            return True
        if len(path) != 3 or path[1] != "ipv4":
            return False
        if root == "router multicast" and path[2] == "routing":
            put(self.instance(), "routing", "enabled")
        elif root == "router pim sparse-mode" and (
            m := re.fullmatch(r"rp address (\S+)(?: (\S+))?", path[2])
        ):
            rp(self.instance(), m[1], m[2])
        else:
            return False
        return True

    def xr(self, path):
        root, *tail = path
        if m := re.fullmatch(r"igmp snooping profile (\S+)", root):
            if not tail:
                return self.section(path)
            if len(tail) != 1 or not (v := re.fullmatch(r"minimum-version ([0-9]+)", tail[0])):
                return False
            put(item(self.tree, "snooping-profile", name=m[1]), "minimum-version", number(v[1]))
            return True
        if root == "l2vpn":
            patterns = (
                r"bridge group (\S+)",
                r"bridge-domain (\S+)",
                r"igmp snooping profile (\S+)",
            )
            if len(tail) > 3 or not all(
                re.fullmatch(p, s) for p, s in zip(patterns, tail, strict=False)
            ):
                return False
            if len(tail) < 3:
                return self.section(path)
            bg, bd, profile = (s.split()[-1] for s in tail)
            put(
                item(self.tree, "snooping-binding", **{"bridge-group": bg, "bridge-domain": bd}),
                "snooping-profile-name",
                profile,
            )
            return True
        if root not in {
            "router pim",
            "router msdp",
            "router igmp",
            "router mld",
            "multicast-routing",
        }:
            return False
        if not tail:
            return self.section(path)
        if root == "router msdp":
            if len(tail) != 1 or not (
                m := re.fullmatch(r"(peer|originator-id|default-peer) (\S+)", tail[0])
            ):
                return False
            msdp = self.tree.setdefault("msdp", {})
            if m[1] == "peer":
                item(msdp, "msdp-peer", address=m[2])
            else:
                put(msdp, m[1], m[2])
            return True
        vrf = None
        if root in {"router pim", "multicast-routing"}:
            if v := re.fullmatch(r"vrf (\S+)", tail[0]):
                vrf = v[1]
                tail.pop(0)
                if not tail:
                    return self.section(path)
            if tail.pop(0) != "address-family ipv4":
                return False
            if not tail:
                return self.section(path)
        scope = self.instance(vrf, "ipv6" if root == "router mld" else "ipv4")
        line = tail[-1]
        if root == "multicast-routing":
            if len(tail) != 1:
                return False
            if line == "interface all enable":
                put(scope, "all-interfaces", True)
            elif m := re.fullmatch(r"ssm range (\S+)", line):
                put(scope, "ssm-list", m[1])
            elif vrf and (m := re.fullmatch(r"mdt (source|default ipv4) (\S+)", line)):
                put(scope, "mdt-source" if m[1] == "source" else "mdt-default", m[2])
            elif vrf and (m := re.fullmatch(r"mdt data (\S+)( immediate-switch)?", line)):
                put(scope, "mdt-data", m[1])
                if m[2]:
                    put(scope, "immediate-switch", True)
            else:
                return False
            return True
        interface = re.fullmatch(r"interface (\S+)", tail[0])
        if len(tail) != (2 if interface else 1):
            return self.section(path) if interface and len(tail) == 1 else False
        row = item(scope, "multicast-link", interface=interface[1]) if interface else scope
        if root == "router pim":
            if not interface and (m := re.fullmatch(r"rp-address (\S+)", line)):
                rp(scope, m[1])
            elif not interface and (
                m := re.fullmatch(
                    r"bsr candidate-rp (\S+) group-list (\S+) priority ([0-9]+) interval ([0-9]+)",
                    line,
                )
            ):
                put(
                    scope,
                    "candidate-rp",
                    {
                        "address": m[1],
                        "group-list": m[2],
                        "priority": number(m[3]),
                        "interval": number(m[4]),
                    },
                )
            elif (m := re.fullmatch(r"(dr-priority|hello-interval) ([0-9]+)", line)) and (
                m[1] == "hello-interval" or interface
            ):
                put(row, m[1], number(m[2]))
            else:
                return False
        elif m := re.fullmatch(r"maximum groups-per-interface ([0-9]+)", line):
            put(row, "max-groups", number(m[1]))
        elif interface and (m := re.fullmatch(r"static-group (\S+)(?: source (\S+))?", line)):
            group(row, "static-group", m[1], m[2])
        elif interface and (m := re.fullmatch(r"version ([0-9]+)", line)):
            put(row, "version", number(m[1]))
        else:
            return False
        return True

    def vyos(self, path):
        match path:
            case ("interfaces", "bridge", name, *rest):
                row = item(self.tree, "snooping-bridge", name=name)
                match rest:
                    case ["member", "interface", port]:
                        add(row, "member-interface", port)
                    case ["igmp", "snooping"]:
                        put(row, "snooping", True)
                    case _:
                        return False
            case (
                "protocols",
                "static",
                "mroute",
                prefix,
                ("interface" | "next-hop") as via,
                hop,
                *rest,
            ):
                row = item(
                    self.tree, "multicast-route", prefix=prefix, via=via, **{"next-hop": hop}
                )
                match rest:
                    case ["distance", value]:
                        put(row, "distance", number(value))
                    case ["disable"]:
                        put(row, "disabled", True)
                    case []:
                        if len(row) > 3:
                            raise ConfigError("Repeated multicast route")
                    case _:
                        return False
            case ("protocols", "igmp-proxy", "interface", port, key, value):
                row = item(self.tree, "proxy-interface", interface=port)
                if key in {"alt-subnet", "whitelist"}:
                    add(row, key, value)
                elif key == "role":
                    put(row, key, value)
                elif key == "threshold":
                    put(row, key, number(value))
                else:
                    return False
            case ("protocols", ("pim" | "pim6") as protocol, *rest):
                family = "ipv4" if protocol == "pim" else "ipv6"
                row = self.instance(family=family)
                match rest:
                    case ["rp", "address", addr, "group", prefix]:
                        rp(row, addr, prefix)
                    case ["rp", "keep-alive-timer", value]:
                        put(row, "rp-keep-alive-timer", number(value))
                    case ["igmp", "watermark-warning", value] if protocol == "pim":
                        put(row, "igmp-watermark-warning", number(value))
                    case ["no-v6-secondary"] if protocol == "pim":
                        put(row, "no-v6-secondary", True)
                    case [k, value] if k in VY_TIMERS:
                        put(row, k, number(value))
                    case ["ecmp"] | ["ecmp", "rebalance"] if protocol == "pim":
                        put(row, "ecmp", "rebalance" if len(rest) == 2 else "enabled")
                    case ["interface", name, *tail]:
                        link = item(row, "multicast-link", interface=name)
                        if not tail:
                            put(link, "pim-mode", "enabled")
                        elif len(tail) == 1 and tail[0] in {"passive", "no-bsm", "no-unicast-bsm"}:
                            put(link, tail[0], True)
                        elif protocol == "pim" and len(tail) == 2 and tail[0] == "source-address":
                            put(link, "source-address", tail[1])
                        elif len(tail) == 2 and tail[0] in {"hello", "dr-priority"}:
                            put(
                                link,
                                "hello-interval" if tail[0] == "hello" else tail[0],
                                number(tail[1]),
                            )
                        elif tail[0] == ("igmp" if protocol == "pim" else "mld"):
                            match tail[1:]:
                                case []:
                                    put(link, "listener", "enabled")
                                case ["disable"]:
                                    put(link, "listener", "disabled")
                                case ["join", addr] if protocol == "pim6":
                                    group(link, "join", addr, None)
                                case ["join", addr, keyword, source] if keyword == (
                                    "source" if protocol == "pim6" else "source-address"
                                ):
                                    group(link, "join", addr, source)
                                case [k, value] if k in VY_LISTENER[family]:
                                    put(link, VY_LISTENER[family][k], number(value))
                                case _:
                                    return False
                        else:
                            return False
                    case _:
                        return False
            case _:
                return False
        return True


def vyos_lines(data):
    for scope in data.get("multicast-instance", []):
        family = scope["family"]
        v4 = family == "ipv4"
        root = "set protocols " + ("pim " if v4 else "pim6 ")
        if "ecmp" in scope:
            yield root + "ecmp" + (" rebalance" if scope["ecmp"] == "rebalance" else "")
        if "rp-keep-alive-timer" in scope:
            yield root + "rp keep-alive-timer " + str(scope["rp-keep-alive-timer"])
        if "igmp-watermark-warning" in scope:
            yield root + "igmp watermark-warning " + str(scope["igmp-watermark-warning"])
        if scope.get("no-v6-secondary"):
            yield root + "no-v6-secondary"
        for key in sorted(VY_TIMERS):
            if key in scope:
                yield f"{root}{key} {scope[key]}"
        for r in scope.get("static-rp", []):
            for prefix in r.get("group-prefix", []):
                yield f"{root}rp address {r['address']} group {prefix}"
        for row in scope.get("multicast-link", []):
            command = root + "interface " + row["interface"]
            if row.get("pim-mode") == "enabled":
                yield command
            for key in ("passive", "no-bsm", "no-unicast-bsm"):
                if row.get(key):
                    yield command + " " + key
            if "source-address" in row:
                yield command + " source-address " + row["source-address"]
            for native, key in (("hello", "hello-interval"), ("dr-priority", "dr-priority")):
                if key in row:
                    yield f"{command} {native} {row[key]}"
            listener = command + (" igmp" if v4 else " mld")
            if "listener" in row:
                yield listener + (" disable" if row["listener"] == "disabled" else "")
            for native, key in VY_LISTENER[family].items():
                if key in row:
                    yield f"{listener} {native} {row[key]}"
            for g in row.get("multicast-group", []):
                for source in g.get("source", [None]):
                    suffix = ((" source-address " if v4 else " source ") + source) if source else ""
                    yield f"{listener} join {g['address']}{suffix}"
    for row in data.get("multicast-route", []):
        cmd = f"set protocols static mroute {row['prefix']} {row['via']} {row['next-hop']}"
        if "distance" in row:
            yield f"{cmd} distance {row['distance']}"
        if row.get("disabled"):
            yield cmd + " disable"
        if len(row) == 3:
            yield cmd
    for row in data.get("proxy-interface", []):
        cmd = "set protocols igmp-proxy interface " + row["interface"]
        for k in ("role", "threshold"):
            if k in row:
                yield f"{cmd} {k} {row[k]}"
        for k in ("alt-subnet", "whitelist"):
            for prefix in row.get(k, []):
                yield f"{cmd} {k} {prefix}"
    for row in data.get("snooping-bridge", []):
        cmd = "set interfaces bridge " + row["name"]
        for port in row.get("member-interface", []):
            yield cmd + " member interface " + port
        yield cmd + " igmp snooping"


def validate(data):
    profile = data["profile"]
    if profile == "sonic" or len(data) == 1:
        raise ConfigError("Use the native multicast profile")
    for scope in data.get("multicast-instance", []):
        v = 4 if scope["family"] == "ipv4" else 6
        if len(scope) <= 2:
            raise ConfigError("Empty multicast routing instance")
        for r in scope.get("static-rp", []):
            check_ip(r["address"], v)
            for group_prefix in r.get("group-prefix", []):
                check_ip(group_prefix, v, True, True)
        if "candidate-rp" in scope:
            check_ip(scope["candidate-rp"]["address"], v)
        if "mdt-default" in scope:
            check_ip(scope["mdt-default"], v, True)
        if "mdt-data" in scope:
            check_ip(scope["mdt-data"], v, True, True)
        for row in scope.get("multicast-link", []):
            if row.get("pim-mode") == "passive" and (
                profile != "iosxe" or v != 4 or "dr-priority" in row or "hello-interval" in row
            ):
                raise ConfigError(
                    "Passive PIM requires an autonomous IOS XE IPv4 port without active election settings"
                )
            if len(row) == 1 or (v == 6 and row.get("version") == 3):
                raise ConfigError("Invalid listener profile")
            if profile == "vyos":
                if row.get("dr-priority") == 0:
                    raise ConfigError("VyOS PIM DR priority must be positive")
                if "source-address" in row:
                    check_ip(row["source-address"], 4)
                if v == 4 and (row.get("version") == 1 or row.get("query-interval", 0) > 1800):
                    raise ConfigError("Invalid VyOS IGMP setting")
                if "response-deciseconds" in row and not 10 <= row["response-deciseconds"] <= 250:
                    raise ConfigError("Invalid VyOS IGMP response interval")
                if row.get("hello-interval", 0) > 180:
                    raise ConfigError("Invalid VyOS PIM hello period")
            for g in row.get("multicast-group", []):
                check_ip(g["address"], v, True)
                for source in g.get("source", []):
                    check_ip(source, v)
                if "source" in g and row.get("version", 3 if v == 4 else 2) < (3 if v == 4 else 2):
                    raise ConfigError("Source-specific membership requires IGMPv3 or MLDv2")
    for v in data.get("snooping-vlan", []):
        if {"immediate-leave", "static-router-port"} & v.keys():
            if profile not in IOS or 1002 <= v["vlan-id"] <= 1005:
                raise ConfigError("Unsupported Catalyst IGMP VLAN or profile")
            for entry in v.get("static-router-port", []):
                if router_port(entry["interface"]) != entry["interface"]:
                    raise ConfigError("Noncanonical multicast router interface")
        if profile == "iosxe" and 1002 <= v["vlan-id"] <= 1005:
            raise ConfigError("Reserved Catalyst VLAN for snooping")
        if "querier-address" in v:
            check_ip(v["querier-address"], 4)
    peers = data.get("msdp", {})
    if "default-peer" in peers:
        check_ip(peers["default-peer"], 4)
    for peer in peers.get("msdp-peer", []):
        check_ip(peer["address"], 4)
        if "description" in peer:
            text_value(peer["description"])
    for row in data.get("multicast-route", []):
        check_ip(row["prefix"], 4, network=True)
        if row["via"] == "next-hop":
            check_ip(row["next-hop"], 4)
    ports = data.get("proxy-interface", [])
    if sum(p["role"] == "upstream" for p in ports) > 1:
        raise ConfigError("Multiple IGMP proxy upstreams")
    for row in ports:
        for prefix in row.get("alt-subnet", []):
            check_ip(prefix, 4, network=True)
        for prefix in row.get("whitelist", []):
            check_ip(prefix, 4, True, True)
    # Reject profile/leaf combinations that would be lost or change meaning.
    from .native import inspect
    from .render import normalized

    restored = Projection(profile)
    for statement in inspect(profile, render(profile, data)).statements:
        if not statement.parents and statement.command.startswith("interface "):
            continue
        if not restored.consume(statement):
            raise ConfigError("Multicast command outside profile")
    if normalized(restored.data()) != normalized(data):
        raise ConfigError("Unsupported multicast profile combination")


def render(platform, data):
    if platform != data["profile"]:
        raise ConfigError("Multicast rendering requires its source platform")
    lines = vyos_lines(data) if platform == "vyos" else cli_lines(platform, data)
    return "".join(line + "\n" for line in lines)


def _groups(link):
    for membership in link.get("multicast-group", []):
        for source in membership.get("source", [None]):
            yield f"{membership['kind']} {membership['address']}" + (
                " source " + source if source else ""
            )


def _xr_section(command, instance, lines):
    if not lines:
        return
    yield command
    indent = " "
    if instance["vrf"] != "default":
        yield " vrf " + instance["vrf"]
        indent += " "
    yield indent + "address-family ipv4"
    for line in lines:
        yield indent + " " + line
    yield indent + "!"
    if instance["vrf"] != "default":
        yield " !"
    yield "!"


def _xr(instance):
    pim = []
    listeners = []
    routing = []
    if "all-interfaces" in instance:
        routing.append("interface all enable")
    for key, native in (
        ("ssm-list", "ssm range"),
        ("mdt-source", "mdt source"),
        ("mdt-default", "mdt default ipv4"),
        ("mdt-data", "mdt data"),
    ):
        if key in instance:
            suffix = (
                " immediate-switch"
                if key == "mdt-data" and instance.get("immediate-switch")
                else ""
            )
            routing.append(f"{native} {instance[key]}{suffix}")
    yield from _xr_section("multicast-routing", instance, routing)
    if "hello-interval" in instance:
        pim.append("hello-interval " + str(instance["hello-interval"]))
    for r in instance.get("static-rp", []):
        pim.append("rp-address " + r["address"])
    if r := instance.get("candidate-rp"):
        pim.append(
            f"bsr candidate-rp {r['address']} group-list {r['group-list']} priority {r['priority']} interval {r['interval']}"
        )
    if "max-groups" in instance:
        listeners.append(f" maximum groups-per-interface {instance['max-groups']}")
    for link in instance.get("multicast-link", []):
        interface = "interface " + link["interface"]
        commands = [
            f" {key} {link[key]}" for key in ("dr-priority", "hello-interval") if key in link
        ]
        if commands:
            pim.extend([interface, *commands, "!"])
        commands = list(_groups(link))
        if "max-groups" in link:
            commands.append(f"maximum groups-per-interface {link['max-groups']}")
        if "version" in link:
            commands.append(f"version {link['version']}")
        if commands:
            listeners.extend([" " + interface, *["  " + line for line in commands], " !"])
    yield from _xr_section("router pim", instance, pim)
    if listeners:
        yield "router " + ("igmp" if instance["family"] == "ipv4" else "mld")
        yield from listeners
        yield "!"


def _edge(platform, instance):
    vrf = "" if instance["vrf"] == "default" else " vrf " + instance["vrf"]
    if "routing" in instance:
        if platform == "eos":
            yield from ("router multicast", "   ipv4", "      routing", "   !", "!")
        else:
            yield (
                "ip multicast-routing"
                + vrf
                + (" distributed" if instance["routing"] == "distributed" else "")
            )
    if instance.get("ssm-default"):
        yield "ip pim ssm default"
    if instance.get("ssm-map-query-dns"):
        yield "ip igmp ssm-map query dns"
    for r in instance.get("static-rp", []):
        if platform == "eos":
            yield from ("router pim sparse-mode", "   ipv4")
            for prefix in r.get("group-prefix", [None]):
                yield "      rp address " + r["address"] + (" " + prefix if prefix else "")
            yield from ("   !", "!")
        else:
            cmd = "ip pim" + vrf + " rp-address " + r["address"]
            if "group-list" in r:
                cmd += " " + r["group-list"]
            if r.get("override"):
                cmd += " override"
            yield cmd
    for link in instance.get("multicast-link", []):
        yield "interface " + link["interface"]
        prefix = " pim ipv4 " if platform == "eos" else " ip pim "
        if "pim-mode" in link:
            yield prefix + link["pim-mode"]
        if "dr-priority" in link:
            yield prefix + "dr-priority " + str(link["dr-priority"])
        if "hello-interval" in link:
            yield prefix + "hello interval " + str(link["hello-interval"])
        for k in ("version", "query-interval"):
            if k in link:
                yield f" ip igmp {k} {link[k]}"
        for command in _groups(link):
            yield " ip igmp " + command
        yield "!"


def _msdp(platform, data):
    if platform in {"eos", "iosxr"}:
        yield "router msdp"
        for key in ("originator-id", "default-peer"):
            if key in data:
                yield " " + key + " " + data[key]
        for peer in data.get("msdp-peer", []):
            yield " peer " + peer["address"]
            if peer.get("disabled"):
                yield "  disabled"
            if peer.get("description"):
                yield "  description " + peer["description"]
            if platform == "eos":
                yield " !"
        yield "!"
    else:
        for peer in data.get("msdp-peer", []):
            if "connect-source" not in peer:
                raise ConfigError("Missing MSDP connect source")
            yield f"ip msdp peer {peer['address']} connect-source {peer['connect-source']}"
        if "originator-id" in data:
            yield "ip msdp originator-id " + data["originator-id"]


def cli_lines(platform, data):
    for scope in data.get("multicast-instance", []):
        if platform == "iosxr":
            yield from _xr(scope)
        else:
            yield from _edge(platform, scope)
    if "msdp" in data:
        yield from _msdp(platform, data["msdp"])
    if "igmp-snooping" in data:
        yield ("" if data["igmp-snooping"] else "no ") + "ip igmp snooping"
    for vlan in data.get("snooping-vlan", []):
        vid = vlan["vlan-id"]
        if platform == "nxos":
            if "enabled" not in vlan:
                raise ConfigError("Missing NX-OS snooping mode")
            yield f"vlan configuration {vid}"
            yield (" " if vlan["enabled"] else " no ") + "ip igmp snooping"
            yield "!"
        else:
            for key in ("enabled", "querier"):
                if key in vlan:
                    yield (
                        ("" if vlan[key] else "no ")
                        + f"ip igmp snooping vlan {vid}"
                        + (" querier" if key == "querier" else "")
                    )
            if "immediate-leave" in vlan:
                yield (
                    "" if vlan["immediate-leave"] else "no "
                ) + f"ip igmp snooping vlan {vid} immediate-leave"
            for entry in vlan.get("static-router-port", []):
                yield (
                    "" if entry["configured"] else "no "
                ) + f"ip igmp snooping vlan {vid} mrouter interface {entry['interface']}"
            for cmd, key in QUERIER.items():
                if key in vlan:
                    yield f"ip igmp snooping vlan {vid} querier {cmd} {vlan[key]}"
    for profile in data.get("snooping-profile", []):
        yield "igmp snooping profile " + profile["name"]
        yield " minimum-version " + str(profile["minimum-version"])
        yield "!"
    for bind in data.get("snooping-binding", []):
        yield "l2vpn"
        yield " bridge group " + bind["bridge-group"]
        yield "  bridge-domain " + bind["bridge-domain"]
        yield "   igmp snooping profile " + bind["snooping-profile-name"]
        yield "!"
