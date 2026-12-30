"""Native BFD settings. Timer configuration alone never creates a session."""

from __future__ import annotations

import re
from ipaddress import ip_address

from .model import ConfigError, ip
from .ospfv3 import interface_name
from .xr_interfaces import BUNDLE

# Per-profile interval ceiling (ms), multiplier floor and receive keyword.
CLI_TIMERS = {
    "ios": (999, 3, "min_rx"),
    "iosxe": (999, 3, "min_rx"),
    "nxos": (999, 1, "min_rx"),
    "eos": (60000, 3, "min-rx"),
}
PROFILES = {*CLI_TIMERS, "iosxr", "vyos"}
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
EOS_ETHERNET = re.compile(r"Ethernet[1-9][0-9]*(?:/[1-9][0-9]*){0,2}")
IOS_ETHERNET = re.compile(
    r"(?:Ethernet|FastEthernet|GigabitEthernet|TenGigabitEthernet|FortyGigabitEthernet|HundredGigE)[0-9]+(?:/[0-9]+){0,3}"
)


def static_address(value):
    if not isinstance(value, str):
        raise ConfigError("Invalid static BFD neighbor")
    ip(value, family=4)
    addr = ip_address(value)
    if addr.is_multicast or addr.is_loopback or addr.is_reserved or not int(addr) >> 24:
        raise ConfigError("Expected an IPv4 unicast BFD neighbor")
    return value


def _static_peer(row, peer):
    value = static_address(peer)
    peers = row.setdefault("static-neighbor", [])
    if value in peers:
        raise ConfigError("Duplicate static BFD neighbor")
    peers.append(value)


def static_lines(row):
    """IOS bindings are global. EOS bindings belong to their interface."""
    if "static-neighbor" not in row or row["profile"] == "eos":
        return []
    name = re.sub(r"(?<=[A-Za-z])(?=[0-9])", " ", row["interface"], count=1)
    return [f"ip route static bfd {name} {peer}" for peer in row["static-neighbor"]]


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

    @staticmethod
    def _ios_ethernet(platform, interface):
        return platform in {"ios", "iosxe"} and IOS_ETHERNET.fullmatch(interface) is not None

    def cli(self, platform, stmt):
        if (
            not stmt.parents
            and platform in {"ios", "iosxe"}
            and (
                match := re.fullmatch(
                    r"ip route static bfd ([A-Za-z]+) ?([0-9/]+) ([0-9.]+)", stmt.command
                )
            )
        ):
            name = match[1] + match[2]
            if not self._ios_ethernet(platform, name):
                raise ConfigError("Expected a static Ethernet BFD neighbor")
            row = self.row(platform, "interface-timers", "interface", name)
            _static_peer(row, match[3])
            return True
        if len(stmt.parents) != 1 or not stmt.command.startswith(("bfd ", "no bfd ")):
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
        if platform == "eos" and (match := re.fullmatch(r"bfd static neighbor ([0-9.]+)", line)):
            if not EOS_ETHERNET.fullmatch(interface):
                raise ConfigError("Expected an EOS physical Ethernet BFD neighbor")
            row = self.row(platform, "interface-timers", "interface", interface)
            _static_peer(row, match[1])
            return True
        if platform in {"ios", "iosxe"} and line in {"bfd echo", "no bfd echo"}:
            if not self._ios_ethernet(platform, interface):
                raise ConfigError("IOS BFD echo is modeled only on Ethernet interfaces")
            row = self.row(platform, "interface-timers", "interface", interface)
            _put(row, "echo-mode", line == "bfd echo")
            return True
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
            destination = re.fullmatch(r"bfd address-family (ipv4|ipv6) destination (\S+)", line)
            timer = re.fullmatch(
                r"bfd address-family (ipv4|ipv6) (minimum-interval|multiplier) ([0-9]+)",
                line,
            )
            if match or destination or timer or line == "bfd mode ietf":
                row = self.row(platform, "interface-detection", "interface", interface)
                if match:
                    _put(row, match[1] + "-fast-detect", True)
                elif destination:
                    family = destination[1]
                    try:
                        value = ip(destination[2], family=4 if family == "ipv4" else 6)
                        address = ip_address(value)
                    except ConfigError:
                        raise ConfigError("Invalid BFD-over-bundle destination") from None
                    if address.is_multicast or address.is_unspecified:
                        raise ConfigError("BFD-over-bundle destination must be unicast")
                    _put(row, family + "-destination", value)
                elif timer:
                    family, setting, raw = timer.groups()
                    value = _integer(raw)
                    if setting == "minimum-interval":
                        _bounds(value, 4, 30000)
                        field = family + "-minimum-interval-ms"
                    else:
                        _bounds(value, 3, 50)
                        field = family + "-multiplier"
                    _put(row, field, value)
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
            timers = {"transmit-interval-ms", "receive-interval-ms", "multiplier"}
            attributes = {"echo-mode", "static-neighbor"}
            if (
                "interface" not in fields
                or fields - {"interface"} - timers - attributes
                or (fields & timers != timers and (fields & timers or not fields & attributes))
            ):
                raise ConfigError("Invalid BFD timer fields")
            ethernet = EOS_ETHERNET if profile == "eos" else IOS_ETHERNET
            if (profile == "iosxe" or "static-neighbor" in row or "echo-mode" in row) and (
                not isinstance(row["interface"], str) or not ethernet.fullmatch(row["interface"])
            ):
                raise ConfigError("Expected an Ethernet BFD interface")
            if "static-neighbor" in row:
                peers = row["static-neighbor"]
                if (
                    profile not in {"ios", "iosxe", "eos"}
                    or not isinstance(peers, list)
                    or not peers
                    or len({static_address(item) for item in peers}) != len(peers)
                ):
                    raise ConfigError("Invalid static BFD peers")
            if "echo-mode" in row:
                if profile not in {"ios", "iosxe"} or type(row["echo-mode"]) is not bool:
                    raise ConfigError("BFD echo is supported only on IOS Ethernet interfaces")
            if timers <= fields:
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
            interface = row.get("interface")
            if not isinstance(interface, str) or interface_name(profile, interface) != interface:
                raise ConfigError("Invalid BFD detection interface")
            bundle_fields = {
                f"{family}-{field}"
                for family in ("ipv4", "ipv6")
                for field in ("destination", "minimum-interval-ms", "multiplier")
            }
            allowed = {"mode", "ipv4-fast-detect", "ipv6-fast-detect"} | bundle_fields
            if not settings or settings - allowed or row.get("mode", "ietf") != "ietf":
                raise ConfigError("Unsupported BFD detection settings")
            if "mode" in row and not re.fullmatch(BUNDLE, interface):
                raise ConfigError("IETF BFD mode requires a main Bundle-Ether interface")
            if settings & bundle_fields and "mode" not in row:
                raise ConfigError("BFD bundle parameters require explicit IETF mode")
            for family, version in (("ipv4", 4), ("ipv6", 6)):
                if settings & {
                    family + "-destination",
                    family + "-minimum-interval-ms",
                    family + "-multiplier",
                } and not row.get(family + "-fast-detect"):
                    raise ConfigError("BFD-over-bundle parameters require family fast-detect")
                field = family + "-destination"
                if field in row:
                    try:
                        destination = ip(row[field], family=version)
                        address = ip_address(destination)
                    except ConfigError:
                        raise ConfigError("Invalid BFD-over-bundle destination") from None
                    if destination != row[field] or address.is_multicast or address.is_unspecified:
                        raise ConfigError("BFD-over-bundle destination must be canonical unicast")
                interval = family + "-minimum-interval-ms"
                if interval in row:
                    _bounds(row[interval], 4, 30000)
                multiplier = family + "-multiplier"
                if multiplier in row:
                    _bounds(row[multiplier], 3, 50)
            identity = _identity("interface", row.get("interface"))
        elif profile == "vyos":
            identity = _vyos(row, kind, fields)
        else:
            raise ConfigError("Unsupported BFD setting kind")
        boolean_flags = (
            ("ipv4-fast-detect", "ipv6-fast-detect")
            if kind == "interface-detection"
            else VYOS_FLAGS
            if profile == "vyos"
            else ()
        )
        if (
            row.get("id") != identity
            or identity in seen
            or any(row.get(k) is not True for k in boolean_flags if k in row)
        ):
            raise ConfigError("Duplicate or noncanonical BFD setting")
        seen.add(identity)
    return data


