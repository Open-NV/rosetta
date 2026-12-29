"""Typed adapter for SONiC PFC watchdog CONFIG_DB settings.

The interface leafref is intentionally not resolved here: this adapter handles
a CONFIG_DB fragment, and device-level port existence belongs to integration.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

from .model import ConfigError

_PORT = re.compile(r"Ethernet(?:0|[1-9][0-9]*)\Z")
_UINT = re.compile(r"(?:0|[1-9][0-9]{0,4})\Z")
_FIELDS = {
    "action": "action",
    "detection_time": "detection-time",
    "restoration_time": "restoration-time",
    "pfc_stat_history": "pfc-stat-history",
    "POLL_INTERVAL": "poll-interval",
    "BIG_RED_SWITCH": "big-red-switch",
}
_INTERFACE_FIELDS = {"action", "detection-time", "restoration-time", "pfc-stat-history"}
_GLOBAL_FIELDS = {"poll-interval", "big-red-switch"}


def _uint(value: object, minimum: int, maximum: int, field: str) -> int:
    if isinstance(value, bool):
        raise ConfigError(f"Invalid SONiC PFC watchdog {field}")
    if isinstance(value, int):
        number = value
    elif isinstance(value, str) and _UINT.fullmatch(value):
        number = int(value)
    else:
        raise ConfigError(f"Invalid SONiC PFC watchdog {field}")
    if not minimum <= number <= maximum:
        raise ConfigError(f"Invalid SONiC PFC watchdog {field}")
    return number


def _candidate_uint(value: object, minimum: int, maximum: int, field: str) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise ConfigError(f"Invalid SONiC PFC watchdog {field}")
    return value


def validate(data: object) -> dict:
    """Validate candidate shape and YANG scalar constraints; return it unchanged."""
    if not isinstance(data, Mapping) or set(data) != {"row"}:
        raise ConfigError("Invalid SONiC PFC watchdog candidate")
    rows = data["row"]
    if not isinstance(rows, list) or not rows:
        raise ConfigError("Invalid SONiC PFC watchdog row list")
    seen: set[str] = set()
    global_row = None
    for row in rows:
        if not isinstance(row, Mapping) or not set(row) <= {"interface", *_FIELDS.values()}:
            raise ConfigError("Invalid SONiC PFC watchdog row")
        interface = row.get("interface")
        if not isinstance(interface, str) or not (
            interface == "GLOBAL" or _PORT.fullmatch(interface)
        ):
            raise ConfigError("Invalid SONiC PFC watchdog interface")
        if interface in seen:
            raise ConfigError("Duplicate SONiC PFC watchdog interface")
        seen.add(interface)
        allowed = _GLOBAL_FIELDS if interface == "GLOBAL" else _INTERFACE_FIELDS
        present = set(row) - {"interface"}
        if not present or not present <= allowed:
            raise ConfigError("SONiC PFC watchdog fields do not apply to this row")
        if interface == "GLOBAL":
            global_row = row
        for field in present:
            value = row[field]
            if field == "action":
                if not isinstance(value, str) or value not in {"drop", "forward", "alert"}:
                    raise ConfigError("Invalid SONiC PFC watchdog action")
            elif field == "pfc-stat-history" or field == "big-red-switch":
                if not isinstance(value, str) or value not in {"enable", "disable"}:
                    raise ConfigError("Invalid SONiC PFC watchdog toggle")
            elif field == "detection-time":
                _candidate_uint(value, 100, 5000, field)
            elif field == "restoration-time":
                _candidate_uint(value, 100, 60000, field)
            elif field == "poll-interval":
                _candidate_uint(value, 100, 1000, field)
    if global_row is not None:
        has_port_timer = any(
            row["interface"] != "GLOBAL" and row.keys() & {"detection-time", "restoration-time"}
            for row in rows
        )
        if has_port_timer and "poll-interval" not in global_row:
            raise ConfigError(
                "SONiC PFC watchdog global poll-interval is required for timer comparison"
            )
    if global_row is not None and "poll-interval" in global_row:
        poll_interval = _candidate_uint(global_row["poll-interval"], 100, 1000, "poll-interval")
        for row in rows:
            if row["interface"] != "GLOBAL":
                for field in ("detection-time", "restoration-time"):
                    maximum = 5000 if field == "detection-time" else 60000
                    if (
                        field in row
                        and _candidate_uint(row[field], 100, maximum, field) < poll_interval
                    ):
                        raise ConfigError(
                            f"SONiC PFC watchdog {field} is below global poll-interval"
                        )
    return data


def parse(table: object) -> dict:
    """Decode a raw PFC_WD CONFIG_DB table into candidate rows."""
    if not isinstance(table, Mapping) or not table:
        raise ConfigError("Invalid SONiC PFC_WD table")
    rows = []
    for interface, native in table.items():
        if not isinstance(interface, str) or not isinstance(native, Mapping):
            raise ConfigError("Invalid SONiC PFC_WD row")
        row = {"interface": interface}
        for field, value in native.items():
            if field not in _FIELDS or not isinstance(value, str):
                raise ConfigError("Unsupported SONiC PFC_WD field or type")
            candidate_field = _FIELDS[field]
            if field in {"detection_time", "restoration_time", "POLL_INTERVAL"}:
                minimum, maximum = (100, 5000) if field == "detection_time" else (100, 60000)
                if field == "POLL_INTERVAL":
                    maximum = 1000
                row[candidate_field] = _uint(value, minimum, maximum, candidate_field)
            else:
                row[candidate_field] = value
        rows.append(row)
    rows.sort(key=lambda row: row["interface"])
    return validate({"row": rows})


def render(data: object) -> dict:
    """Render candidate rows as a raw PFC_WD CONFIG_DB table."""
    validate(data)
    result = {}
    for row in data["row"]:
        native = {}
        for field, candidate_field in _FIELDS.items():
            if candidate_field not in row:
                continue
            value = row[candidate_field]
            native[field] = (
                str(value)
                if field in {"detection_time", "restoration_time", "POLL_INTERVAL"}
                else value
            )
        result[row["interface"]] = native
    return result
