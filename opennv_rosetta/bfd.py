"""Native BFD settings. Timer configuration alone never creates a session."""

from __future__ import annotations

import re
from ipaddress import ip_address

from .model import ConfigError, ip
from .ospfv3 import interface_name

# Per-profile interval ceiling (ms), multiplier floor and receive keyword.
CLI_TIMERS = {"ios": (999, 3, "min_rx"), "nxos": (999, 1, "min_rx"), "eos": (60000, 3, "min-rx")}
PROFILES = {*CLI_TIMERS, "iosxe", "iosxr", "vyos"}
VYOS_INTERVALS = {
    "transmit": "transmit-interval-ms",
    "receive": "receive-interval-ms",
    "multiplier": "multiplier",
    "echo-interval": "echo-interval-ms",
}
VYOS_FLAGS = ("multihop", "echo-mode", "passive", "shutdown")
VYOS_VALUES = {
    ("source", "address"): "source-address",
    ("source", "interface"): "source-interface",
    ("vrf",): "vrf",
    ("profile",): "profile-name",
    ("minimum-ttl",): "minimum-ttl",
}
VYOS_COMMON = {*VYOS_INTERVALS.values(), "echo-mode", "passive", "shutdown", "minimum-ttl"}


def _integer(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,5}", value):
        raise ConfigError("Invalid BFD number")
    return int(value)


def _bounds(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ConfigError("BFD number out of range")


def _identity(kind, name):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,117}", name):
        raise ConfigError("Invalid BFD identity")
    return kind + "-" + name


def _put(row, field, value):
    if field in row:
        raise ConfigError("Duplicate BFD setting")
    row[field] = value


class BFD:
    def __init__(self):
        self.rows = {}

    def row(self, platform, kind, key, name):
        prefix = {"process-id": "ospf", "name": "profile"}.get(key, key)
        identity = _identity(prefix, name)
        return self.rows.setdefault(
            identity, {"id": identity, "profile": platform, "kind": kind, key: name}
        )

    def cli(self, platform, stmt):
        if len(stmt.parents) != 1 or not stmt.command.startswith("bfd "):
            return False
        parent, line = stmt.parents[0], stmt.command
        if platform == "iosxe" and line == "bfd all-interfaces":
            if not (m := re.fullmatch(r"router ospf ([1-9][0-9]{0,4})", parent)):
                return False
            row = self.row(platform, "protocol-binding", "process-id", m[1])
            _put(row, "protocol", "ospfv2")
            row["scope"] = "all-interfaces"
            return True
        if not parent.startswith("interface "):
            return False
        interface = interface_name(platform, parent[10:])
        if platform in CLI_TIMERS:
            high, low, keyword = CLI_TIMERS[platform]
            m = re.fullmatch(rf"bfd interval ([0-9]+) {keyword} ([0-9]+) multiplier ([0-9]+)", line)
            if not m:
                return False
            row = self.row(platform, "interface-timers", "interface", interface)
            for field, raw, lower, upper in (
                ("transmit-interval-ms", m[1], 50, high),
                ("receive-interval-ms", m[2], 50, high),
                ("multiplier", m[3], low, 50),
            ):
                value = _integer(raw)
                _bounds(value, lower, upper)
                _put(row, field, value)
            return True
        if platform == "iosxr":
            match = re.fullmatch(r"bfd address-family (ipv4|ipv6) fast-detect", line)
            if match or line == "bfd mode ietf":
                row = self.row(platform, "interface-detection", "interface", interface)
                if match:
                    _put(row, match[1] + "-fast-detect", True)
                else:
                    _put(row, "mode", "ietf")
                return True
        return False

    def vyos(self, stmt):
        words = stmt.fields
        if len(words) < 6 or words[:3] != ("set", "protocols", "bfd"):
            return False
        scope, name, *args = words[3:]
        if scope == "peer":
            row = self.row("vyos", "peer-session", "peer", ip(name))
        elif scope == "profile":
            row = self.row("vyos", "named-profile", "name", name)
        else:
            return False
        if len(args) == 1 and args[0] in VYOS_FLAGS:
            leaf, value = args[0], True
        elif len(args) == 3 and args[0] == "interval" and args[1] in VYOS_INTERVALS:
            leaf, value = VYOS_INTERVALS[args[1]], _integer(args[2])
            if leaf == "multiplier":
                _bounds(value, 2, 255)
            else:
                _bounds(value, 10, 60000)
        elif len(args) >= 2 and (leaf := VYOS_VALUES.get(tuple(args[:-1]))):
            value = args[-1]
            if leaf == "source-address":
                value = ip(value)
            elif leaf == "minimum-ttl":
                value = _integer(value)
        else:
            return False
        if scope == "profile" and leaf not in VYOS_COMMON:
            return False
        _put(row, leaf, value)
        return True

    def data(self):
        return {"setting": list(self.rows.values())} if self.rows else {}