def validate_parents(device):
    routing = device.get("routing", {})
    interfaces = {
        r["name"]: r.get("config", {}) for r in device.get("interfaces", {}).get("interface", [])
    }
    processes = {r["id"] for r in routing.get("ospfv2-process", []) if "vrf" not in r}
    for row in validate(routing["bfd"])["setting"]:
        if ("interface" in row and row["interface"] not in interfaces) or (
            "process-id" in row and row["process-id"] not in processes
        ):
            raise ConfigError("BFD requires a matching interface or routing process")
        if row["kind"] == "interface-timers" and (
            "static-neighbor" in row or "echo-mode" in row or row["profile"] == "iosxe"
        ):
            port = interfaces[row["interface"]]
            if port.get("routed") is False or "mode" in port or "channel-group" in port:
                raise ConfigError("BFD requires a routed interface")
            if "static-neighbor" in row and "vrf" in port:
                raise ConfigError("VRF static BFD neighbors are outside this profile")
        if row.get("profile") in {"ios", "iosxe"} and row.get("echo-mode") is True:
            interface_config = interfaces[row["interface"]]
            icmp = interface_config.get("ipv4-icmp", {})
            if icmp.get("redirects-enabled") is not False:
                raise ConfigError("IOS BFD echo requires no ip redirects on the interface")
            if row["profile"] == "iosxe" and "urpf" in interface_config:
                raise ConfigError("IOS XE BFD echo is incompatible with interface uRPF")


def children(row):
    kind = row["kind"]
    if kind == "interface-timers":
        keyword = CLI_TIMERS[row["profile"]][2]
        result = []
        if "transmit-interval-ms" in row:
            result.append(
                f" bfd interval {row['transmit-interval-ms']} {keyword} {row['receive-interval-ms']} multiplier {row['multiplier']}"
            )
        if row["profile"] == "eos":
            result.extend(" bfd static neighbor " + peer for peer in row.get("static-neighbor", []))
        if "echo-mode" in row:
            result.append(" bfd echo" if row["echo-mode"] else " no bfd echo")
        return result
    if kind == "protocol-binding":
        return [" bfd all-interfaces"]
    result = [" bfd mode ietf"] if "mode" in row else []
    for family in ("ipv4", "ipv6"):
        if family + "-destination" in row:
            result.append(
                f" bfd address-family {family} destination {row[family + '-destination']}"
            )
        if family + "-multiplier" in row:
            result.append(f" bfd address-family {family} multiplier {row[family + '-multiplier']}")
        if row.get(family + "-fast-detect"):
            result.append(f" bfd address-family {family} fast-detect")
        if family + "-minimum-interval-ms" in row:
            result.append(
                f" bfd address-family {family} minimum-interval {row[family + '-minimum-interval-ms']}"
            )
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
            if "static-neighbor" in row and profile != "eos":
                result.append("!")
                result.extend(static_lines(row))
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
