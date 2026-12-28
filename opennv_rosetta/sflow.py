"""Strict profile-specific sFlow configuration projection."""

from __future__ import annotations

import ipaddress
import json
import re

from .model import ConfigError
from .native import Statement

PROFILES = {"ios", "eos", "nxos", "iosxr", "sonic", "vyos"}
_IFACE = re.compile(
    r"(?:GigabitEthernet|FastEthernet|HundredGigE|TenGigE|Ethernet|Port-Channel|Management|Loopback|Vlan)[0-9]+(?:/[0-9]+){0,3}(?:\.[0-9]+)?",
    re.I,
)
_VRF = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}")


def _fail():
    raise ConfigError("Invalid sFlow configuration")


def _int(text, low, high):
    if not isinstance(text, str) or not re.fullmatch(r"0|[1-9][0-9]{0,9}", text):
        _fail()
    value = int(text)
    if not low <= value <= high:
        _fail()
    return value


def _address(value):
    if not isinstance(value, str) or "%" in value:
        _fail()
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        _fail()


def _iface(value):
    if not isinstance(value, str) or not _IFACE.fullmatch(value):
        _fail()
    return value


class Projection:
    """Consume only the documented sFlow subset for the selected profile."""

    def __init__(self, profile: str):
        if profile not in PROFILES:
            raise ConfigError("Unsupported sFlow profile")
        self.profile = profile
        self.config: dict = {"profile": profile}

    @staticmethod
    def _put(row: dict, key: str, value):
        if key in row:
            raise ConfigError("Duplicate sFlow setting")
        row[key] = value

    def _row(self, key: str, ident: str, *, list_name: str | None = None) -> dict:
        rows = self.config.setdefault(list_name or key, [])
        row = next((item for item in rows if item[key] == ident), None)
        if row is None:
            row = {key: ident}
            rows.append(row)
        return row

    def consume(self, statement: Statement) -> bool:
        if not isinstance(statement, Statement):
            return False
        p, line, parents = self.profile, statement.command, statement.parents

        if p == "ios":
            if not parents and (m := re.fullmatch(r"sflow agent ip ([0-9.]+)", line)):
                self._put(self.config, "agent-address", _address(m[1]))
                return True
            if not parents and (
                m := re.fullmatch(
                    r"sflow collector id ([0-9]+) ip ([0-9.]+) port ([0-9]+) datagram-size ([0-9]+)",
                    line,
                )
            ):
                row = self._row("id", _int(m[1], 1, 2), list_name="collector")
                if set(row) != {"id"}:
                    raise ConfigError("Duplicate sFlow collector")
                row.update(
                    {
                        "address": _address(m[2]),
                        "port": _int(m[3], 1, 65535),
                        "datagram-size": _int(m[4], 1024, 9000),
                    }
                )
                return True
            if len(parents) == 1 and (m := re.fullmatch(r"interface (\S+)", parents[0])):
                if not line.startswith("sflow "):
                    return False
                name = _iface(m[1])
                if m := re.fullmatch(
                    r"sflow flow-sampling (input|output) id ([0-9]+) rate ([0-9]+) hdr-size ([0-9]+)",
                    line,
                ):
                    row = self._row("name", name, list_name="interface")
                    direction = m[1]
                    if direction in row:
                        raise ConfigError("Duplicate sFlow direction")
                    row[direction] = {
                        "collector-id": _int(m[2], 1, 2),
                        "rate": _int(m[3], 256, 1_073_741_823),
                        "header-size": _int(m[4], 18, 512),
                    }
                    return True
                if m := re.fullmatch(r"sflow counter-sampling id ([0-9]+) interval ([0-9]+)", line):
                    row = self._row("name", name, list_name="interface")
                    self._put(
                        row,
                        "counter-sampling",
                        {"collector-id": _int(m[1], 1, 2), "interval": _int(m[2], 2, 86400)},
                    )
                    return True
            return False

        if p == "eos" and not parents:
            if m := re.fullmatch(r"sflow destination ([0-9.]+)", line):
                rows = self.config.setdefault("eos-collector", [])
                address = _address(m[1])
                if address in [r["address"] for r in rows]:
                    raise ConfigError("Duplicate sFlow destination")
                rows.append({"address": address})
                return True
            if m := re.fullmatch(r"sflow polling-interval ([0-9]+)", line):
                self._put(self.config, "polling-interval", _int(m[1], 1, 3600))
                return True
            if m := re.fullmatch(r"sflow sample ([0-9]+)", line):
                self._put(self.config, "sample-rate", _int(m[1], 1, 4_294_967_295))
                return True
            if line == "sflow run":
                self._put(self.config, "enabled", True)
                return True
            return False

        if p == "nxos" and not parents:
            if line == "feature sflow":
                self._put(self.config, "enabled", True)
                return True
            if m := re.fullmatch(r"sflow collector-ip ([0-9.]+) vrf (\S+)", line):
                self._put(self.config, "nxos-collector", {"address": _address(m[1]), "vrf": m[2]})
                return True
            if m := re.fullmatch(
                r"sflow data-source interface (ethernet [0-9]+(?:/[0-9]+){0,2})", line, re.I
            ):
                rows = self.config.setdefault("data-source", [])
                name = m[1]
                if name in rows:
                    raise ConfigError("Duplicate sFlow data source")
                rows.append(name)
                return True
            return False

        if p == "iosxr":
            if not parents and (m := re.fullmatch(r"flow exporter-map (\S+)", line)):
                self._put(self.config, "exporter", {"name": m[1]})
                return True
            if not parents and (m := re.fullmatch(r"sampler-map (\S+)", line)):
                self._put(self.config, "sampler", {"name": m[1]})
                return True
            if not parents and (m := re.fullmatch(r"flow monitor-map (\S+)", line)):
                self._put(self.config, "monitor", {"name": m[1]})
                return True
            if not parents and (
                m := re.fullmatch(
                    r"hw-module profile netflow sflow-enable location ([0-9]+/[0-9]+/CPU[0-9]+)",
                    line,
                )
            ):
                self._put(self.config, "hardware", {"location": m[1]})
                return True
            if parents:
                if parents[0].startswith("flow exporter-map "):
                    row = self.config.get("exporter")
                    if row is None:
                        return False
                    if m := re.fullmatch(r"version sflow v5", line):
                        self._put(row, "version", "sflow-v5")
                    elif m := re.fullmatch(r"packet-length ([0-9]+)", line):
                        self._put(row, "packet-length", _int(m[1], 200, 9000))
                    elif m := re.fullmatch(r"transport udp ([0-9]+)", line):
                        self._put(row, "port", _int(m[1], 1, 65535))
                    elif m := re.fullmatch(r"source (\S+)", line):
                        self._put(row, "source-interface", _iface(m[1]))
                    elif m := re.fullmatch(r"source-address ([0-9.]+)", line):
                        self._put(row, "source-address", _address(m[1]))
                    elif m := re.fullmatch(r"destination ([0-9.]+)", line):
                        self._put(row, "destination", _address(m[1]))
                    else:
                        raise ConfigError("Unsupported IOS XR sFlow exporter setting")
                    return True
                if parents[0].startswith("sampler-map "):
                    row = self.config.get("sampler")
                    if row is None:
                        return False
                    if m := re.fullmatch(r"random ([0-9]+) out-of ([0-9]+)", line):
                        self._put(row, "numerator", _int(m[1], 1, 1_000_000))
                        self._put(row, "denominator", _int(m[2], 1, 1_000_000_000))
                        return True
                    raise ConfigError("Unsupported IOS XR sFlow sampler setting")
                if parents[0].startswith("flow monitor-map "):
                    row = self.config.get("monitor")
                    if row is None:
                        return False
                    if line == "record sflow":
                        self._put(row, "record", "sflow")
                    elif line == "sflow options":
                        self._put(row, "options", {})
                    elif m := re.fullmatch(r"exporter (\S+)", line):
                        self._put(row, "exporter", m[1])
                    elif "sflow options" in parents:
                        opts = row.setdefault("options", {})
                        if line in {"extended-router", "extended-gateway"}:
                            self._put(opts, line, True)
                        elif m := re.fullmatch(r"if-counters polling-interval ([0-9]+)", line):
                            self._put(opts, "counter-polling-interval", _int(m[1], 1, 86400))
                        elif m := re.fullmatch(r"(input|output) ifindex physical", line):
                            self._put(opts, m[1] + "-ifindex", "physical")
                        elif m := re.fullmatch(r"sample-header size ([0-9]+)", line):
                            self._put(opts, "sample-header-size", _int(m[1], 128, 343))
                        else:
                            raise ConfigError("Unsupported IOS XR sFlow monitor option")
                    else:
                        raise ConfigError("Unsupported IOS XR sFlow monitor setting")
                    return True
                if len(parents) == 1 and (m := re.fullmatch(r"interface (\S+)", parents[0])):
                    if not line.startswith("flow datalinkframesection "):
                        return False
                    interface_name = _iface(m[1])
                    if m := re.fullmatch(
                        r"flow datalinkframesection monitor-map (\S+) sampler (\S+) ingress", line
                    ):
                        self._put(
                            self._row("name", interface_name, list_name="interface"),
                            "attachment",
                            {"monitor": m[1], "sampler": m[2], "direction": "ingress"},
                        )
                        return True
            return False

        if p == "sonic" and statement.parents:
            (table,) = statement.parents
            if table in {"SFLOW", "SFLOW_COLLECTOR", "SFLOW_SESSION"} and any(
                "-" in key or key in {"name", "port"} or not isinstance(value, str)
                for key, value in statement.fields.items()
            ):
                raise ConfigError("Invalid native sFlow field")
            if table == "SFLOW" and statement.command == "global":
                row = self.config.setdefault("sonic-global", {})
                if row:
                    raise ConfigError("Duplicate SONiC sFlow global row")
                for key, value in (statement.fields or {}).items():
                    row[key.replace("_", "-")] = value
                return True
            if table == "SFLOW_COLLECTOR":
                rows = self.config.setdefault("sonic-collector", [])
                rows.append(
                    {
                        "name": statement.command,
                        **{k.replace("_", "-"): v for k, v in (statement.fields or {}).items()},
                    }
                )
                return True
            if table == "SFLOW_SESSION":
                rows = self.config.setdefault("sonic-session", [])
                rows.append(
                    {
                        "port": statement.command,
                        **{k.replace("_", "-"): v for k, v in (statement.fields or {}).items()},
                    }
                )
                return True
        if p == "vyos" and statement.fields:
            return self._vyos(tuple(statement.fields))
        return False

    def _vyos(self, fields: tuple[str, ...]) -> bool:
        prefix = ("set", "system", "sflow")
        if fields[:3] != prefix:
            return False
        tail = fields[3:]
        if len(tail) == 2 and tail[0] == "agent-interface":
            self._put(self.config, "agent-interface", tail[1])
            return True
        if len(tail) == 2 and tail[0] == "interface":
            rows = self.config.setdefault("interface", [])
            if any(row["name"] == tail[1] for row in rows):
                raise ConfigError("Duplicate sFlow interface")
            rows.append({"name": tail[1]})
            return True
        if len(tail) == 2 and tail[0] in {"sampling-rate", "polling", "drop-monitor-limit"}:
            bounds = {
                "sampling-rate": (1, 4_294_967_295),
                "polling": (1, 86400),
                "drop-monitor-limit": (1, 65535),
            }[tail[0]]
            self._put(self.config, tail[0], _int(tail[1], *bounds))
            return True
        if tail == ("enable-egress",):
            self._put(self.config, "enable-egress", True)
            return True
        if len(tail) in {2, 4} and tail[0] == "server":
            if len(tail) == 4 and tail[2] != "port":
                raise ConfigError("Malformed VyOS sFlow server")
            address = _address(tail[1])
            port = _int(tail[3], 1, 65535) if len(tail) == 4 and tail[2] == "port" else 6343
            rows = self.config.setdefault("vyos-server", [])
            if address in [row["address"] for row in rows]:
                raise ConfigError("Duplicate VyOS sFlow server")
            rows.append({"address": address, "port": port})
            return True
        raise ConfigError("Unsupported VyOS sFlow setting")

    def data(self) -> dict | None:
        if set(self.config) == {"profile"}:
            return None
        validate(self.config)
        return self.config

    def config_db(self) -> dict:
        return config_db(self.config)


