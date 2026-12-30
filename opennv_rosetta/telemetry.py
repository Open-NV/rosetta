"""Bounded model-driven telemetry and gNMI configuration for selected vendors."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError
from .native import Statement

PROFILES = {"iosxe", "iosxr", "nxos", "eos"}
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,31}")
_PATH = re.compile(
    r"(?:/[A-Za-z0-9_./:*\[\]=-]{1,250}|[A-Za-z][A-Za-z0-9_-]{0,63}:[A-Za-z0-9_./:*\[\]=-]{1,250})"
)
_IFACE = re.compile(
    r"(?:MgmtEth[0-9]+/(?:RP|RSP)[0-9]+/CPU[0-9]+/[0-9]+|"
    r"(?:GigabitEthernet|TenGigE|TwentyFiveGigE|FortyGigE|HundredGigE|FourHundredGigE)"
    r"[0-9]+(?:/[0-9]+){3}(?:\.[1-9][0-9]*)?|Loopback[0-9]+|Bundle-Ether[1-9][0-9]*)"
)


_EOS_OPTIONS = {
    "port ": "port",
    "vrf ": "vrf",
    "ip access-group ": "ip-access-group",
    "ssl profile ": "ssl-profile",
}


def _sensor_path(source, value):
    if source == "DME":
        if (
            not isinstance(value, str)
            or len(value) > 250
            or not re.fullmatch(r"sys(?:/[A-Za-z0-9][A-Za-z0-9_.-]*)+", value)
        ):
            _fail()
        return value
    return _path(value)


def _fail():
    raise ConfigError("Invalid or unsupported telemetry configuration")


def _uint(value, low, high):
    if not isinstance(value, str) or not re.fullmatch(r"0|[1-9][0-9]{0,9}", value):
        _fail()
    parsed = int(value)
    if not low <= parsed <= high:
        _fail()
    return parsed


def _addr(value):
    if not isinstance(value, str) or "%" in value:
        _fail()
    try:
        parsed = ipaddress.ip_address(value)
    except ValueError:
        _fail()
    if parsed.version != 4 or parsed.is_multicast or parsed.is_unspecified:
        _fail()
    return str(parsed)


def _name(value):
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        _fail()
    return value


def _path(value):
    if not isinstance(value, str) or not _PATH.fullmatch(value) or ".." in value.split("/"):
        _fail()
    return value


def _put(row, key, value):
    if key in row:
        _fail()
    row[key] = value


def _find(rows, key, value):
    row = next((entry for entry in rows if entry[key] == value), None)
    if row is None:
        row = {key: value}
        rows.append(row)
    return row


def _new(rows, key, value):
    if any(entry[key] == value for entry in rows):
        _fail()
    row = {key: value}
    rows.append(row)
    return row


class Projection:
    """Consume only a small, documented telemetry and gNMI CLI subset."""

    def __init__(self, profile):
        if profile not in PROFILES:
            _fail()
        self.profile = profile
        self.config = {"profile": profile}
        self.pending_xr = False
        self.xr_servers = {}
        self.xr_destination = {}
        self.xr_sensor = {}
        self.xr_subscription = {}
        self.nx_mode = False

    def consume(self, statement: Statement) -> bool:
        if not isinstance(statement, Statement):
            return False
        line, parents, profile = statement.command, statement.parents, self.profile
        if profile == "iosxe":
            if not parents and line == "gnxi server":
                gnmi = self.config.setdefault("gnmi", {})
                _put(gnmi, "server-enabled", True)
                return True
            if not parents and (m := re.fullmatch(r"telemetry ietf subscription ([0-9]+)", line)):
                ident = _uint(m[1], 1, 4_294_967_295)
                _new(self.config.setdefault("subscription", []), "id", ident)
                self.pending_xr = True
                return True
            if len(parents) == 1 and (
                m := re.fullmatch(r"telemetry ietf subscription ([0-9]+)", parents[0])
            ):
                row = _find(
                    self.config.setdefault("subscription", []), "id", _uint(m[1], 1, 4_294_967_295)
                )
                fields = (
                    (r"encoding (encode-kvgpb|encode-tdl)", "encoding", str),
                    (r"filter xpath (.+)", "filter", _path),
                    (r"source-address ([0-9.]+)", "source-address", _addr),
                    (r"stream (yang-push)", "stream", str),
                )
                for pattern, key, converter in fields:
                    if match := re.fullmatch(pattern, line):
                        _put(row, key, converter(match[1]))
                        return True
                if match := re.fullmatch(r"update-policy periodic ([0-9]+)", line):
                    _put(row, "period-centiseconds", _uint(match[1], 100, 4_294_967_295))
                    return True
                if match := re.fullmatch(
                    r"receiver ip address ([0-9.]+) ([0-9]+) protocol (grpc-tcp)", line
                ):
                    _put(
                        row,
                        "receiver",
                        {
                            "address": _addr(match[1]),
                            "port": _uint(match[2], 1, 65535),
                            "protocol": match[3],
                        },
                    )
                    return True
                _fail()
            return False

        if profile == "iosxr":
            if (
                self.config.get("explicit-commit")
                and not parents
                and line in {"grpc", "telemetry model-driven", "commit"}
            ):
                _fail()
            if not parents and line == "telemetry model-driven":
                _put(self.config, "model-driven", True)
                self.pending_xr = True
                return True
            if parents == ("telemetry model-driven",):
                for command, key, target in (
                    ("destination-group ", "destination-group", self.xr_destination),
                    ("sensor-group ", "sensor-group", self.xr_sensor),
                    ("subscription ", "mdt-subscription", self.xr_subscription),
                ):
                    if line.startswith(command):
                        name = _name(line[len(command) :])
                        rows = self.config.setdefault(key, [])
                        row = _new(rows, "name", name)
                        target[name] = row
                        return True
                _fail()
            if parents and parents[0] == "telemetry model-driven":
                if len(parents) == 2:
                    header = parents[1]
                    if header.startswith("destination-group "):
                        name = header.split(" ", 1)[1]
                        row = self.xr_destination.get(name)
                        if row is None:
                            _fail()
                        if m := re.fullmatch(r"address-family ipv4 ([0-9.]+) port ([0-9]+)", line):
                            _put(row, "address", _addr(m[1]))
                            _put(row, "port", _uint(m[2], 1, 65535))
                            return True
                        if line in {"encoding self-describing-gpb", "protocol grpc"}:
                            _put(row, line.split()[0], line.split()[1])
                            return True
                    elif header.startswith("sensor-group "):
                        name = header.split(" ", 1)[1]
                        row = self.xr_sensor.get(name)
                        if row is None:
                            _fail()
                        if m := re.fullmatch(r"sensor-path (.+)", line):
                            _put(row, "path", _path(m[1]))
                            return True
                    elif header.startswith("subscription "):
                        name = header.split(" ", 1)[1]
                        row = self.xr_subscription.get(name)
                        if row is None:
                            _fail()
                        if m := re.fullmatch(
                            r"sensor-group-id (\S+) sample-interval ([0-9]+)", line
                        ):
                            _put(row, "sensor-group", _name(m[1]))
                            _put(row, "sample-interval", _uint(m[2], 0, 86_400_000))
                            return True
                        if m := re.fullmatch(r"destination-id (\S+)", line):
                            _put(row, "destination", _name(m[1]))
                            return True
                        if m := re.fullmatch(r"source-interface (\S+)", line):
                            if not _IFACE.fullmatch(m[1]):
                                _fail()
                            _put(row, "source-interface", m[1])
                            return True
                if len(parents) == 3 and parents[1].startswith("destination-group "):
                    name = parents[1].split(" ", 1)[1]
                    row = self.xr_destination.get(name)
                    if row is None or not parents[2].startswith("address-family ipv4 "):
                        _fail()
                    if line == "encoding self-describing-gpb":
                        _put(row, "encoding", "self-describing-gpb")
                        return True
                    if line == "protocol grpc":
                        _put(row, "protocol", "grpc")
                        return True
                    _fail()
                return False
            if not parents and line == "grpc":
                self.pending_xr = True
                self.config.setdefault("gnmi", {})
                return True
            if parents == ("grpc",):
                if line in {"tls-mutual", "certificate-authentication", "tlsv1-disable"}:
                    _put(self.config["gnmi"], line, True)
                    return True
                if m := re.fullmatch(r"port ([0-9]+)", line):
                    _put(self.config["gnmi"], "port", _uint(m[1], 0, 65535))
                    return True
            if parents == ("grpc",) and (m := re.fullmatch(r"server (\S+)", line)):
                name = _name(m[1])
                self.xr_servers[name] = _new(
                    self.config.setdefault("gnmi-server", []), "name", name
                )
                return True
            if parents and parents[0] == "grpc":
                if len(parents) != 2 or not (m := re.fullmatch(r"server (\S+)", parents[1])):
                    _fail()
                row = self.xr_servers.get(m[1])
                if row is None:
                    _fail()
                if line == "services gNMI":
                    _put(row, "service", "gNMI")
                    return True
                if m := re.fullmatch(r"port ([0-9]+)", line):
                    _put(row, "port", _uint(m[1], 1, 65535))
                    return True
                if m := re.fullmatch(r"vrf (\S+)", line):
                    _put(row, "vrf", _name(m[1]))
                    return True
                _fail()
            if not parents and line == "commit" and self.pending_xr:
                self.pending_xr = False
                _put(self.config, "explicit-commit", True)
                return True
            return False

        if profile == "nxos":
            if not parents and (m := re.fullmatch(r"grpc gnmi max-concurrent-call ([0-9]+)", line)):
                gnmi = self.config.setdefault("gnmi", {})
                _put(gnmi, "max-concurrent-call", _uint(m[1], 1, 16))
                return True
            if not parents and line in {"feature grpc", "feature openconfig"}:
                gnmi = self.config.setdefault("gnmi", {})
                key = {
                    "feature grpc": "grpc-enabled",
                    "feature openconfig": "openconfig-enabled",
                }[line]
                _put(gnmi, key, True)
                return True
            if not parents and line == "telemetry":
                self.nx_mode = True
                _put(self.config, "telemetry-enabled", True)
                return True
            if not self.nx_mode:
                return False
            if parents == ("telemetry",):
                for prefix, key in (
                    ("destination-group ", "nxos-destination"),
                    ("sensor-group ", "nxos-sensor"),
                    ("subscription ", "nxos-subscription"),
                ):
                    if line.startswith(prefix):
                        ident = _uint(line[len(prefix) :], 1, 65535)
                        _new(self.config.setdefault(key, []), "id", ident)
                        return True
                _fail()
            if len(parents) == 2 and parents[0] == "telemetry":
                header = parents[1]
                if header.startswith("destination-group "):
                    ident = _uint(header.split()[1], 1, 65535)
                    row = _find(self.config.setdefault("nxos-destination", []), "id", ident)
                    if m := re.fullmatch(
                        r"ip address ([0-9.]+) port ([0-9]+) protocol (grpc|http) encoding (gpb|json)",
                        line,
                        re.I,
                    ):
                        for key, value in (
                            ("address", _addr(m[1])),
                            ("port", _uint(m[2], 1, 65535)),
                            ("protocol", m[3].lower()),
                            ("encoding", m[4].lower()),
                        ):
                            _put(row, key, value)
                        return True
                elif header.startswith("sensor-group "):
                    ident = _uint(header.split()[1], 1, 65535)
                    row = _find(self.config.setdefault("nxos-sensor", []), "id", ident)
                    if line in {"data source YANG", "data-source YANG", "data-source DME"}:
                        _put(row, "data-source", line.split()[-1])
                        return True
                    if m := re.fullmatch(r"path (.+)", line):
                        _put(row, "path", _sensor_path(row.get("data-source"), m[1]))
                        return True
                elif header.startswith("subscription "):
                    ident = _uint(header.split()[1], 1, 65535)
                    row = _find(self.config.setdefault("nxos-subscription", []), "id", ident)
                    if m := re.fullmatch(r"snsr-grp ([0-9]+) sample-interval ([0-9]+)", line):
                        _put(row, "sensor-id", _uint(m[1], 1, 65535))
                        _put(row, "sample-interval", _uint(m[2], 0, 86_400_000))
                        return True
                    if m := re.fullmatch(r"dst-grp ([0-9]+)", line):
                        _put(row, "destination-id", _uint(m[1], 1, 65535))
                        return True
                _fail()
            return False

        if profile == "eos":
            header = "management api gnmi"
            if not parents and line == header:
                _put(self.config, "eos-gnmi-enabled", True)
                return True
            if parents and parents[0] == header:
                gnmi = self.config.setdefault("eos-gnmi", {})
                if len(parents) == 1:
                    if line == "no shutdown":
                        _put(gnmi, "enabled", True)
                        return True
                    if line == "provider eos-native":
                        _put(gnmi, "provider-eos-native", True)
                        return True
                    if line.startswith("transport grpc "):
                        _new(gnmi.setdefault("grpc-transport", []), "name", _name(line[15:]))
                        return True
                    _fail()
                rows = gnmi.get("grpc-transport")
                if (
                    len(parents) != 2
                    or not rows
                    or parents[1] != "transport grpc " + rows[-1]["name"]
                ):
                    _fail()
                row = rows[-1]
                for prefix, key in _EOS_OPTIONS.items():
                    if line.startswith(prefix):
                        value = line[len(prefix) :]
                        _put(row, key, _uint(value, 1, 65535) if key == "port" else _name(value))
                        return True
                if line in {"shutdown", "no shutdown"}:
                    _put(row, "shutdown", line == "shutdown")
                    return True
                if line == "authorization requests":
                    _put(row, "authorization-requests", True)
                    return True
                _fail()
        return False

    def data(self):
        # Keep the original unqualified default form lossless for existing models.
        api = self.config.get("eos-gnmi", {})
        if api.get("grpc-transport") == [{"name": "default"}]:
            return {
                **self.config,
                "eos-gnmi": {
                    **{k: v for k, v in api.items() if k != "grpc-transport"},
                    "transport": "grpc-default",
                },
            }
        return None if set(self.config) == {"profile"} else self.config


def validate(data):
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("profile"), str)
        or data["profile"] not in PROFILES
    ):
        _fail()
    p = data["profile"]
    allowed = {
        "iosxe": {"profile", "gnmi", "subscription"},
        "iosxr": {
            "profile",
            "model-driven",
            "explicit-commit",
            "destination-group",
            "sensor-group",
            "mdt-subscription",
            "gnmi",
            "gnmi-server",
        },
        "nxos": {
            "profile",
            "gnmi",
            "telemetry-enabled",
            "nxos-destination",
            "nxos-sensor",
            "nxos-subscription",
        },
        "eos": {"profile", "eos-gnmi-enabled", "eos-gnmi"},
    }[p]
    if set(data) - allowed or len(data) == 1:
        _fail()
    if p == "iosxe":
        if "gnmi" in data and data["gnmi"] != {"server-enabled": True}:
            _fail()
        rows = data.get("subscription", [])
        if not isinstance(rows, list):
            _fail()
        ids = set()
        for row in rows:
            if not isinstance(row, dict) or set(row) != {
                "id",
                "encoding",
                "filter",
                "source-address",
                "stream",
                "period-centiseconds",
                "receiver",
            }:
                _fail()
            if (
                type(row["id"]) is not int
                or not 1 <= row["id"] <= 4_294_967_295
                or row["id"] in ids
            ):
                _fail()
            ids.add(row["id"])
            if (
                row["encoding"] not in {"encode-kvgpb", "encode-tdl"}
                or row["stream"] != "yang-push"
            ):
                _fail()
            _path(row["filter"])
            _addr(row["source-address"])
            if (
                type(row["period-centiseconds"]) is not int
                or not 100 <= row["period-centiseconds"] <= 4_294_967_295
            ):
                _fail()
            rec = row["receiver"]
            if (
                not isinstance(rec, dict)
                or set(rec) != {"address", "port", "protocol"}
                or rec["protocol"] != "grpc-tcp"
            ):
                _fail()
            _addr(rec["address"])
            if type(rec["port"]) is not int or not 1 <= rec["port"] <= 65535:
                _fail()
        if not rows and "gnmi" not in data:
            _fail()
    elif p == "iosxr":
        if "explicit-commit" in data and data["explicit-commit"] is not True:
            _fail()
        agent = data.get("gnmi", {})
        if not isinstance(agent, dict):
            _fail()
        if agent:
            flags = {"tls-mutual", "certificate-authentication", "tlsv1-disable"}
            if agent.keys() - flags - {"port"} or data.get("gnmi-server"):
                _fail()
            if any(agent[key] is not True for key in flags & agent.keys()):
                _fail()
            if "port" in agent and (
                type(agent["port"]) is not int or not 0 <= agent["port"] <= 65535
            ):
                _fail()
            if "certificate-authentication" in agent and "tls-mutual" not in agent:
                _fail()
            if "explicit-commit" in data:
                _fail()
        elif ("gnmi" in data) != bool(data.get("gnmi-server")):
            _fail()
        if data.get("model-driven") is not True and not data.get("gnmi-server") and not agent:
            _fail()
        groups = {}
        for key, fields in (
            ("destination-group", {"name", "address", "port", "encoding", "protocol"}),
            ("sensor-group", {"name", "path"}),
            (
                "mdt-subscription",
                {"name", "sensor-group", "sample-interval", "destination", "source-interface"},
            ),
            ("gnmi-server", {"name", "service", "port", "vrf"}),
        ):
            rows = data.get(key, [])
            if not isinstance(rows, list):
                _fail()
            names = set()
            for row in rows:
                if (
                    not isinstance(row, dict)
                    or set(row) - fields
                    or "name" not in row
                    or row["name"] in names
                ):
                    _fail()
                names.add(row["name"])
                _name(row["name"])
            groups[key] = rows
        if data.get("model-driven") is True and not any(
            groups[key] for key in ("destination-group", "sensor-group", "mdt-subscription")
        ):
            _fail()
        for row in groups["destination-group"]:
            if set(row) != {"name", "address", "port", "encoding", "protocol"}:
                _fail()
            _addr(row["address"])
            if (
                type(row["port"]) is not int
                or not 1 <= row["port"] <= 65535
                or row["encoding"] != "self-describing-gpb"
                or row["protocol"] != "grpc"
            ):
                _fail()
        for row in groups["sensor-group"]:
            if set(row) != {"name", "path"}:
                _fail()
            _path(row["path"])
        for row in groups["mdt-subscription"]:
            if set(row) not in (
                {"name", "sensor-group", "sample-interval", "destination"},
                {"name", "sensor-group", "sample-interval", "destination", "source-interface"},
            ):
                _fail()
            if row["sensor-group"] not in {r["name"] for r in groups["sensor-group"]} or row[
                "destination"
            ] not in {r["name"] for r in groups["destination-group"]}:
                _fail()
            if (
                type(row["sample-interval"]) is not int
                or not 0 <= row["sample-interval"] <= 86_400_000
            ):
                _fail()
            if "source-interface" in row and not _IFACE.fullmatch(row["source-interface"]):
                _fail()
        for row in groups["gnmi-server"]:
            if (
                set(row) != {"name", "service", "port", "vrf"}
                or row["service"] != "gNMI"
                or type(row["port"]) is not int
                or not 1 <= row["port"] <= 65535
            ):
                _fail()
            _name(row["vrf"])
    elif p == "nxos":
        gnmi = data.get("gnmi", {})
        if (
            not isinstance(gnmi, dict)
            or set(gnmi) - {"grpc-enabled", "openconfig-enabled", "max-concurrent-call"}
            or any(v is not True for k, v in gnmi.items() if k != "max-concurrent-call")
        ):
            _fail()
        if "openconfig-enabled" in gnmi and not gnmi.get("grpc-enabled"):
            _fail()
        if "max-concurrent-call" in gnmi and (
            not gnmi.get("grpc-enabled")
            or type(gnmi["max-concurrent-call"]) is not int
            or not 1 <= gnmi["max-concurrent-call"] <= 16
        ):
            _fail()
        if "telemetry-enabled" in data and data["telemetry-enabled"] is not True:
            _fail()
        dests, sensors, subs = (
            data.get(k, []) for k in ("nxos-destination", "nxos-sensor", "nxos-subscription")
        )
        for key, rows in (("destination", dests), ("sensor", sensors), ("subscription", subs)):
            if not isinstance(rows, list):
                _fail()
            if len({row.get("id") for row in rows if isinstance(row, dict)}) != len(rows):
                _fail()
        for row in dests:
            if not isinstance(row, dict) or set(row) != {
                "id",
                "address",
                "port",
                "protocol",
                "encoding",
            }:
                _fail()
            _addr(row["address"])
            if (
                type(row["id"]) is not int
                or not 1 <= row["id"] <= 65535
                or type(row["port"]) is not int
                or not 1 <= row["port"] <= 65535
                or row["protocol"] not in {"grpc", "http"}
                or row["encoding"] not in {"gpb", "json"}
            ):
                _fail()
        for row in sensors:
            if (
                not isinstance(row, dict)
                or set(row) != {"id", "data-source", "path"}
                or type(row["id"]) is not int
                or not 1 <= row["id"] <= 65535
                or row["data-source"] not in {"YANG", "DME"}
            ):
                _fail()
            _sensor_path(row["data-source"], row["path"])
        sensor_sources = {r["id"]: r["data-source"] for r in sensors}
        destinations = {r["id"] for r in dests}
        for row in subs:
            if not isinstance(row, dict) or set(row) != {
                "id",
                "sensor-id",
                "sample-interval",
                "destination-id",
            }:
                _fail()
            if any(
                type(row[k]) is not int or not 1 <= row[k] <= 65535
                for k in ("id", "sensor-id", "destination-id")
            ):
                _fail()
            if (
                type(row["sample-interval"]) is not int
                or not 0 <= row["sample-interval"] <= 86_400_000
                or (row["sample-interval"] == 0 and sensor_sources.get(row["sensor-id"]) != "DME")
            ):
                _fail()
            if row["sensor-id"] not in sensor_sources or row["destination-id"] not in destinations:
                _fail()
        if subs and not data.get("telemetry-enabled"):
            _fail()
        if data.get("telemetry-enabled") and not (dests or sensors or subs):
            _fail()
        if not any((gnmi, data.get("telemetry-enabled"), dests, sensors, subs)):
            _fail()
    else:
        gnmi = data.get("eos-gnmi")
        if (
            data.get("eos-gnmi-enabled") is not True
            or not isinstance(gnmi, dict)
            or not gnmi
            or ("enabled" in gnmi and gnmi["enabled"] is not True)
            or ("provider-eos-native" in gnmi and gnmi["provider-eos-native"] is not True)
            or set(gnmi) - {"enabled", "transport", "grpc-transport", "provider-eos-native"}
        ):
            _fail()
        if "transport" in gnmi and (
            gnmi["transport"] != "grpc-default" or "grpc-transport" in gnmi
        ):
            _fail()
        if "grpc-transport" in gnmi:
            rows = gnmi["grpc-transport"]
            if not isinstance(rows, list) or not rows or rows == [{"name": "default"}]:
                _fail()
            seen = set()
            for row in rows:
                if not isinstance(row, dict) or set(row) - {
                    "name",
                    "authorization-requests",
                    "shutdown",
                    *_EOS_OPTIONS.values(),
                }:
                    _fail()
                name = _name(row.get("name"))
                if name in seen:
                    _fail()
                seen.add(name)
                if "shutdown" in row and type(row["shutdown"]) is not bool:
                    _fail()
                if "authorization-requests" in row and row["authorization-requests"] is not True:
                    _fail()
                if "port" in row and (
                    type(row["port"]) is not int or not 1 <= row["port"] <= 65535
                ):
                    _fail()
                for key in ("vrf", "ip-access-group", "ssl-profile"):
                    if key in row:
                        _name(row[key])


def render(profile, data):
    validate(data)
    if profile != data["profile"]:
        _fail()
    out = []
    if profile == "iosxe":
        if data.get("gnmi"):
            out.append("gnxi server\n")
        for row in data.get("subscription", []):
            out.extend(
                (
                    f"telemetry ietf subscription {row['id']}\n",
                    f" encoding {row['encoding']}\n",
                    f" filter xpath {row['filter']}\n",
                    f" source-address {row['source-address']}\n",
                    " stream yang-push\n",
                    f" update-policy periodic {row['period-centiseconds']}\n",
                    f" receiver ip address {row['receiver']['address']} {row['receiver']['port']} protocol grpc-tcp\n",
                )
            )
    elif profile == "iosxr":
        if data.get("model-driven"):
            out.append("telemetry model-driven\n")
            for row in data.get("destination-group", []):
                out.extend(
                    (
                        f" destination-group {row['name']}\n",
                        f"  address-family ipv4 {row['address']} port {row['port']}\n",
                        f"   encoding {row['encoding']}\n",
                        f"   protocol {row['protocol']}\n",
                    )
                )
            for row in data.get("sensor-group", []):
                out.extend((f" sensor-group {row['name']}\n", f"  sensor-path {row['path']}\n"))
            for row in data.get("mdt-subscription", []):
                out.extend(
                    (
                        f" subscription {row['name']}\n",
                        f"  sensor-group-id {row['sensor-group']} sample-interval {row['sample-interval']}\n",
                        f"  destination-id {row['destination']}\n",
                    )
                )
                if "source-interface" in row:
                    out.append(f"  source-interface {row['source-interface']}\n")
        if agent := data.get("gnmi"):
            out.append("grpc\n")
            if "port" in agent:
                out.append(f" port {agent['port']}\n")
            for flag in ("tlsv1-disable", "tls-mutual", "certificate-authentication"):
                if flag in agent:
                    out.append(f" {flag}\n")
        for row in data.get("gnmi-server", []):
            out.extend(
                (
                    "grpc\n",
                    f" server {row['name']}\n",
                    f"  services {row['service']}\n",
                    f"  port {row['port']}\n",
                    f"  vrf {row['vrf']}\n",
                )
            )
        if data.get("explicit-commit"):
            out.append("commit\n")
    elif profile == "nxos":
        gnmi = data.get("gnmi", {})
        for field, command in (
            ("grpc-enabled", "feature grpc"),
            ("openconfig-enabled", "feature openconfig"),
        ):
            if gnmi.get(field):
                out.append(command + "\n")
        if "max-concurrent-call" in gnmi:
            out.append(f"grpc gnmi max-concurrent-call {gnmi['max-concurrent-call']}\n")
        if data.get("telemetry-enabled"):
            out.append("telemetry\n")
            for row in data.get("nxos-destination", []):
                out.extend(
                    (
                        f" destination-group {row['id']}\n",
                        f"  ip address {row['address']} port {row['port']} protocol {row['protocol'].upper()} encoding {row['encoding'].upper()}\n",
                    )
                )
            for row in data.get("nxos-sensor", []):
                out.extend(
                    (
                        f" sensor-group {row['id']}\n",
                        f"  data-source {row['data-source']}\n",
                        f"  path {row['path']}\n",
                    )
                )
            for row in data.get("nxos-subscription", []):
                out.extend(
                    (
                        f" subscription {row['id']}\n",
                        f"  snsr-grp {row['sensor-id']} sample-interval {row['sample-interval']}\n",
                        f"  dst-grp {row['destination-id']}\n",
                    )
                )
    else:
        out.append("management api gnmi\n")
        if "transport" in data["eos-gnmi"]:
            out.append("   transport grpc default\n")
        for row in data["eos-gnmi"].get("grpc-transport", []):
            out.append(f"   transport grpc {row['name']}\n")
            if "shutdown" in row:
                out.append("      shutdown\n" if row["shutdown"] else "      no shutdown\n")
            for prefix, key in _EOS_OPTIONS.items():
                if key in row:
                    out.append(f"      {prefix}{row[key]}\n")
            if row.get("authorization-requests"):
                out.append("      authorization requests\n")
        if data["eos-gnmi"].get("provider-eos-native"):
            out.append("   provider eos-native\n")
        if data["eos-gnmi"].get("enabled"):
            out.append("   no shutdown\n")
    return "".join(out)
