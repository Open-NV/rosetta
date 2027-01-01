"""Arista DCBX application priorities, ETS settings and Ethernet participation."""

import re

from .model import ConfigError

PROFILES = {"eos"}
_PORT = re.compile(r"Ethernet[1-9][0-9]*(?:/[1-9][0-9]*){0,2}")
_SELECTORS = ("ether", "tcp-sctp", "tcp-sctp-udp", "udp")
_ROWS = {
    "dcbx-application": ("selector", "protocol-id", "priority"),
    "ets-map": ("cos", "traffic-class"),
    "ets-bandwidth": ("traffic-class", "percent"),
    "interface": ("name", "mode"),
}


def _require(condition):
    if not condition:
        raise ConfigError("Invalid or conflicting EOS DCBX setting")


def _number(value, low=0, high=7):
    _require(type(value) is int and low <= value <= high)


def validate(data):
    _require(isinstance(data, dict) and data.get("profile") == "eos")
    _require(len(data) > 1 and data.keys() <= set(_ROWS) | {"profile", "iscsi-priority"})
    if "iscsi-priority" in data:
        _number(data["iscsi-priority"])
    for key, fields in _ROWS.items():
        if key not in data:
            continue
        rows = data[key]
        _require(isinstance(rows, list) and rows)
        seen = set()
        for row in rows:
            _require(isinstance(row, dict) and row.keys() == set(fields))
            if key == "dcbx-application":
                selector = row["selector"]
                _require(selector in _SELECTORS)
                _number(row["protocol-id"], 1536 if selector == "ether" else 1, 65535)
                _number(row["priority"])
                if selector == "tcp-sctp" and "iscsi-priority" in data:
                    _require(row["protocol-id"] not in (860, 3260))
            elif key == "interface":
                _require(isinstance(row["name"], str) and _PORT.fullmatch(row["name"]))
                _require(row["mode"] in ("ieee", "cee", "none"))
            else:
                _number(row["traffic-class"])
                if key == "ets-map":
                    _number(row["cos"])
                else:
                    _number(row["percent"], 0, 100)
            identity = tuple(row[k] for k in fields[:-1])
            _require(identity not in seen)
            seen.add(identity)


class Projection:
    def __init__(self, platform):
        _require(platform == "eos")
        self.settings = {"profile": platform}

    def _add(self, key, *values):
        item = dict(zip(_ROWS[key], values, strict=True))
        self.settings.setdefault(key, []).append(item)
        return True

    def consume(self, statement):
        line = statement.command
        if not re.match(r"(?:(?:no|default) )?dcbx(?: |$)", line):
            return False
        if statement.parents:
            _require(len(statement.parents) == 1)
            header = re.fullmatch(r"interface (\S+)", statement.parents[0])
            mode = re.fullmatch(r"dcbx mode (ieee|cee|none)", line)
            _require(header and mode)
            return self._add("interface", header[1], mode[1])
        if m := re.fullmatch(r"dcbx application iscsi priority ([0-7])", line):
            _require("iscsi-priority" not in self.settings)
            self.settings["iscsi-priority"] = int(m[1])
            return True
        if m := re.fullmatch(
            r"dcbx application ([a-z-]+) ([1-9][0-9]{0,4}) priority ([0-7])", line
        ):
            return self._add("dcbx-application", m[1], int(m[2]), int(m[3]))
        if m := re.fullmatch(r"dcbx ets qos map cos ([0-7]) traffic-class ([0-7])", line):
            return self._add("ets-map", int(m[1]), int(m[2]))
        if m := re.fullmatch(r"dcbx ets traffic-class ([0-7]) bandwidth (0|[1-9][0-9]{0,2})", line):
            return self._add("ets-bandwidth", int(m[1]), int(m[2]))
        raise ConfigError("Unsupported EOS DCBX command or scope")

    def data(self):
        if len(self.settings) == 1:
            return None
        validate(self.settings)
        return self.settings


def render_definitions(profile, data):
    _require(profile == "eos")
    validate(data)
    lines = []
    if "iscsi-priority" in data:
        lines.append(f"dcbx application iscsi priority {data['iscsi-priority']}")
    for item in data.get("dcbx-application", []):
        lines.append(
            f"dcbx application {item['selector']} {item['protocol-id']} priority {item['priority']}"
        )
    for item in data.get("ets-map", []):
        lines.append(f"dcbx ets qos map cos {item['cos']} traffic-class {item['traffic-class']}")
    for item in data.get("ets-bandwidth", []):
        lines.append(f"dcbx ets traffic-class {item['traffic-class']} bandwidth {item['percent']}")
    return "".join(line + "\n" for line in lines)


def interface_commands(profile, data):
    _require(profile == "eos")
    validate(data)
    return {row["name"]: [f"dcbx mode {row['mode']}"] for row in data.get("interface", [])}


def applications(data):
    """Expand only the documented iSCSI alias for comparison, never for rendering."""
    rows = list(data.get("dcbx-application", ()))
    if "iscsi-priority" in data:
        rows.extend(
            {"selector": "tcp-sctp", "protocol-id": port, "priority": data["iscsi-priority"]}
            for port in (860, 3260)
        )
    return sorted(rows, key=lambda item: (item["selector"], item["protocol-id"]))


def review(device):
    settings = device["eos-dcbx"]
    issues = {"dcbx-lldp-peer-and-queue-review-required"}
    if sum(row["percent"] for row in settings.get("ets-bandwidth", [])) > 100:
        issues.add("dcbx-ets-bandwidth-over-100-percent")
    active = {row["name"] for row in settings.get("interface", []) if row["mode"] != "none"}
    if active and device.get("system", {}).get("config", {}).get("lldp-enabled") is False:
        issues.add("dcbx-lldp-globally-disabled")
    for port in device.get("interfaces", {}).get("interface", []):
        if port["name"] in active and any(
            port["config"].get(k) is False for k in ("lldp-transmit", "lldp-receive")
        ):
            issues.add("dcbx-lldp-direction-disabled")
    return issues