def validate(data: dict) -> None:
    if not isinstance(data, dict) or data.get("profile") not in PROFILES:
        _fail()
    profile = data["profile"]
    allowed = {
        "ios": {"profile", "agent-address", "collector", "interface"},
        "eos": {"profile", "eos-collector", "polling-interval", "sample-rate", "enabled"},
        "nxos": {"profile", "enabled", "nxos-collector", "data-source"},
        "iosxr": {"profile", "exporter", "sampler", "monitor", "interface", "hardware"},
        "sonic": {"profile", "sonic-global", "sonic-collector", "sonic-session"},
        "vyos": {
            "profile",
            "agent-interface",
            "interface",
            "sampling-rate",
            "polling",
            "vyos-server",
            "enable-egress",
            "drop-monitor-limit",
        },
    }[profile]
    if set(data) - allowed:
        _fail()
    if profile == "ios":
        if "agent-address" in data and _address(data["agent-address"]) != data["agent-address"]:
            _fail()
        collectors = data.get("collector", [])
        if not isinstance(collectors, list) or len(collectors) > 2:
            _fail()
        ids = set()
        for row in collectors:
            if not isinstance(row, dict) or set(row) != {"id", "address", "port", "datagram-size"}:
                _fail()
            if type(row["id"]) is not int or not 1 <= row["id"] <= 2 or row["id"] in ids:
                _fail()
            ids.add(row["id"])
            if (
                _address(row["address"]) != row["address"]
                or not _num(row["port"], 1, 65535)
                or not _num(row["datagram-size"], 1024, 9000)
            ):
                _fail()
        _validate_interfaces(data.get("interface", []), "ios")
    elif profile == "eos":
        if "enabled" in data and data["enabled"] is not True:
            _fail()
        if "polling-interval" in data and not _num(data["polling-interval"], 1, 3600):
            _fail()
        if "sample-rate" in data and not _num(data["sample-rate"], 1, 4_294_967_295):
            _fail()
        _validate_collectors(data.get("eos-collector", []))
    elif profile == "nxos":
        if "enabled" in data and data["enabled"] is not True:
            _fail()
        if "nxos-collector" in data:
            row = data["nxos-collector"]
            if (
                not isinstance(row, dict)
                or set(row) != {"address", "vrf"}
                or _address(row["address"]) != row["address"]
                or not isinstance(row["vrf"], str)
                or not _VRF.fullmatch(row["vrf"])
            ):
                _fail()
        sources = data.get("data-source", [])
        if not isinstance(sources, list) or len(sources) != len(set(sources)):
            _fail()
        for name in sources:
            if not isinstance(name, str) or not re.fullmatch(
                r"ethernet [0-9]+(?:/[0-9]+){0,2}", name, re.I
            ):
                _fail()
    elif profile == "iosxr":
        _validate_xr(data)
    elif profile == "sonic":
        _validate_sonic(data)
    elif profile == "vyos":
        if "agent-interface" in data:
            _vyos_iface(data["agent-interface"])
        interfaces = data.get("interface", [])
        if not isinstance(interfaces, list):
            _fail()
        names = set()
        for row in interfaces:
            if not isinstance(row, dict) or set(row) != {"name"} or row["name"] in names:
                _fail()
            _vyos_iface(row["name"])
            names.add(row["name"])
        for key, low, high in (
            ("sampling-rate", 1, 4_294_967_295),
            ("polling", 1, 86400),
            ("drop-monitor-limit", 1, 65535),
        ):
            if key in data and not _num(data[key], low, high):
                _fail()
        if "enable-egress" in data and type(data["enable-egress"]) is not bool:
            _fail()
        servers = data.get("vyos-server", [])
        if not isinstance(servers, list):
            _fail()
        seen = set()
        for row in servers:
            if (
                not isinstance(row, dict)
                or set(row) != {"address", "port"}
                or _address(row["address"]) != row["address"]
                or not _num(row["port"], 1, 65535)
                or row["address"] in seen
            ):
                _fail()
            seen.add(row["address"])


