"""Typed, passive model of a documented IP SLA configuration subset."""

from __future__ import annotations

import ipaddress
import re

from . import object_tracking
from .model import ConfigError
from .native import Statement

PROFILES = {"ios", "iosxe", "iosxe_sdwan", "iosxr", "nxos", "eos", "vyos"}
_TRACK = re.compile(
    r"track ([1-9][0-9]{0,2}|1000) ip sla ([1-9][0-9]{0,9})(?: (reachability|state))?"
)
_IFACE = r"(?:Loopback|Ethernet|GigabitEthernet|TenGigabitEthernet|FastEthernet|Port-channel|Vlan|Management)[0-9]+(?:/[0-9]+){0,3}(?:\.[0-9]+)?"


def _fail():
    raise ConfigError("Invalid active probe configuration")


def _number(value, low, high):
    return type(value) is int and low <= value <= high


def _ipv4(value):
    try:
        return str(ipaddress.IPv4Address(value))
    except (TypeError, ValueError):
        _fail()


def _hostname(value):
    if not isinstance(value, str) or len(value) > 253:
        _fail()
    if not re.fullmatch(
        r"(?=.{1,253}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)(?:\.(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?))*",
        value,
    ):
        _fail()
    return value


class Projection:
    """Consume persistent IP SLA operation, schedule, and SLA-track commands."""

    def __init__(self, profile: str):
        if profile not in PROFILES:
            raise ConfigError("Unsupported active probe profile")
        self.profile = profile
        self.config: dict = {"profile": profile}
        self._declared_operations: set[int] = set()
        self._pending_twamp = False

    def _operation(self, ident: str) -> dict:
        value = int(ident)
        rows = self.config.setdefault("operation", [])
        row = next((item for item in rows if item["id"] == value), None)
        if row is None:
            row = {"id": value}
            rows.append(row)
        return row

    @staticmethod
    def _put(row: dict, key: str, value):
        if key in row:
            raise ConfigError("Duplicate active probe setting")
        row[key] = value

    def consume(self, statement: Statement) -> bool:
        if not isinstance(statement, Statement):
            return False
        line, parents = statement.command, statement.parents
        p = self.profile

        if p == "nxos" and not parents and line == "feature sla sender":
            self._put(self.config, "sender-enabled", True)
            return True

        if p == "eos":
            if not parents and line == "twamp":
                if self._pending_twamp:
                    raise ConfigError("Duplicate TWAMP Light context")
                self._pending_twamp = True
                return True
            if parents == ("twamp",) and line == "twamp-light":
                if not self._pending_twamp:
                    raise ConfigError("Unmatched TWAMP Light configuration")
                self._put(self.config, "twamp-light-enabled", True)
                self._pending_twamp = False
                return True

        if p in {"ios", "iosxe", "iosxe_sdwan", "nxos"}:
            if not parents and (m := re.fullmatch(r"ip sla ([0-9]+)", line)):
                ident = int(m[1])
                if ident in self._declared_operations:
                    raise ConfigError("Duplicate active probe operation")
                self._declared_operations.add(ident)
                self._operation(m[1])
                return True
            if not parents and (
                m := re.fullmatch(
                    r"ip sla schedule ([0-9]+) life (forever|[0-9]+) start-time now", line
                )
            ):
                row = self._operation(m[1])
                life = m[2] if m[2] == "forever" else int(m[2])
                self._put(row, "schedule", {"life": life, "start": "now"})
                return True
            if not parents and line.startswith("ip sla "):
                raise ConfigError("Malformed active probe command")
            if len(parents) == 1 and (m := re.fullmatch(r"ip sla ([0-9]+)", parents[0])):
                row = self._operation(m[1])
                if p in {"ios", "iosxe"} and (
                    m := re.fullmatch(
                        r"icmp-echo (\S+)(?: (source-ip|source-interface) (\S+))?", line
                    )
                ):
                    self._put(row, "type", "icmp-echo")
                    self._put(row, "target", m[1])
                    if m[2] == "source-ip":
                        self._put(row, "source-ip", _ipv4(m[3]))
                    elif m[2] == "source-interface":
                        self._put(row, "source-interface", m[3])
                    return True
                if p == "iosxe_sdwan" and (
                    m := re.fullmatch(r"icmp-echo (\S+)(?: source-interface (\S+))?", line)
                ):
                    self._put(row, "type", "icmp-echo")
                    self._put(row, "target", m[1])
                    if m[2]:
                        self._put(row, "source-interface", m[2])
                    return True
                if p == "nxos" and (
                    m := re.fullmatch(r"icmp-echo (\S+)(?: source-interface (\S+))?", line)
                ):
                    self._put(row, "type", "icmp-echo")
                    self._put(row, "target", m[1])
                    if m[2]:
                        self._put(row, "source-interface", m[2])
                    return True
                if p in {"ios", "iosxe"} and (m := re.fullmatch(r"vrf (\S+)", line)):
                    if row.get("type") != "icmp-echo":
                        raise ConfigError("IP SLA VRF requires an ICMP echo operation")
                    self._put(row, "vrf", m[1])
                    return True
                if p in {"ios", "iosxe"} and (
                    m := re.fullmatch(
                        r"udp-jitter (\S+) ([0-9]+) source-ip ([0-9.]+) num-packets ([0-9]+)", line
                    )
                ):
                    self._put(row, "type", "udp-jitter")
                    self._put(row, "target", m[1])
                    self._put(row, "destination-port", int(m[2]))
                    self._put(row, "source-ip", _ipv4(m[3]))
                    self._put(row, "num-packets", int(m[4]))
                    return True
                if p == "nxos" and (m := re.fullmatch(r"dns (\S+) name-server ([0-9.]+)", line)):
                    self._put(row, "type", "dns")
                    self._put(row, "query-name", _hostname(m[1]))
                    self._put(row, "name-server", _ipv4(m[2]))
                    return True
                for field in ("frequency", "timeout", "threshold"):
                    if m := re.fullmatch(field + r" ([0-9]+)", line):
                        if field == "threshold" and p == "nxos":
                            continue
                        self._put(row, field, int(m[1]))
                        return True
                raise ConfigError("Unsupported active probe operation command")

        if p == "iosxr":
            if not parents and line == "ipsla":
                return True
            if parents == ("ipsla",) and (m := re.fullmatch(r"operation ([0-9]+)", line)):
                ident = int(m[1])
                if ident in self._declared_operations:
                    raise ConfigError("Duplicate active probe operation")
                self._declared_operations.add(ident)
                self._operation(m[1])
                return True
            if parents == ("ipsla",) and line.startswith("operation "):
                raise ConfigError("Malformed IOS XR active probe operation")
            if len(parents) == 2 and parents[0] == "ipsla":
                m_id = re.fullmatch(r"operation ([0-9]+)", parents[1])
                if m_id:
                    row = self._operation(m_id[1])
                    if m := re.fullmatch(r"type icmp echo", line):
                        self._put(row, "type", "icmp-echo")
                        return True
                    if m := re.fullmatch(r"destination address ([0-9.]+)", line):
                        self._put(row, "target", _ipv4(m[1]))
                        return True
                    if m := re.fullmatch(r"(frequency|timeout) ([0-9]+)", line):
                        self._put(row, m[1], int(m[2]))
                        return True
                if m_id:
                    raise ConfigError("Unsupported IOS XR active probe operation command")

        if p in {"ios", "iosxe"} and len(parents) == 1 and (m := _TRACK.fullmatch(parents[0])):
            rows = self.config.get("track", [])
            if not rows or rows[-1]["id"] != int(m[1]):
                _fail()
            object_tracking.delay(rows[-1], line)
            return True
        if p in {"ios", "iosxe"} and not parents:
            if m := _TRACK.fullmatch(line):
                rows = self.config.setdefault("track", [])
                if any(row["id"] == int(m[1]) for row in rows):
                    raise ConfigError("Duplicate active probe track")
                row = {"id": int(m[1]), "operation-id": int(m[2])}
                if m[3]:
                    row["mode"] = m[3]
                rows.append(row)
                return True
            # Leave numeric interface tracking to the object tracking parser.
            if re.match(r"track [0-9]+ interface ", line):
                return False
            if re.match(r"track [0-9]+ ip sla(?: |$)", line):
                raise ConfigError("Malformed IP SLA track command")
        if p == "vyos" and statement.fields:
            return self._vyos(tuple(statement.fields))
        return False

    def _vyos(self, fields: tuple[str, ...]) -> bool:
        prefix = ("set", "service", "monitoring", "prometheus", "blackbox-exporter")
        if fields[:5] != prefix:
            return False
        tail = fields[5:]
        if len(tail) == 2 and tail[0] == "listen-address":
            self._put(self.config, "blackbox-listen-address", _ipv4(tail[1]))
            return True
        if (
            len(tail) >= 4
            and tail[0] == "modules"
            and tail[1] in {"icmp", "dns"}
            and tail[2] == "name"
        ):
            kind, name = tail[1], tail[3]
            rows = self.config.setdefault("blackbox-module", [])
            row = next(
                (item for item in rows if (item["type"], item["name"]) == (kind, name)), None
            )
            if row is None:
                row = {"type": kind, "name": name}
                rows.append(row)
            options = tail[4:]
            if options == ("ip-protocol-fallback",):
                self._put(row, "ip-protocol-fallback", True)
                return True
            if (
                len(options) == 2
                and options[0] == "preferred-ip-protocol"
                and options[1] in {"ipv4", "ipv6"}
            ):
                self._put(row, "preferred-ip-protocol", options[1])
                return True
            if (
                len(options) == 2
                and options[0] == "timeout"
                and options[1].isascii()
                and options[1].isdigit()
            ):
                self._put(row, "timeout", int(options[1]))
                return True
            if len(options) == 2 and options[0] == "query-name":
                self._put(row, "query-name", _hostname(options[1]))
                return True
        raise ConfigError("Unsupported VyOS blackbox-exporter setting")

    def data(self) -> dict | None:
        if self._pending_twamp:
            raise ConfigError("Incomplete TWAMP Light configuration")
        if set(self.config) == {"profile"}:
            return None
        validate(self.config)
        return self.config


