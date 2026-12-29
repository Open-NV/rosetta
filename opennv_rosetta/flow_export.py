"""Typed, profile-specific NetFlow, IPFIX, and cFlowd configuration."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError
from .native import Statement
from .ospfv3 import interface_name as normalized_interface_name

PROFILES = {"ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr", "eos", "vyos"}
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,31}")
IFACE = re.compile(
    r"(?i)(?:(?:GigabitEthernet|FastEthernet|TenGigabitEthernet|TenGigE|HundredGigE|Ethernet|"
    r"Loopback|Port-channel|Vlan|Gi|Fa|Te|Hu|Eth|Po|Et|lo|eth)[ ]?[0-9]+(?:/[0-9]+){0,3}(?:\.[0-9]+)?)"
)


def _fail():
    raise ConfigError("Invalid or unsupported flow-export configuration")


def _name(value):
    if not isinstance(value, str) or not NAME.fullmatch(value):
        _fail()
    return value


def _uint(value, low, high):
    if not isinstance(value, str) or not re.fullmatch(r"0|[1-9][0-9]{0,9}", value):
        _fail()
    number = int(value)
    if not low <= number <= high:
        _fail()
    return number


def _leaf_uint(value, low, high):
    if type(value) is not int or not low <= value <= high:
        _fail()


def _address(value):
    if not isinstance(value, str) or "%" in value:
        _fail()
    try:
        address = ipaddress.ip_address(value)
        if address.version != 4:
            _fail()
        return str(address)
    except ValueError:
        _fail()


def _ip_literal(value):
    if not isinstance(value, str) or "%" in value:
        _fail()
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        _fail()


def _collector_address(value):
    address = _address(value)
    parsed = ipaddress.ip_address(address)
    if parsed.is_multicast or parsed.is_unspecified or parsed.is_loopback:
        _fail()
    return address


def _collector_literal(value):
    address = ipaddress.ip_address(value)
    return not (address.is_multicast or address.is_unspecified or address.is_loopback)


def _unicast_literal(value):
    address = ipaddress.ip_address(value)
    if address.is_multicast or address.is_unspecified:
        return False
    return not (address.version == 4 and address.is_reserved)


VRF_NAME = re.compile(r"[A-Za-z0-9_-]{1,15}")
VRF_INTERFACE_PREFIX = re.compile(
    r"^(?:bond|br|dum|eth|lan|eno|ens|enp|enx|gnv|ipoe|l2tp|l2tpeth|vtun|ppp|peth|tun|vti|vxlan|wg|wlan|wwan|\d)\d*(?:\.\d+)?(?:v.+)?",
)


def _vyos_vrf(value):
    if (
        not isinstance(value, str)
        or not VRF_NAME.fullmatch(value)
        or value == "lo"
        or VRF_INTERFACE_PREFIX.match(value)
    ):
        _fail()
    return value


def _vyos_interface(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,15}", value):
        _fail()
    return value


def _iface(value):
    if not isinstance(value, str) or not IFACE.fullmatch(value):
        _fail()
    return value


def _profile_iface(profile, value):
    value = _iface(value)
    try:
        return normalized_interface_name(profile, value)
    except ConfigError:
        _fail()


def _put(row, key, value):
    if key in row:
        _fail()
    row[key] = value


def _find(rows, key, value):
    for row in rows:
        if row[key] == value:
            return row
    row = {key: value}
    rows.append(row)
    return row


class Projection:
    """Collect a small documented flow-export subset for one source profile."""

    def __init__(self, profile):
        if profile not in PROFILES:
            _fail()
        self.profile = profile
        self.config = {"profile": profile}
        self._xr_mode = None
        self._bare_collectors = set()

    def prepare(self, statements):
        """Select XR NetFlow map syntax before sFlow consumes shared map headers."""
        if self.profile != "iosxr":
            return
        netflow = False
        sflow = False
        for statement in statements:
            if not isinstance(statement, Statement):
                continue
            line = statement.command
            if (
                line.startswith("flow exporter-map ")
                or line.startswith("flow monitor-map ")
                or line.startswith("sampler-map ")
            ):
                continue
            if line.startswith(
                (
                    "version v9",
                    "version ipfix",
                    "record ipv4",
                    "record ipv6",
                    "flow datalinkframesection monitor ",
                )
            ):
                netflow = True
            if line.startswith(
                ("version sflow", "record sflow", "flow datalinkframesection monitor-map ")
            ):
                sflow = True
        if netflow and sflow:
            _fail()
        self._xr_mode = "netflow" if netflow else "sflow" if sflow else None

    def data(self):
        if set(self.config) == {"profile"}:
            return None
        validate(self.config)
        return self.config

    def consume(self, statement: Statement) -> bool:
        if not isinstance(statement, Statement):
            return False
        p, line, parents = self.profile, statement.command, statement.parents

        if p == "iosxe_sdwan":
            if parents == ("policy",) and line in {"flow-visibility", "flow-visibility-ipv6"}:
                row = self.config.setdefault("visibility", {})
                _put(row, "ipv4" if line == "flow-visibility" else "ipv6", True)
                return True
            return False

        if p == "ios" and not parents:
            if m := re.fullmatch(r"ip flow-export destination ([0-9.]+) ([0-9]+)", line):
                row = self.config.setdefault("legacy-export", {})
                _put(row, "destination", _address(m[1]))
                _put(row, "port", _uint(m[2], 1, 65535))
                return True
            if m := re.fullmatch(r"ip flow-export version (5|9)", line):
                row = self.config.setdefault("legacy-export", {})
                _put(row, "version", int(m[1]))
                return True

        if p in {"ios", "iosxe", "nxos"}:
            if not parents:
                if p == "nxos" and line == "feature netflow":
                    _put(self.config, "enabled", True)
                    return True
                if m := re.fullmatch(r"flow record (\S+)", line):
                    _find(self.config.setdefault("flow-record", []), "flow-name", _name(m[1]))
                    return True
                if m := re.fullmatch(r"flow exporter (\S+)", line):
                    _find(self.config.setdefault("flow-exporter", []), "flow-name", _name(m[1]))
                    return True
                if m := re.fullmatch(r"flow monitor (\S+)", line):
                    _find(self.config.setdefault("flow-monitor", []), "flow-name", _name(m[1]))
                    return True
            if parents:
                root = parents[-1]
                if root.startswith("flow record "):
                    row = _find(
                        self.config.setdefault("flow-record", []), "flow-name", _name(root[12:])
                    )
                    if m := re.fullmatch(
                        r"match (ipv4 source address|ipv4 destination address|transport source-port|transport destination-port)",
                        line,
                    ):
                        values = row.setdefault("match", [])
                        if line[6:] in values:
                            _fail()
                        values.append(line[6:])
                        return True
                    if m := re.fullmatch(r"collect (counter (?:bytes|packets)(?: long)?)", line):
                        values = row.setdefault("collect", [])
                        if m[1] in values:
                            _fail()
                        values.append(m[1])
                        return True
                exporter_parent = next(
                    (item for item in reversed(parents) if item.startswith("flow exporter ")), None
                )
                if exporter_parent:
                    row = _find(
                        self.config.setdefault("flow-exporter", []),
                        "flow-name",
                        _name(exporter_parent[14:]),
                    )
                    if m := re.fullmatch(r"destination ([0-9.]+)", line):
                        _put(row, "destination", _address(m[1]))
                    elif m := re.fullmatch(r"source (\S+)", line):
                        _put(row, "source-interface", _iface(m[1]))
                    elif m := re.fullmatch(r"transport udp ([0-9]+)", line):
                        _put(row, "port", _uint(m[1], 1, 65535))
                    elif m := re.fullmatch(r"export-protocol (netflow-v9|ipfix)", line):
                        _put(row, "version", m[1])
                    elif p == "nxos" and (m := re.fullmatch(r"version ([59])", line)):
                        _put(row, "version", "netflow-v" + m[1])
                    elif p == "nxos" and (
                        m := re.fullmatch(r"template data timeout ([0-9]+)", line)
                    ):
                        _put(row, "template-timeout", _uint(m[1], 1, 86400))
                    else:
                        _fail()
                    return True
                if root.startswith("flow monitor "):
                    row = _find(
                        self.config.setdefault("flow-monitor", []), "flow-name", _name(root[13:])
                    )
                    if m := re.fullmatch(r"record (\S+)", line):
                        _put(row, "record", _name(m[1]))
                    elif m := re.fullmatch(r"exporter (\S+)", line):
                        _put(row, "exporter", _name(m[1]))
                    elif m := re.fullmatch(r"cache timeout active ([0-9]+)", line):
                        _put(row, "active-timeout", _uint(m[1], 1, 86400))
                    return True
                if len(parents) == 1 and (parent := re.fullmatch(r"interface (.+)", parents[0])):
                    if p == "ios" and line in {"ip flow ingress", "ip flow egress"}:
                        name = _profile_iface(p, parent[1])
                        _put(
                            _find(self.config.setdefault("flow-interface", []), "flow-name", name),
                            "direction",
                            line[8:],
                        )
                        return True
                    if m := re.fullmatch(r"ip flow monitor (\S+) (input|output)", line):
                        name = _profile_iface(p, parent[1])
                        _put(
                            _find(self.config.setdefault("flow-interface", []), "flow-name", name),
                            "attachment",
                            {"monitor": _name(m[1]), "direction": m[2]},
                        )
                        return True
            return False

        if p == "iosxr":
            if self._xr_mode != "netflow":
                return False
            if not parents:
                if m := re.fullmatch(r"flow exporter-map (\S+)", line):
                    _find(self.config.setdefault("flow-exporter", []), "flow-name", _name(m[1]))
                    return True
                if m := re.fullmatch(r"sampler-map (\S+)", line):
                    _find(self.config.setdefault("flow-sampler", []), "flow-name", _name(m[1]))
                    return True
                if m := re.fullmatch(r"flow monitor-map (\S+)", line):
                    _find(self.config.setdefault("flow-monitor", []), "flow-name", _name(m[1]))
                    return True
            if parents:
                root = parents[-1]
                exporter_parent = next(
                    (item for item in reversed(parents) if item.startswith("flow exporter-map ")),
                    None,
                )
                if exporter_parent:
                    row = _find(
                        self.config.setdefault("flow-exporter", []),
                        "flow-name",
                        _name(exporter_parent[18:]),
                    )
                    if m := re.fullmatch(r"destination ([0-9.]+)", line):
                        _put(row, "destination", _address(m[1]))
                    elif m := re.fullmatch(r"source (\S+)", line):
                        _put(row, "source-interface", _iface(m[1]))
                    elif m := re.fullmatch(r"transport udp ([0-9]+)", line):
                        _put(row, "port", _uint(m[1], 1, 65535))
                    elif line == "version v9":
                        _put(row, "version", "v9")
                    elif line == "version ipfix":
                        _put(row, "version", "ipfix")
                    elif m := re.fullmatch(r"template data timeout ([0-9]+)", line):
                        _put(row, "template-timeout", _uint(m[1], 1, 86400))
                    elif m := re.fullmatch(r"options interface-table timeout ([0-9]+)", line):
                        _put(row, "interface-table-timeout", _uint(m[1], 1, 86400))
                    else:
                        _fail()
                    return True
                if root.startswith("sampler-map "):
                    row = _find(
                        self.config.setdefault("flow-sampler", []), "flow-name", _name(root[12:])
                    )
                    if m := re.fullmatch(r"random ([0-9]+) out-of ([0-9]+)", line):
                        _put(row, "numerator", _uint(m[1], 1, 65535))
                        _put(row, "denominator", _uint(m[2], 1, 65535))
                        return True
                    _fail()
                if root.startswith("flow monitor-map "):
                    row = _find(
                        self.config.setdefault("flow-monitor", []), "flow-name", _name(root[17:])
                    )
                    if m := re.fullmatch(r"record (ipv4|ipv6)", line):
                        _put(row, "record", m[1])
                    elif m := re.fullmatch(r"exporter-map (\S+)", line):
                        _put(row, "exporter", _name(m[1]))
                    elif m := re.fullmatch(r"cache timeout active ([0-9]+)", line):
                        _put(row, "active-timeout", _uint(m[1], 1, 86400))
                    else:
                        _fail()
                    return True
                if len(parents) == 1 and (parent := re.fullmatch(r"interface (.+)", parents[0])):
                    if m := re.fullmatch(
                        r"flow datalinkframesection monitor (\S+) sampler (\S+) ingress", line
                    ):
                        row = _find(
                            self.config.setdefault("flow-interface", []),
                            "flow-name",
                            _profile_iface(p, parent[1]),
                        )
                        _put(
                            row,
                            "attachment",
                            {
                                "monitor": _name(m[1]),
                                "sampler": _name(m[2]),
                                "direction": "ingress",
                            },
                        )
                        return True
            return False

        if p == "eos":
            if not parents and line in {"flow tracking sampled", "flow tracking hardware"}:
                kind = line.split()[2]
                _put(self.config, "mode", kind)
                return True
            if parents:
                if parents[-1] in {"flow tracking sampled", "flow tracking hardware"}:
                    if m := re.fullmatch(r"sample ([0-9]+)", line):
                        _put(self.config, "sample-rate", _uint(m[1], 1, 4294967295))
                        return True
                    if m := re.fullmatch(r"tracker (\S+)", line):
                        _find(self.config.setdefault("flow-tracker", []), "flow-name", _name(m[1]))
                        return True
                    if line == "no shutdown":
                        _put(self.config, "enabled", True)
                        return True
                if parents[-1].startswith("tracker "):
                    row = _find(
                        self.config.setdefault("flow-tracker", []),
                        "flow-name",
                        _name(parents[-1][8:]),
                    )
                    if line == "record export on inactive timeout 60000":
                        _put(row, "inactive-timeout", 60000)
                    elif line == "record export on interval 30000":
                        _put(row, "interval", 30000)
                    elif line == "no shutdown":
                        _put(row, "enabled", True)
                    elif m := re.fullmatch(r"exporter (\S+)", line):
                        _put(row, "exporter-name", _name(m[1]))
                    else:
                        _fail()
                    return True
                if parents[-1].startswith("exporter "):
                    row = _find(
                        self.config.setdefault("flow-exporter", []),
                        "flow-name",
                        _name(parents[-1][9:]),
                    )
                    if m := re.fullmatch(r"collector ([0-9.]+) port ([0-9]+)", line):
                        _put(
                            row,
                            "collector",
                            {"address": _address(m[1]), "port": _uint(m[2], 1, 65535)},
                        )
                    elif m := re.fullmatch(r"local interface (\S+)", line):
                        _put(row, "source-interface", _iface(m[1]))
                    elif m := re.fullmatch(r"template interval ([0-9]+)", line):
                        _put(row, "template-interval", _uint(m[1], 1, 86400000))
                    elif line == "no shutdown":
                        _put(row, "enabled", True)
                    else:
                        _fail()
                    return True
                if len(parents) == 1 and (parent := re.fullmatch(r"interface (.+)", parents[0])):
                    if m := re.fullmatch(r"flow tracker (sampled|hardware) (\S+)", line):
                        row = _find(
                            self.config.setdefault("flow-interface", []),
                            "flow-name",
                            _iface(parent[1]),
                        )
                        _put(row, "attachment", {"mode": m[1], "tracker": _name(m[2])})
                        return True
            return False

        if p == "vyos" and statement.fields:
            fields = statement.fields
            if fields == ("set", "system", "flow-accounting", "enable-egress"):
                _put(self.config, "enable-egress", True)
                return True
            if len(fields) == 5 and fields[:4] == ("set", "system", "flow-accounting", "vrf"):
                _put(self.config, "vrf", _vyos_vrf(fields[4]))
                return True
            if fields[:4] != ("set", "system", "flow-accounting", "netflow"):
                return False
            tail = fields[4:]
            if len(tail) == 2 and tail[0] == "interface":
                rows = self.config.setdefault("flow-interface", [])
                name = _vyos_interface(tail[1])
                if any(row["flow-name"] == name for row in rows):
                    _fail()
                rows.append({"flow-name": name})
            elif len(tail) == 2 and tail[0] == "version" and tail[1] in {"5", "9", "10"}:
                _put(self.config, "version", int(tail[1]))
            elif len(tail) == 2 and tail[0] in {"active-timeout", "inactive-timeout"}:
                _put(self.config, tail[0], _uint(tail[1], 0, 2147483647))
            elif len(tail) == 2 and tail[0] == "sampling-rate":
                _put(self.config, "sampling-rate", _uint(tail[1], 0, 4294967295))
            elif len(tail) == 2 and tail[0] == "max-flows":
                _put(self.config, "max-flows", _uint(tail[1], 0, 4294967295))
            elif len(tail) == 2 and tail[0] == "engine-id":
                _put(self.config, "engine-id", tail[1])
            elif len(tail) >= 2 and tail[0] == "server":
                address = _ip_literal(tail[1])
                rows = self.config.setdefault("flow-collector", [])
                row = _find(rows, "flow-address", address)
                if not _collector_literal(address):
                    _fail()
                if len(tail) == 2:
                    if address in self._bare_collectors or set(row) != {"flow-address"}:
                        _fail()
                    self._bare_collectors.add(address)
                elif address in self._bare_collectors:
                    _fail()
                elif len(tail) == 4 and tail[2] == "port":
                    _put(row, "port", _uint(tail[3], 1025, 65535))
                elif len(tail) == 4 and tail[2] == "source-address":
                    source = _ip_literal(tail[3])
                    if ipaddress.ip_address(source).version != ipaddress.ip_address(
                        address
                    ).version or not _unicast_literal(source):
                        _fail()
                    _put(row, "source-address", source)
                elif len(tail) == 4 and tail[2] == "source-interface":
                    _put(row, "source-interface", _vyos_interface(tail[3]))
                else:
                    _fail()
            else:
                _fail()
            return True
        return False


def validate(data):
    if not isinstance(data, dict) or data.get("profile") not in PROFILES:
        _fail()
    p = data["profile"]
    common = {"profile"}
    allowed = {
        "ios": common
        | {"legacy-export", "flow-record", "flow-exporter", "flow-monitor", "flow-interface"},
        "iosxe": common | {"flow-record", "flow-exporter", "flow-monitor", "flow-interface"},
        "iosxe_sdwan": common | {"visibility"},
        "nxos": common
        | {"enabled", "flow-record", "flow-exporter", "flow-monitor", "flow-interface"},
        "iosxr": common | {"flow-exporter", "flow-sampler", "flow-monitor", "flow-interface"},
        "eos": common
        | {"mode", "sample-rate", "flow-tracker", "flow-exporter", "flow-interface", "enabled"},
        "vyos": common
        | {
            "version",
            "flow-interface",
            "flow-collector",
            "active-timeout",
            "inactive-timeout",
            "sampling-rate",
            "max-flows",
            "engine-id",
            "enable-egress",
            "vrf",
        },
    }[p]
    if set(data) - allowed:
        _fail()
    if p == "iosxe_sdwan":
        row = data.get("visibility")
        if (
            not isinstance(row, dict)
            or set(row) - {"ipv4", "ipv6"}
            or not row
            or any(v is not True for v in row.values())
        ):
            _fail()
        return
    if p == "ios" and "legacy-export" in data:
        row = data["legacy-export"]
        if not isinstance(row, dict) or set(row) != {"destination", "port", "version"}:
            _fail()
        if _address(row["destination"]) != row["destination"] or row["version"] not in {5, 9}:
            _fail()
        _leaf_uint(row["port"], 1, 65535)
    records = data.get("flow-record", [])
    if not isinstance(records, list):
        _fail()
    record_names = set()
    for row in records:
        if (
            not isinstance(row, dict)
            or set(row) - {"flow-name", "match", "collect"}
            or "flow-name" not in row
        ):
            _fail()
        _name(row["flow-name"])
        if row["flow-name"] in record_names:
            _fail()
        record_names.add(row["flow-name"])
        for key in ("match", "collect"):
            values = row.get(key, [])
            allowed_values = (
                {
                    "ipv4 source address",
                    "ipv4 destination address",
                    "transport source-port",
                    "transport destination-port",
                }
                if key == "match"
                else {
                    "counter bytes",
                    "counter packets",
                    "counter bytes long",
                    "counter packets long",
                }
            )
            if (
                not isinstance(values, list)
                or not values
                or len(values) != len(set(values))
                or not set(values) <= allowed_values
            ):
                _fail()
    exporter_names = set()
    for row in data.get("flow-exporter", []):
        exporter_fields = {
            "flow-name",
            "destination",
            "source-interface",
            "port",
            "version",
            "template-timeout",
            "interface-table-timeout",
            "template-interval",
            "collector",
            "enabled",
        }
        if not isinstance(row, dict) or "flow-name" not in row or set(row) - exporter_fields:
            _fail()
        _name(row["flow-name"])
        if row["flow-name"] in exporter_names:
            _fail()
        exporter_names.add(row["flow-name"])
        if "destination" in row and _address(row["destination"]) != row["destination"]:
            _fail()
        if "collector" in row:
            collector = row["collector"]
            if (
                not isinstance(collector, dict)
                or set(collector) != {"address", "port"}
                or _collector_address(collector["address"]) != collector["address"]
            ):
                _fail()
            _leaf_uint(collector["port"], 1, 65535)
        if "port" in row:
            _leaf_uint(row["port"], 1, 65535)
        if "source-interface" in row:
            _iface(row["source-interface"])
        if "template-timeout" in row:
            _leaf_uint(row["template-timeout"], 1, 86400)
        if "interface-table-timeout" in row:
            _leaf_uint(row["interface-table-timeout"], 1, 86400)
        if "template-interval" in row:
            _leaf_uint(row["template-interval"], 1, 86400000)
        if "enabled" in row and row["enabled"] is not True:
            _fail()
        if p in {"ios", "iosxe", "nxos", "iosxr"} and not {"destination", "port"} <= set(row):
            _fail()
        if p == "iosxr" and row.get("version") not in {"v9", "ipfix"}:
            _fail()
        if p == "nxos" and row.get("version") not in {"netflow-v5", "netflow-v9"}:
            _fail()
        if p == "iosxe" and "version" in row and row["version"] not in {"netflow-v9", "ipfix"}:
            _fail()
        if p == "eos" and not {"collector", "source-interface", "template-interval"} <= set(row):
            _fail()
    monitor_names = set()
    for row in data.get("flow-monitor", []):
        if (
            not isinstance(row, dict)
            or "flow-name" not in row
            or set(row) - {"flow-name", "record", "exporter", "active-timeout"}
            or not {"record", "exporter"} <= set(row)
        ):
            _fail()
        _name(row["flow-name"])
        if row["flow-name"] in monitor_names:
            _fail()
        monitor_names.add(row["flow-name"])
        if "record" in row:
            _name(row["record"])
        if "exporter" in row:
            _name(row["exporter"])
        if "active-timeout" in row:
            _leaf_uint(row["active-timeout"], 1, 86400)
    interfaces = data.get("flow-interface", [])
    if not isinstance(interfaces, list):
        _fail()
    names = set()
    for row in interfaces:
        if not isinstance(row, dict) or "flow-name" not in row or row["flow-name"] in names:
            _fail()
        _vyos_interface(row["flow-name"]) if p == "vyos" else _iface(row["flow-name"])
        names.add(row["flow-name"])
        if set(row) - {"flow-name", "direction", "attachment"}:
            _fail()
        if "direction" in row and (p != "ios" or row["direction"] not in {"ingress", "egress"}):
            _fail()
        if "attachment" in row:
            item = row["attachment"]
            if p in {"ios", "iosxe", "nxos"}:
                if (
                    not isinstance(item, dict)
                    or set(item) != {"monitor", "direction"}
                    or item["direction"] not in {"input", "output"}
                ):
                    _fail()
                _name(item["monitor"])
            elif p == "iosxr":
                if (
                    not isinstance(item, dict)
                    or set(item) != {"monitor", "sampler", "direction"}
                    or item["direction"] != "ingress"
                ):
                    _fail()
                _name(item["monitor"])
                _name(item["sampler"])
            elif p == "eos":
                if (
                    not isinstance(item, dict)
                    or set(item) != {"mode", "tracker"}
                    or item["mode"] not in {"sampled", "hardware"}
                ):
                    _fail()
                _name(item["tracker"])
            else:
                _fail()
    if p == "eos":
        if data.get("mode") not in {"sampled", "hardware"}:
            _fail()
        trackers = data.get("flow-tracker", [])
        if not isinstance(trackers, list) or not trackers:
            _fail()
        seen_trackers = set()
        for row in trackers:
            if (
                not isinstance(row, dict)
                or "flow-name" not in row
                or set(row)
                - {"flow-name", "inactive-timeout", "interval", "enabled", "exporter-name"}
            ):
                _fail()
            _name(row["flow-name"])
            if row["flow-name"] in seen_trackers:
                _fail()
            seen_trackers.add(row["flow-name"])
            for key, value in (("inactive-timeout", 60000), ("interval", 30000)):
                if key in row and row[key] != value:
                    _fail()
            if "enabled" in row and row["enabled"] is not True:
                _fail()
            if "exporter-name" in row:
                _name(row["exporter-name"])
        if "sample-rate" in data:
            _leaf_uint(data["sample-rate"], 1, 4294967295)
    if p == "vyos":
        if "version" in data and (
            type(data["version"]) is not int or data["version"] not in {5, 9, 10}
        ):
            _fail()
        for key in ("active-timeout", "inactive-timeout"):
            if key in data:
                _leaf_uint(data[key], 0, 2147483647)
        if "sampling-rate" in data:
            _leaf_uint(data["sampling-rate"], 0, 4294967295)
        if "max-flows" in data:
            _leaf_uint(data["max-flows"], 0, 4294967295)
        if "enable-egress" in data and data["enable-egress"] is not True:
            _fail()
        if "vrf" in data:
            _vyos_vrf(data["vrf"])
        if "engine-id" in data:
            engine_id = data["engine-id"]
            version = data.get("version", 9)
            if not isinstance(engine_id, str):
                _fail()
            if version == 5:
                if re.fullmatch(r"(?:0|[1-9][0-9]{0,2})", engine_id):
                    _leaf_uint(int(engine_id), 0, 255)
                elif m := re.fullmatch(r"(0|[1-9][0-9]{0,2}):(0|[1-9][0-9]{0,2})", engine_id):
                    _leaf_uint(int(m[1]), 0, 255)
                    _leaf_uint(int(m[2]), 0, 255)
                else:
                    _fail()
            elif re.fullmatch(r"0|[1-9][0-9]{0,9}", engine_id):
                _leaf_uint(int(engine_id), 0, 4294967295)
            else:
                _fail()
        collectors = data.get("flow-collector", [])
        if not isinstance(collectors, list) or not collectors:
            _fail()
        collector_addresses = set()
        for row in collectors:
            address = (
                _ip_literal(row["flow-address"])
                if isinstance(row, dict) and "flow-address" in row
                else None
            )
            if (
                not isinstance(row, dict)
                or "flow-address" not in row
                or set(row) - {"flow-address", "port", "source-address", "source-interface"}
                or address is None
                or not _collector_literal(address)
                or address != row["flow-address"]
                or address in collector_addresses
                or {"source-address", "source-interface"} <= set(row)
            ):
                _fail()
            collector_addresses.add(address)
            if "port" in row:
                _leaf_uint(row["port"], 1025, 65535)
            if "source-address" in row:
                source = _ip_literal(row["source-address"])
                if (
                    source != row["source-address"]
                    or ipaddress.ip_address(source).version
                    != ipaddress.ip_address(row["flow-address"]).version
                    or not _unicast_literal(source)
                ):
                    _fail()
            if "source-interface" in row:
                _vyos_interface(row["source-interface"])
        interfaces = data.get("flow-interface", [])
        if not isinstance(interfaces, list) or not interfaces:
            _fail()
    for row in data.get("flow-sampler", []):
        if not isinstance(row, dict) or set(row) != {"flow-name", "numerator", "denominator"}:
            _fail()
        _name(row["flow-name"])
        _leaf_uint(row["numerator"], 1, 65535)
        _leaf_uint(row["denominator"], 1, 65535)


def interface_names(data):
    validate(data)
    return {row["flow-name"] for row in data.get("flow-interface", [])}


def interface_lines(profile, name, data):
    validate(data)
    if profile != data["profile"]:
        _fail()
    name = _profile_iface(profile, name)
    row = next((item for item in data.get("flow-interface", []) if item["flow-name"] == name), None)
    if row is None:
        return []
    if profile == "ios" and "direction" in row:
        return ["ip flow " + row["direction"]]
    if "attachment" in row:
        item = row["attachment"]
        if profile in {"ios", "iosxe", "nxos"}:
            return [f"ip flow monitor {item['monitor']} {item['direction']}"]
        if profile == "iosxr":
            return [
                f"flow datalinkframesection monitor {item['monitor']} sampler {item['sampler']} {item['direction']}"
            ]
        if profile == "eos":
            return [f"flow tracker {item['mode']} {item['tracker']}"]
    return []


def render(profile, data):
    validate(data)
    if profile != data["profile"]:
        _fail()
    lines = []
    if profile == "iosxe_sdwan":
        vis = data["visibility"]
        lines.append("policy")
        if vis.get("ipv4"):
            lines.append(" flow-visibility")
        if vis.get("ipv6"):
            lines.append(" flow-visibility-ipv6")
    elif profile == "ios" and "legacy-export" in data:
        exp = data["legacy-export"]
        lines.extend(
            [
                f"ip flow-export destination {exp['destination']} {exp['port']}",
                f"ip flow-export version {exp['version']}",
            ]
        )
    if profile in {"ios", "iosxe", "nxos"}:
        if profile == "nxos" and data.get("enabled"):
            lines.append("feature netflow")
        for row in data.get("flow-record", []):
            lines.append(f"flow record {row['flow-name']}")
            lines.extend(" match " + item for item in row.get("match", []))
            lines.extend(" collect " + item for item in row.get("collect", []))
        for row in data.get("flow-exporter", []):
            lines.append(f"flow exporter {row['flow-name']}")
            for key, command in (
                ("destination", "destination"),
                ("source-interface", "source"),
                ("port", "transport udp"),
            ):
                if key in row:
                    lines.append(f" {command} {row[key]}")
            if "version" in row:
                value = row["version"]
                if profile == "nxos" and value.startswith("netflow-v"):
                    lines.append(" version " + value[-1])
                else:
                    lines.append(" export-protocol " + value)
        for row in data.get("flow-monitor", []):
            lines.append(f"flow monitor {row['flow-name']}")
            if "record" in row:
                lines.append(f" record {row['record']}")
            if "exporter" in row:
                lines.append(f" exporter {row['exporter']}")
            if "active-timeout" in row:
                lines.append(f" cache timeout active {row['active-timeout']}")
    elif profile == "iosxr":
        for row in data.get("flow-exporter", []):
            lines.append(f"flow exporter-map {row['flow-name']}")
            for key, command in (
                ("destination", "destination"),
                ("source-interface", "source"),
                ("port", "transport udp"),
                ("version", "version"),
            ):
                if key in row:
                    lines.append(f" {command} {row[key]}")
            if "template-timeout" in row:
                lines.append(f"  template data timeout {row['template-timeout']}")
            if "interface-table-timeout" in row:
                lines.append(f"  options interface-table timeout {row['interface-table-timeout']}")
        for row in data.get("flow-sampler", []):
            lines.extend(
                [
                    f"sampler-map {row['flow-name']}",
                    f" random {row['numerator']} out-of {row['denominator']}",
                ]
            )
        for row in data.get("flow-monitor", []):
            lines.append(f"flow monitor-map {row['flow-name']}")
            if "record" in row:
                lines.append(f" record {row['record']}")
            if "exporter" in row:
                lines.append(f" exporter-map {row['exporter']}")
            if "active-timeout" in row:
                lines.append(f" cache timeout active {row['active-timeout']}")
    elif profile == "eos":
        mode = data["mode"]
        lines.append(f"flow tracking {mode}")
        if mode == "sampled" and "sample-rate" in data:
            lines.append(f" sample {data['sample-rate']}")
        for row in data.get("flow-tracker", []):
            lines.append(f" tracker {row['flow-name']}")
            if "inactive-timeout" in row:
                lines.append(f"  record export on inactive timeout {row['inactive-timeout']}")
            if "interval" in row:
                lines.append(f"  record export on interval {row['interval']}")
            if "exporter-name" in row:
                exp = next(
                    item
                    for item in data.get("flow-exporter", [])
                    if item["flow-name"] == row["exporter-name"]
                )
                lines.append(f"  exporter {exp['flow-name']}")
                if "collector" in exp:
                    c = exp["collector"]
                    lines.append(f"   collector {c['address']} port {c['port']}")
                if "source-interface" in exp:
                    lines.append(f"   local interface {exp['source-interface']}")
                if "template-interval" in exp:
                    lines.append(f"   template interval {exp['template-interval']}")
                if exp.get("enabled"):
                    lines.append("   no shutdown")
        if data.get("enabled"):
            lines.append(" no shutdown")
    elif profile == "vyos":
        if data.get("enable-egress"):
            lines.append("set system flow-accounting enable-egress")
        if "version" in data:
            lines.append(f"set system flow-accounting netflow version {data['version']}")
        if "engine-id" in data:
            lines.append(f"set system flow-accounting netflow engine-id {data['engine-id']}")
        if "max-flows" in data:
            lines.append(f"set system flow-accounting netflow max-flows {data['max-flows']}")
        for row in data["flow-collector"]:
            base = f"set system flow-accounting netflow server {row['flow-address']}"
            if "port" in row:
                lines.append(base + f" port {row['port']}")
            elif len(row) == 1:
                lines.append(base)
            if "source-address" in row:
                lines.append(base + f" source-address {row['source-address']}")
            if "source-interface" in row:
                lines.append(base + f" source-interface {row['source-interface']}")
        for key in ("active-timeout", "inactive-timeout", "sampling-rate"):
            if key in data:
                lines.append(f"set system flow-accounting netflow {key} {data[key]}")
        for row in data.get("flow-interface", []):
            lines.append(f"set system flow-accounting netflow interface {row['flow-name']}")
        if "vrf" in data:
            lines.append(f"set system flow-accounting vrf {data['vrf']}")
    return "".join(line + "\n" for line in lines)