def _num(value, low, high):
    return type(value) is int and low <= value <= high


def _vyos_iface(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"(?:lo|eth[0-9]+|bond[0-9]+|br[0-9]+|vlan[0-9]+|dummy[0-9]+)", value
    ):
        _fail()


def _validate_collectors(rows):
    if not isinstance(rows, list) or len(rows) > 8:
        _fail()
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) not in ({"address"}, {"address", "port"}):
            _fail()
        address = _address(row["address"])
        if address != row["address"] or address in seen:
            _fail()
        seen.add(address)
        if "port" in row and not _num(row["port"], 1, 65535):
            _fail()


def _validate_interfaces(rows, profile):
    if not isinstance(rows, list):
        _fail()
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or "name" not in row or row["name"] in seen:
            _fail()
        _iface(row["name"])
        seen.add(row["name"])
        if profile == "ios":
            if set(row) - {"name", "input", "output", "counter-sampling"} or len(row) == 1:
                _fail()
            for direction in ("input", "output"):
                if direction in row:
                    item = row[direction]
                    if (
                        not isinstance(item, dict)
                        or set(item) != {"collector-id", "rate", "header-size"}
                        or not _num(item["collector-id"], 1, 2)
                        or not _num(item["rate"], 256, 1_073_741_823)
                        or not _num(item["header-size"], 18, 512)
                    ):
                        _fail()
            if "counter-sampling" in row:
                item = row["counter-sampling"]
                if (
                    not isinstance(item, dict)
                    or set(item) != {"collector-id", "interval"}
                    or not _num(item["collector-id"], 1, 2)
                    or not _num(item["interval"], 2, 86400)
                ):
                    _fail()
        else:
            if set(row) != {"name", "attachment"}:
                _fail()