def validate(data: dict) -> None:
    if not isinstance(data, dict) or data.get("profile") not in PROFILES:
        _fail()
    profile = data["profile"]
    allowed = {
        "ios": {"profile", "operation", "track"},
        "iosxe": {"profile", "operation", "track"},
        "iosxe_sdwan": {"profile", "operation"},
        "iosxr": {"profile", "operation"},
        "nxos": {"profile", "operation", "sender-enabled"},
        "eos": {"profile", "twamp-light-enabled"},
        "vyos": {"profile", "blackbox-listen-address", "blackbox-module"},
    }[profile]
    if set(data) - allowed:
        _fail()
    if "sender-enabled" in data and (type(data["sender-enabled"]) is not bool or profile != "nxos"):
        _fail()
    operations = data.get("operation", [])
    if not isinstance(operations, list):
        _fail()
    if profile == "nxos" and operations and not data.get("sender-enabled"):
        _fail()
    ids = set()
    for row in operations:
        if (
            not isinstance(row, dict)
            or not _number(row.get("id"), 1, 2_147_483_647)
            or row["id"] in ids
        ):
            _fail()
        ids.add(row["id"])
        kind = row.get("type")
        if kind not in {"icmp-echo", "udp-jitter", "dns"}:
            _fail()
        common = {"id", "type", "frequency", "timeout", "threshold", "schedule"}
        if kind == "icmp-echo":
            fields = common | {"target", "source-interface"}
            if profile in {"ios", "iosxe"}:
                fields |= {"source-ip", "vrf"}
            if profile == "iosxe_sdwan":
                fields = {"id", "type", "target"}
            if profile == "iosxr":
                fields = {"id", "type", "target", "frequency", "timeout"}
            if profile == "nxos":
                fields -= {"threshold"}
        elif kind == "udp-jitter":
            fields = common | {"target", "source-ip", "destination-port", "num-packets"}
            if profile not in {"ios", "iosxe"}:
                _fail()
        else:
            fields = common | {"query-name", "name-server"}
            if profile != "nxos":
                _fail()
        if (
            set(row) - fields
            or "target" not in row
            and kind != "dns"
            or kind == "dns"
            and not {"query-name", "name-server"} <= set(row)
        ):
            _fail()
        if kind in {"icmp-echo", "udp-jitter"}:
            if _ipv4(row["target"]) != row["target"]:
                _fail()
        if "source-interface" in row and (
            not isinstance(row["source-interface"], str)
            or not re.fullmatch(_IFACE, row["source-interface"])
        ):
            _fail()
        if kind == "icmp-echo" and {"source-interface", "source-ip"} <= set(row):
            _fail()
        if "source-ip" in row:
            if _ipv4(row["source-ip"]) != row["source-ip"]:
                _fail()
        if "vrf" in row and (
            profile not in {"ios", "iosxe"}
            or kind != "icmp-echo"
            or not isinstance(row["vrf"], str)
            or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,31}", row["vrf"])
        ):
            _fail()
        if "destination-port" in row and not _number(row["destination-port"], 1, 65535):
            _fail()
        if "num-packets" in row and not _number(row["num-packets"], 1, 1000):
            _fail()
        for field in ("frequency", "timeout", "threshold"):
            if field in row and not _number(
                row[field], 1, 604800 if field == "frequency" else 600000
            ):
                _fail()
        if "schedule" in row:
            schedule = row["schedule"]
            if (
                not isinstance(schedule, dict)
                or set(schedule) != {"life", "start"}
                or schedule["start"] != "now"
                or not (schedule["life"] == "forever" or _number(schedule["life"], 1, 2147483647))
            ):
                _fail()
        if kind == "dns":
            _hostname(row["query-name"])
            if _ipv4(row["name-server"]) != row["name-server"]:
                _fail()
    tracks = data.get("track", [])
    if not isinstance(tracks, list) or profile not in {"ios", "iosxe"} and tracks:
        _fail()
    track_ids = set()
    for row in tracks:
        if (
            not isinstance(row, dict)
            or not {"id", "operation-id"}
            <= set(row)
            <= {"id", "operation-id", "mode", "delay-up", "delay-down"}
            or any(not _number(row[k], 0, 180) for k in ("delay-up", "delay-down") if k in row)
            or not _number(row["id"], 1, 1000)
            or not _number(row["operation-id"], 1, 2_147_483_647)
            or ("mode" in row and row["mode"] not in ("reachability", "state"))
            or row["id"] in track_ids
        ):
            _fail()
        track_ids.add(row["id"])
    if (
        profile == "eos"
        and "twamp-light-enabled" in data
        and type(data["twamp-light-enabled"]) is not bool
    ):
        _fail()
    if profile == "vyos":
        if "blackbox-listen-address" in data:
            if _ipv4(data["blackbox-listen-address"]) != data["blackbox-listen-address"]:
                _fail()
        modules = data.get("blackbox-module", [])
        if not isinstance(modules, list):
            _fail()
        seen_modules = set()
        for row in modules:
            if not isinstance(row, dict) or set(row) - {
                "type",
                "name",
                "preferred-ip-protocol",
                "ip-protocol-fallback",
                "timeout",
                "query-name",
            }:
                _fail()
            if (
                row.get("type") not in {"icmp", "dns"}
                or not isinstance(row.get("name"), str)
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}", row["name"])
            ):
                _fail()
            key = (row["type"], row["name"])
            if key in seen_modules:
                _fail()
            seen_modules.add(key)
            if row.get("preferred-ip-protocol") not in (None, "ipv4", "ipv6"):
                _fail()
            if "ip-protocol-fallback" in row and type(row["ip-protocol-fallback"]) is not bool:
                _fail()
            if "timeout" in row and not _number(row["timeout"], 1, 60):
                _fail()
            if row["type"] == "dns":
                if "query-name" not in row:
                    _fail()
                _hostname(row["query-name"])
            elif "query-name" in row:
                _fail()


