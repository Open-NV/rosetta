"""SONiC high-frequency telemetry profile and object-group CONFIG_DB rows."""

import ipaddress
import re

from .model import ConfigError

PROFILES = {"sonic"}
UINT32 = 2**32 - 1
_NAME = re.compile(r"[A-Za-z0-9_.:-]{1,128}")
_ETHERNET = re.compile(r"Ethernet[0-9]{1,120}")
_PATH = re.compile(r"(?:/[A-Za-z0-9_.-]+)+")
_PROFILE_FIELDS = {"stream-state", "poll-interval", "otel-endpoint", "otel-certs"}
_GROUPS = {"PORT", "BUFFER_POOL", "QUEUE", "INGRESS_PRIORITY_GROUP"}
_COUNTERS = {
    "PORT": {
        "IF_IN_OCTETS",
        "IF_IN_UCAST_PKTS",
        "IF_IN_DISCARDS",
        "IF_IN_ERRORS",
        "IN_CURR_OCCUPANCY_BYTES",
        "IF_OUT_OCTETS",
        "IF_OUT_DISCARDS",
        "IF_OUT_ERRORS",
        "IF_OUT_UCAST_PKTS",
        "OUT_CURR_OCCUPANCY_BYTES",
        "TRIM_PACKETS",
        "DROPPED_TRIM_PACKETS",
        "PAUSE_RX_PKTS",
        "PAUSE_TX_PKTS",
        *(f"PFC_{i}_{direction}_PKTS" for i in range(8) for direction in ("RX", "TX")),
    },
    "BUFFER_POOL": {
        "DROPPED_PACKETS",
        "CURR_OCCUPANCY_BYTES",
        "WATERMARK_BYTES",
        "XOFF_ROOM_WATERMARK_BYTES",
        "CURR_OCCUPANCY_CELLS",
        "WATERMARK_CELLS",
    },
    "INGRESS_PRIORITY_GROUP": {
        "PACKETS",
        "BYTES",
        "CURR_OCCUPANCY_BYTES",
        "WATERMARK_BYTES",
        "XOFF_ROOM_CURR_OCCUPANCY_BYTES",
        "XOFF_ROOM_WATERMARK_BYTES",
        "DROPPED_PACKETS",
        "CURR_OCCUPANCY_CELLS",
        "WATERMARK_CELLS",
        "XOFF_ROOM_CURR_OCCUPANCY_CELLS",
        "XOFF_ROOM_WATERMARK_CELLS",
    },
    "QUEUE": {
        "PACKETS",
        "BYTES",
        "DROPPED_PACKETS",
        "CURR_OCCUPANCY_BYTES",
        "WATERMARK_BYTES",
        "WRED_ECN_MARKED_PACKETS",
        "TRIM_PACKETS",
        "DROPPED_TRIM_PACKETS",
        "CURR_OCCUPANCY_CELLS",
        "WATERMARK_CELLS",
    },
}


def _check(ok):
    if not ok:
        raise ConfigError("Invalid SONiC high-frequency telemetry profile or group")


def _number(value):
    _check(isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]{0,9}", value) is not None)
    return int(value)


def _rows(data, key):
    rows = data.get(key, [])
    _check(isinstance(rows, list) and all(isinstance(row, dict) for row in rows))
    return rows


def _object_name(group, name):
    _check(isinstance(name, str) and len(name) <= 255)
    if group == "PORT":
        _check(_ETHERNET.fullmatch(name) is not None)
    elif group in {"QUEUE", "INGRESS_PRIORITY_GROUP"}:
        parts = name.split("|")
        _check(
            len(parts) == 2
            and _ETHERNET.fullmatch(parts[0]) is not None
            and re.fullmatch(r"[0-9]+", parts[1]) is not None
        )
    else:
        _check(_NAME.fullmatch(name) is not None)


def _endpoint(value):
    _check(
        isinstance(value, str) and 1 <= len(value) <= 4096 and not any(c.isspace() for c in value)
    )
    _check("@" not in value and "://" not in value and "/" not in value)
    if value.startswith("["):
        match = re.fullmatch(r"\[([0-9A-Fa-f:.]+)\]:([0-9]{1,5})", value)
        _check(match is not None)
        try:
            ipaddress.IPv6Address(match.group(1))
        except ValueError:
            raise ConfigError("Invalid SONiC high-frequency telemetry profile or group") from None
        port = int(match.group(2))
    else:
        match = re.fullmatch(
            r"([A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?):([0-9]{1,5})", value
        )
        _check(match is not None)
        host, raw_port = match.groups()
        _check(".." not in host and not host.startswith(".") and not host.endswith("."))
        port = int(raw_port)
        try:
            ipaddress.IPv4Address(host)
        except ValueError:
            labels = host.split(".")
            _check(not all(re.fullmatch(r"[0-9]+", part) for part in labels))
            _check(
                all(
                    re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", part)
                    for part in labels
                )
            )
    _check(1 <= port <= 65535)