def _validate_xr(data):
    for key in ("exporter", "sampler", "monitor"):
        if key not in data or not isinstance(data[key], dict):
            _fail()
    exp, sampler, monitor = data["exporter"], data["sampler"], data["monitor"]
    if set(exp) != {
        "name",
        "version",
        "packet-length",
        "port",
        "source-interface",
        "source-address",
        "destination",
    }:
        _fail()
    if (
        not _VRF.fullmatch(exp["name"])
        or exp["version"] != "sflow-v5"
        or not _num(exp["packet-length"], 200, 9000)
        or not _num(exp["port"], 1, 65535)
    ):
        _fail()
    _iface(exp["source-interface"])
    if (
        _address(exp["source-address"]) != exp["source-address"]
        or _address(exp["destination"]) != exp["destination"]
    ):
        _fail()
    if (
        set(sampler) != {"name", "numerator", "denominator"}
        or not _VRF.fullmatch(sampler["name"])
        or not _num(sampler["numerator"], 1, 1_000_000)
        or not _num(sampler["denominator"], 1, 1_000_000_000)
    ):
        _fail()
    if (
        set(monitor) != {"name", "record", "exporter", "options"}
        or not _VRF.fullmatch(monitor["name"])
        or monitor["record"] != "sflow"
        or monitor["exporter"] != exp["name"]
    ):
        _fail()
    options = monitor["options"]
    allowed = {
        "extended-router",
        "extended-gateway",
        "counter-polling-interval",
        "input-ifindex",
        "output-ifindex",
        "sample-header-size",
    }
    if not isinstance(options, dict) or not options or set(options) - allowed:
        _fail()
    for flag in ("extended-router", "extended-gateway"):
        if flag in options and type(options[flag]) is not bool:
            _fail()
    if "counter-polling-interval" in options and not _num(
        options["counter-polling-interval"], 1, 86400
    ):
        _fail()
    for field in ("input-ifindex", "output-ifindex"):
        if field in options and options[field] != "physical":
            _fail()
    if "sample-header-size" in options and not _num(options["sample-header-size"], 128, 343):
        _fail()
    _validate_interfaces(data.get("interface", []), "iosxr")
    for row in data.get("interface", []):
        attachment = row["attachment"]
        if (
            set(attachment) != {"monitor", "sampler", "direction"}
            or attachment["monitor"] != monitor["name"]
            or attachment["sampler"] != sampler["name"]
            or attachment["direction"] != "ingress"
        ):
            _fail()
    if "hardware" in data:
        hw = data["hardware"]
        if (
            not isinstance(hw, dict)
            or set(hw) != {"location"}
            or not re.fullmatch(r"[0-9]+/[0-9]+/CPU[0-9]+", hw["location"])
        ):
            _fail()