def render(profile: str, data: dict) -> str:
    validate(data)
    if data["profile"] != profile:
        raise ConfigError("Active probe data requires its source profile")
    lines = []
    if profile == "nxos" and data.get("sender-enabled"):
        lines.append("feature sla sender")
    if profile == "eos" and data.get("twamp-light-enabled"):
        lines.extend(("twamp", " twamp-light"))
    if profile == "vyos":
        if address := data.get("blackbox-listen-address"):
            lines.append(
                f"set service monitoring prometheus blackbox-exporter listen-address '{address}'"
            )
        for row in data.get("blackbox-module", []):
            base = f"set service monitoring prometheus blackbox-exporter modules {row['type']} name '{row['name']}'"
            for key in ("preferred-ip-protocol", "timeout"):
                if key in row:
                    lines.append(f"{base} {key} '{row[key]}'")
            if row.get("query-name"):
                lines.append(f"{base} query-name '{row['query-name']}'")
            if row.get("ip-protocol-fallback"):
                lines.append(f"{base} ip-protocol-fallback")
    operations = data.get("operation", [])
    if profile == "iosxr" and operations:
        lines.append("ipsla")
    for row in operations:
        if profile == "iosxr":
            lines.extend(
                (
                    f" operation {row['id']}",
                    "  type icmp echo",
                    f"  destination address {row['target']}",
                )
            )
            for field in ("frequency", "timeout"):
                if field in row:
                    lines.append(f"  {field} {row[field]}")
        else:
            lines.append(f"ip sla {row['id']}")
            if row["type"] == "icmp-echo":
                line = f" icmp-echo {row['target']}"
                if row.get("source-interface"):
                    line += f" source-interface {row['source-interface']}"
                elif row.get("source-ip"):
                    line += f" source-ip {row['source-ip']}"
                lines.append(line)
            elif row["type"] == "udp-jitter":
                lines.append(
                    f" udp-jitter {row['target']} {row['destination-port']} source-ip {row['source-ip']} num-packets {row['num-packets']}"
                )
            else:
                lines.append(f" dns {row['query-name']} name-server {row['name-server']}")
            for field in ("timeout", "threshold", "frequency"):
                if field in row:
                    lines.append(f" {field} {row[field]}")
            if "vrf" in row:
                lines.append(f" vrf {row['vrf']}")
            if schedule := row.get("schedule"):
                lines.append(
                    f"ip sla schedule {row['id']} life {schedule['life']} start-time {schedule['start']}"
                )
    for row in data.get("track", []):
        mode = " " + row["mode"] if "mode" in row else ""
        lines.append(f"track {row['id']} ip sla {row['operation-id']}{mode}")
        lines.extend(object_tracking.delay_lines(row))
    return "".join(line + "\n" for line in lines)