def validate(data):
    _check(isinstance(data, dict) and data.get("profile") == "sonic" and len(data) > 1)
    _check(set(data) <= {"profile", "hft-profile", "hft-group"})
    profile_names = set()
    profile_rows = _rows(data, "hft-profile")
    _check(profile_rows)
    for row in profile_rows:
        name = row.get("name")
        _check(
            isinstance(name, str)
            and _NAME.fullmatch(name) is not None
            and name not in profile_names
        )
        _check(len(row) > 1 and set(row) <= {"name", *_PROFILE_FIELDS})
        _check(
            isinstance(row.get("stream-state"), str)
            and row["stream-state"] in {"enabled", "disabled"}
        )
        interval = row.get("poll-interval")
        _check(type(interval) is int and 0 <= interval <= UINT32)
        if "otel-endpoint" in row:
            _endpoint(row["otel-endpoint"])
        if "otel-certs" in row:
            cert = row["otel-certs"]
            _check(
                isinstance(cert, str)
                and len(cert) <= 4096
                and _PATH.fullmatch(cert) is not None
                and not set(cert.split("/")) & {".", ".."}
            )
        profile_names.add(name)
    group_ids = set()
    for row in _rows(data, "hft-group"):
        _check(set(row) <= {"profile-name", "group-name", "object-names", "object-counters"})
        _check({"profile-name", "group-name"} <= set(row))
        profile = row["profile-name"]
        group = row["group-name"]
        _check(
            isinstance(profile, str)
            and profile in profile_names
            and isinstance(group, str)
            and group in _GROUPS
        )
        identity = (profile, group)
        _check(identity not in group_ids)
        group_ids.add(identity)
        for key in ("object-names", "object-counters"):
            values = row.get(key)
            _check(
                isinstance(values, list)
                and values
                and all(isinstance(x, str) for x in values)
                and len(set(values)) == len(values)
            )
        for name in row.get("object-names", []):
            _object_name(group, name)
        for counter in row.get("object-counters", []):
            _check(counter in _COUNTERS[group])


class Projection:
    def __init__(self, platform):
        _check(platform == "sonic")
        self.config = {"profile": "sonic"}

    def consume(self, stmt):
        if len(stmt.parents) != 1 or stmt.parents[0] not in {
            "HIGH_FREQUENCY_TELEMETRY_PROFILE",
            "HIGH_FREQUENCY_TELEMETRY_GROUP",
        }:
            return False
        _check(isinstance(stmt.fields, dict) and stmt.fields)
        table = stmt.parents[0]
        if table == "HIGH_FREQUENCY_TELEMETRY_PROFILE":
            _check(isinstance(stmt.command, str) and _NAME.fullmatch(stmt.command) is not None)
            mapping = {
                "stream_state": "stream-state",
                "poll_interval": "poll-interval",
                "otel_endpoint": "otel-endpoint",
                "otel_certs": "otel-certs",
            }
            _check(set(stmt.fields) <= set(mapping))
            row = {"name": stmt.command}
            row.update(
                {
                    mapping[key]: _number(value) if key == "poll_interval" else value
                    for key, value in stmt.fields.items()
                }
            )
            self.config.setdefault("hft-profile", []).append(row)
        else:
            _check(isinstance(stmt.command, str))
            keys = stmt.command.split("|")
            _check(len(keys) == 2 and all(_NAME.fullmatch(key) is not None for key in keys))
            mapping = {"object_names": "object-names", "object_counters": "object-counters"}
            _check(set(stmt.fields) <= set(mapping))
            row = {"profile-name": keys[0], "group-name": keys[1]}
            row.update({mapping[key]: value for key, value in stmt.fields.items()})
            self.config.setdefault("hft-group", []).append(row)
        return True

    def data(self):
        if len(self.config) == 1:
            return None
        validate(self.config)
        return self.config


def config_db(data):
    validate(data)
    result = {}
    for row in data.get("hft-profile", []):
        result.setdefault("HIGH_FREQUENCY_TELEMETRY_PROFILE", {})[row["name"]] = {
            key.replace("-", "_"): str(value) for key, value in row.items() if key != "name"
        }
    for row in data.get("hft-group", []):
        name = "|".join((row["profile-name"], row["group-name"]))
        result.setdefault("HIGH_FREQUENCY_TELEMETRY_GROUP", {})[name] = {
            key.replace("-", "_"): value
            for key, value in row.items()
            if key not in {"profile-name", "group-name"}
        }
    return result


def issues(data):
    validate(data)
    result = {"sonic-high-frequency-telemetry-runtime-and-counter-support-unverified"}
    profiles = data.get("hft-profile", [])
    groups = data.get("hft-group", [])
    if any("otel-certs" in row for row in profiles):
        result.add("sonic-certificate-files-and-permissions-unverified")
    if any("otel-endpoint" in row and "otel-certs" not in row for row in profiles):
        result.add("sonic-high-frequency-telemetry-insecure-endpoint-review-required")
    if any(row.get("poll-interval") == 0 for row in profiles):
        result.add("sonic-high-frequency-telemetry-zero-interval-review-required")
    if any(row["group-name"] == "PORT" for row in groups):
        result.add("sonic-high-frequency-telemetry-ethernet-counter-support-review-required")
    if any(row["group-name"] != "PORT" for row in groups):
        result.add("sonic-high-frequency-telemetry-asic-object-counter-support-review-required")
    return result