def _validate_sonic(data):
    if "sonic-global" in data:
        row = data["sonic-global"]
        allowed = {
            "admin-state",
            "polling-interval",
            "sample-direction",
            "agent-id",
            "drop-monitor-limit",
        }
        if not isinstance(row, dict) or not row or set(row) - allowed:
            _fail()
        if "admin-state" in row and row["admin-state"] not in {"up", "down"}:
            _fail()
        if "polling-interval" in row and not _decimal(
            row["polling-interval"], 0, 300, allow_zero=True
        ):
            _fail()
        if "sample-direction" in row and row["sample-direction"] not in {"rx", "tx", "both"}:
            _fail()
        if "agent-id" in row:
            _iface(row["agent-id"])
        if "drop-monitor-limit" in row and not _decimal(
            row["drop-monitor-limit"], 0, 500, allow_zero=True
        ):
            _fail()
    collectors = data.get("sonic-collector", [])
    if not isinstance(collectors, list) or len(collectors) > 2:
        _fail()
    names = set()
    for row in collectors:
        if (
            not isinstance(row, dict)
            or set(row) - {"name", "collector-ip", "collector-port", "collector-vrf"}
            or "collector-ip" not in row
        ):
            _fail()
        if (
            not isinstance(row.get("name"), str)
            or not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", row["name"])
            or row["name"] in names
        ):
            _fail()
        names.add(row["name"])
        if _address(row["collector-ip"]) != row["collector-ip"]:
            _fail()
        if "collector-port" in row and not _decimal(row["collector-port"], 1, 65535):
            _fail()
        if "collector-vrf" in row and row["collector-vrf"] not in {"default", "mgmt"}:
            _fail()
    sessions = data.get("sonic-session", [])
    if not isinstance(sessions, list):
        _fail()
    ports = set()
    for row in sessions:
        if (
            not isinstance(row, dict)
            or set(row) - {"port", "admin-state", "sample-rate", "sample-direction"}
            or not isinstance(row.get("port"), str)
        ):
            _fail()
        if (
            row["port"] in ports
            or row["port"] != "all"
            and not re.fullmatch(r"Ethernet[0-9]+", row["port"])
        ):
            _fail()
        ports.add(row["port"])
        if "admin-state" in row and row["admin-state"] not in {"up", "down"}:
            _fail()
        if "sample-rate" in row and (
            row["port"] == "all" or not _decimal(row["sample-rate"], 256, 8_388_608)
        ):
            _fail()
        if "sample-direction" in row and row["sample-direction"] not in {"rx", "tx", "both"}:
            _fail()