def _vyos(row, kind, fields):
    if kind == "named-profile":
        allowed = VYOS_COMMON
        identity = _identity("profile", row.get("name"))
        fields = fields - {"name"}
    elif kind == "peer-session":
        allowed = VYOS_COMMON | set(VYOS_VALUES.values()) | {"multihop"}
        peer = ip(row.get("peer"))
        identity = _identity("peer", peer)
        fields = fields - {"peer"}
        source = row.get("source-address")
        if peer != row["peer"] or (
            source and (ip(source) != source or (":" in peer) != (":" in source))
        ):
            raise ConfigError("Noncanonical BFD address or address family mismatch")
        if row.get("multihop"):
            if not source or row.get("echo-mode") or "echo-interval-ms" in row:
                raise ConfigError("Multihop BFD needs a source address and excludes echo")
        elif "minimum-ttl" in row:
            raise ConfigError("Minimum TTL requires multihop BFD")
        if ":" in peer:
            if not source:
                raise ConfigError("IPv6 BFD peer requires a source address")
            if ip_address(peer).is_link_local and not row.get("source-interface"):
                raise ConfigError("Link-local IPv6 BFD peer requires a source interface")
    else:
        raise ConfigError("Unsupported VyOS BFD scope")
    if not fields or not fields <= allowed:
        raise ConfigError("Invalid BFD peer or profile fields")
    for field in fields:
        if field == "multiplier":
            _bounds(row[field], 2, 255)
        elif field.endswith("-interval-ms"):
            _bounds(row[field], 10, 60000)
        elif field == "minimum-ttl":
            _bounds(row[field], 1, 254)
    for field in ("profile-name", "name", "vrf", "source-interface"):
        if field in row and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", row[field]):
            raise ConfigError("Invalid BFD reference")
    return identity


def validate(data, expected_profile=None):
    if (
        not isinstance(data, dict)
        or set(data) != {"setting"}
        or not isinstance(data["setting"], list)
        or not data["setting"]
    ):
        raise ConfigError("Invalid or empty BFD model")
    seen = set()
    for row in data["setting"]:
        if not isinstance(row, dict) or not isinstance(row.get("profile"), str):
            raise ConfigError("Invalid BFD row")
        profile = row["profile"]
        if profile not in PROFILES or expected_profile not in (None, profile):
            raise ConfigError("Unknown or mismatched BFD source profile")
        expected_profile = profile
        kind = row.get("kind")
        fields = set(row) - {"profile", "kind", "id"}
        if kind == "interface-timers" and profile in CLI_TIMERS:
            if fields != {"interface", "transmit-interval-ms", "receive-interval-ms", "multiplier"}:
                raise ConfigError("Invalid BFD timer fields")
            high, low, _ = CLI_TIMERS[profile]
            _bounds(row["transmit-interval-ms"], 50, high)
            _bounds(row["receive-interval-ms"], 50, high)
            _bounds(row["multiplier"], low, 50)
            identity = _identity("interface", row["interface"])
        elif kind == "protocol-binding" and profile == "iosxe":
            if (
                fields != {"process-id", "protocol", "scope"}
                or row["protocol"] != "ospfv2"
                or row["scope"] != "all-interfaces"
            ):
                raise ConfigError("Unsupported BFD protocol binding")
            pid = row["process-id"]
            _bounds(_integer(pid), 1, 65535)
            identity = _identity("ospf", str(int(pid)))
        elif kind == "interface-detection" and profile == "iosxr":
            settings = fields - {"interface"}
            if (
                not settings
                or not settings <= {"mode", "ipv4-fast-detect", "ipv6-fast-detect"}
                or row.get("mode", "ietf") != "ietf"
            ):
                raise ConfigError("Unsupported BFD detection settings")
            identity = _identity("interface", row.get("interface"))
        elif profile == "vyos":
            identity = _vyos(row, kind, fields)
        else:
            raise ConfigError("Unsupported BFD setting kind")
        if (
            row.get("id") != identity
            or identity in seen
            or any(
                row.get(k, True) is not True
                for k in (*VYOS_FLAGS, "ipv4-fast-detect", "ipv6-fast-detect")
            )
        ):
            raise ConfigError("Duplicate or noncanonical BFD setting")
        seen.add(identity)
    return data


def validate_parents(device):
    routing = device.get("routing", {})
    interfaces = {r["name"] for r in device.get("interfaces", {}).get("interface", [])}
    processes = {r["id"] for r in routing.get("ospfv2-process", []) if "vrf" not in r}
    for row in validate(routing["bfd"])["setting"]:
        if ("interface" in row and row["interface"] not in interfaces) or (
            "process-id" in row and row["process-id"] not in processes
        ):
            raise ConfigError("BFD requires a matching interface or routing process")


def children(row):
    kind = row["kind"]
    if kind == "interface-timers":
        keyword = CLI_TIMERS[row["profile"]][2]
        return [
            f" bfd interval {row['transmit-interval-ms']} {keyword} {row['receive-interval-ms']} multiplier {row['multiplier']}"
        ]
    if kind == "protocol-binding":
        return [" bfd all-interfaces"]
    result = [" bfd mode ietf"] if "mode" in row else []
    for family in ("ipv4", "ipv6"):
        if row.get(family + "-fast-detect"):
            result.append(f" bfd address-family {family} fast-detect")
    return result


def render(profile, data):
    validate(data, profile)
    result = []
    for row in data["setting"]:
        if profile != "vyos":
            if "process-id" in row:
                result.append("router ospf " + row["process-id"])
            else:
                name = row["interface"]
                if profile in {"nxos", "eos"} and name.startswith("Ethernet"):
                    name = "ethernet " + name[len("Ethernet") :]
                result.append("interface " + name)
            result.extend(children(row))
            continue
        base = "set protocols bfd " + (
            "profile " + row["name"] if "name" in row else "peer " + row["peer"]
        )
        for flag in VYOS_FLAGS:
            if flag in row:
                result.append(f"{base} {flag}")
        for native, field in VYOS_INTERVALS.items():
            if field in row:
                result.append(f"{base} interval {native} {row[field]}")
        for native, field in VYOS_VALUES.items():
            if field in row:
                result.append(f"{base} {' '.join(native)} {row[field]}")
    return result
