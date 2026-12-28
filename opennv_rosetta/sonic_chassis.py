"""Explicit SONiC chassis, internal ASIC thermal polling and VoQ Ethernet settings."""

import re

from .model import ConfigError

PROFILES = {"sonic"}
UINT32 = 2**32 - 1
MODULE = re.compile(r"(?:LINE-CARD|FABRIC-CARD|DPU)[0-9]+|SWITCH-HOST")
HOST = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9.-]{0,61}[A-Za-z0-9])?")
ASIC = re.compile(r"[Aa][Ss][Ii][Cc][0-9]{1,2}")
PORT = re.compile(r"Ethernet[0-9]{1,120}")
CHASSIS = {"power-on-delay": (0, UINT32), "graceful-shutdown-timeout": (0, UINT32)}
VOQ = {
    "core-index": (0, 7),
    "core-port-index": (0, 65535),
    "num-voq": (1, 8),
    "speed": (1, 800000),
    "switch-id": (0, 65535),
    "system-port-id": (0, UINT32),
}
SENSORS = {
    "ASIC_SENSORS_POLLER_INTERVAL": ("interval", "interval"),
    "ASIC_SENSORS_POLLER_STATUS": ("admin_status", "enabled"),
}


def _check(valid):
    if not valid:
        raise ConfigError("Invalid SONiC chassis, thermal poller or Ethernet system-port setting")


def _number(value):
    _check(isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]{0,9}", value))
    return int(value)


def _bounded(value, low, high):
    _check(type(value) is int and low <= value <= high)


def _rows(data, key):
    if key in data:
        rows = data[key]
        _check(isinstance(rows, list) and rows and all(isinstance(row, dict) for row in rows))
        return rows
    return []


def validate(data):
    _check(isinstance(data, dict) and data.get("profile") == "sonic" and len(data) > 1)
    _check(set(data) <= {"profile", "thermal-poller", "module", "system-port"})
    if "thermal-poller" in data:
        poller = data["thermal-poller"]
        _check(isinstance(poller, dict) and poller and set(poller) <= {"enabled", "interval"})
        if "enabled" in poller:
            _check(type(poller["enabled"]) is bool)
        if "interval" in poller:
            _bounded(poller["interval"], 1, 999)
    names = set()
    for row in _rows(data, "module"):
        name = row.get("name")
        _check(isinstance(name, str) and MODULE.fullmatch(name) and name not in names)
        names.add(name)
        _check(len(row) > 1 and set(row) <= {"name", "admin-status", *CHASSIS})
        if "admin-status" in row:
            _check(row["admin-status"] in ("up", "down"))
        for key, bounds in CHASSIS.items():
            if key in row:
                _check(name == "SWITCH-HOST")
                _bounded(row[key], *bounds)
    ports = set()
    ids = set()
    # A complete row is required for the offline topology check. Partial
    # CONFIG_DB updates would require a reliable baseline to resolve.
    for row in _rows(data, "system-port"):
        _check(set(row) == {"hostname", "asic", "interface", *VOQ})
        identity = (row["hostname"], row["asic"], row["interface"])
        _check(
            all(
                isinstance(value, str) and regex.fullmatch(value)
                for value, regex in zip(identity, (HOST, ASIC, PORT), strict=True)
            )
        )
        for key, bounds in VOQ.items():
            _bounded(row[key], *bounds)
        _check(identity not in ports and row["system-port-id"] not in ids)
        ports.add(identity)
        ids.add(row["system-port-id"])


class Projection:
    def __init__(self, platform):
        _check(platform == "sonic")
        self.config = {"profile": "sonic"}

    def consume(self, stmt):
        if stmt.parents not in (("ASIC_SENSORS",), ("CHASSIS_MODULE",), ("SYSTEM_PORT",)):
            return False
        fields = stmt.fields
        _check(isinstance(fields, dict) and fields and isinstance(stmt.command, str))
        table = stmt.parents[0]
        if table == "ASIC_SENSORS":
            _check(stmt.command in SENSORS)
            native, key = SENSORS[stmt.command]
            _check(set(fields) == {native})
            value = fields[native]
            poller = self.config.setdefault("thermal-poller", {})
            _check(key not in poller)
            if key == "enabled":
                _check(value in ("enable", "disable"))
                poller[key] = value == "enable"
            else:
                poller[key] = _number(value)
        elif table == "CHASSIS_MODULE":
            _check(set(fields) <= {"admin_status", "power_on_delay", "graceful_shutdown_timeout"})
            item = {"name": stmt.command}
            for field, value in fields.items():
                item[field.replace("_", "-")] = value if field == "admin_status" else _number(value)
            self.config.setdefault("module", []).append(item)
        else:
            keys = stmt.command.split("|")
            _check(len(keys) == 3 and set(fields) == {key.replace("-", "_") for key in VOQ})
            item = dict(zip(("hostname", "asic", "interface"), keys, strict=True))
            item.update(
                {field.replace("_", "-"): _number(value) for field, value in fields.items()}
            )
            self.config.setdefault("system-port", []).append(item)
        return True

    def data(self):
        if len(self.config) == 1:
            return None
        validate(self.config)
        return self.config


def config_db(data):
    validate(data)
    result = {}
    if "thermal-poller" in data:
        poller = data["thermal-poller"]
        rows = result["ASIC_SENSORS"] = {}
        for name, (native, key) in SENSORS.items():
            if key in poller:
                rows[name] = {
                    native: ("enable" if poller[key] else "disable")
                    if key == "enabled"
                    else str(poller[key])
                }
    for row in data.get("module", []):
        result.setdefault("CHASSIS_MODULE", {})[row["name"]] = {
            key.replace("-", "_"): str(value) for key, value in row.items() if key != "name"
        }
    for row in data.get("system-port", []):
        name = "|".join((row["hostname"], row["asic"], row["interface"]))
        result.setdefault("SYSTEM_PORT", {})[name] = {
            key.replace("-", "_"): str(row[key]) for key in VOQ
        }
    return result