def _decimal(value, low, high, allow_zero=False):
    if not isinstance(value, str) or not re.fullmatch(r"0|[1-9][0-9]{0,9}", value):
        return False
    parsed = int(value)
    if allow_zero and parsed == 0:
        return True
    return low <= parsed <= high


def render(profile: str, data: dict) -> str:
    validate(data)
    if data["profile"] != profile:
        raise ConfigError("sFlow data requires its source profile")
    if profile == "sonic":
        return json.dumps(_config_db(data), indent=2, sort_keys=True) + "\n"
    lines = []
    if profile == "ios":
        if address := data.get("agent-address"):
            lines.append(f"sflow agent ip {address}")
        for row in data.get("collector", []):
            lines.append(
                f"sflow collector id {row['id']} ip {row['address']} port {row['port']} datagram-size {row['datagram-size']}"
            )
    elif profile == "eos":
        for row in data.get("eos-collector", []):
            lines.append(f"sflow destination {row['address']}")
        if "polling-interval" in data:
            lines.append(f"sflow polling-interval {data['polling-interval']}")
        if "sample-rate" in data:
            lines.append(f"sflow sample {data['sample-rate']}")
        if data.get("enabled"):
            lines.append("sflow run")
    elif profile == "nxos":
        if data.get("enabled"):
            lines.append("feature sflow")
        if row := data.get("nxos-collector"):
            lines.append(f"sflow collector-ip {row['address']} vrf {row['vrf']}")
        for name in data.get("data-source", []):
            lines.append(f"sflow data-source interface {name}")
    elif profile == "iosxr":
        exp, sampler, monitor = data["exporter"], data["sampler"], data["monitor"]
        lines.extend(
            (
                f"flow exporter-map {exp['name']}",
                " version sflow v5",
                f" packet-length {exp['packet-length']}",
                f" transport udp {exp['port']}",
                f" source {exp['source-interface']}",
                f" source-address {exp['source-address']}",
                f" destination {exp['destination']}",
                f"sampler-map {sampler['name']}",
                f" random {sampler['numerator']} out-of {sampler['denominator']}",
                f"flow monitor-map {monitor['name']}",
                " record sflow",
                " sflow options",
            )
        )
        options = monitor["options"]
        for flag in ("extended-router", "extended-gateway"):
            if options.get(flag):
                lines.append(f"  {flag}")
        if "counter-polling-interval" in options:
            lines.append(f"  if-counters polling-interval {options['counter-polling-interval']}")
        for direction in ("input", "output"):
            if options.get(direction + "-ifindex"):
                lines.append(f"  {direction} ifindex physical")
        if "sample-header-size" in options:
            lines.append(f"  sample-header size {options['sample-header-size']}")
        lines.append(f" exporter {monitor['exporter']}")
        if hw := data.get("hardware"):
            lines.append(f"hw-module profile netflow sflow-enable location {hw['location']}")
    elif profile == "vyos":
        if data.get("agent-interface"):
            lines.append(f"set system sflow agent-interface {data['agent-interface']}")
        for row in data.get("interface", []):
            lines.append(f"set system sflow interface {row['name']}")
        for key in ("sampling-rate", "polling", "drop-monitor-limit"):
            if key in data:
                lines.append(f"set system sflow {key} {data[key]}")
        for row in data.get("vyos-server", []):
            lines.append(f"set system sflow server {row['address']} port {row['port']}")
        if data.get("enable-egress"):
            lines.append("set system sflow enable-egress")
    return "".join(line + "\n" for line in lines)


def _config_db(data):
    result = {}
    if "sonic-global" in data:
        result["SFLOW"] = {
            "global": {
                key.replace("-", "_"): str(value) for key, value in data["sonic-global"].items()
            }
        }
    if "sonic-collector" in data:
        result["SFLOW_COLLECTOR"] = {
            row["name"]: {
                key.replace("-", "_"): str(value) for key, value in row.items() if key != "name"
            }
            for row in data["sonic-collector"]
        }
    if "sonic-session" in data:
        result["SFLOW_SESSION"] = {
            row["port"]: {
                key.replace("-", "_"): str(value) for key, value in row.items() if key != "port"
            }
            for row in data["sonic-session"]
        }
    return result


def config_db(data: dict) -> dict:
    """Return native CONFIG_DB tables for one validated SONiC sFlow model."""
    validate(data)
    if data["profile"] != "sonic":
        raise ConfigError("CONFIG_DB rendering requires SONiC")
    return _config_db(data)


def interface_lines(profile: str, name: str, data: dict) -> list[str]:
    validate(data)
    if data["profile"] != profile:
        raise ConfigError("sFlow data requires its source profile")
    row = next((item for item in data.get("interface", []) if item.get("name") == name), None)
    if not row:
        return []
    lines = []
    if profile == "ios":
        for direction in ("input", "output"):
            if item := row.get(direction):
                lines.append(
                    f"sflow flow-sampling {direction} id {item['collector-id']} rate {item['rate']} hdr-size {item['header-size']}"
                )
        if item := row.get("counter-sampling"):
            lines.append(
                f"sflow counter-sampling id {item['collector-id']} interval {item['interval']}"
            )
    elif profile == "iosxr":
        item = row["attachment"]
        lines.append(
            f"flow datalinkframesection monitor-map {item['monitor']} sampler {item['sampler']} {item['direction']}"
        )
    else:
        raise ConfigError("sFlow interface lines are unsupported on this profile")
    return lines
