"""Typed SONiC buffer pools, profiles, bindings, queues, and WRED CONFIG_DB rows."""

import re

from .model import ConfigError

PROFILES = {"sonic"}
TABLES = {
    "BUFFER_POOL": "buffer-pool",
    "BUFFER_PROFILE": "buffer-profile",
    "BUFFER_PG": "ingress-pg",
    "BUFFER_QUEUE": "buffer-queue",
    "WRED_PROFILE": "wred-profile",
    "QUEUE": "queue",
    "SCHEDULER": "scheduler",
}
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
UINT = re.compile(r"(?:0|[1-9][0-9]*)\Z")
FIELD_SETS = {
    "BUFFER_POOL": {"type", "mode", "size", "xoff", "percentage"},
    "BUFFER_PROFILE": {
        "pool",
        "size",
        "static_th",
        "dynamic_th",
        "xon",
        "xoff",
        "xon_offset",
        "headroom_type",
        "packet_discard_action",
    },
    "BUFFER_PG": {"profile"},
    "BUFFER_QUEUE": {"profile"},
    "WRED_PROFILE": {
        "yellow_min_threshold",
        "green_min_threshold",
        "red_min_threshold",
        "yellow_max_threshold",
        "green_max_threshold",
        "red_max_threshold",
        "ecn",
        "wred_green_enable",
        "wred_yellow_enable",
        "wred_red_enable",
        "yellow_drop_probability",
        "green_drop_probability",
        "red_drop_probability",
    },
    "QUEUE": {"wred_profile", "scheduler"},
    "SCHEDULER": {"type", "weight", "priority", "meter_type", "cir", "pir", "cbs", "pbs"},
}
INTEGER_FIELDS = {
    "size",
    "xoff",
    "percentage",
    "static_th",
    "dynamic_th",
    "xon",
    "xon_offset",
    "yellow_min_threshold",
    "green_min_threshold",
    "red_min_threshold",
    "yellow_max_threshold",
    "green_max_threshold",
    "red_max_threshold",
    "yellow_drop_probability",
    "green_drop_probability",
    "red_drop_probability",
    "weight",
    "priority",
    "cir",
    "pir",
    "cbs",
    "pbs",
}
WIDE_INTEGER_FIELDS = {
    "size",
    "xoff",
    "static_th",
    "xon",
    "xon_offset",
    "yellow_min_threshold",
    "green_min_threshold",
    "red_min_threshold",
    "yellow_max_threshold",
    "green_max_threshold",
    "red_max_threshold",
    "cir",
    "pir",
}
BOOLEAN_FIELDS = {"wred_green_enable", "wred_yellow_enable", "wred_red_enable"}


def _bad():
    raise ConfigError("Invalid or unsupported SONiC buffer or WRED configuration")


def _uint(value, maximum=(1 << 64) - 1, minimum=0):
    if not isinstance(value, str) or len(value) > 20 or not UINT.fullmatch(value):
        _bad()
    number = int(value)
    if not minimum <= number <= maximum:
        _bad()
    return number


def _name(value):
    if not isinstance(value, str) or not ID.fullmatch(value):
        _bad()
    return value


def _wred_name(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][-A-Za-z0-9_]{0,31}", value):
        _bad()
    return value


def _key(table, key):
    if table in {"BUFFER_POOL", "BUFFER_PROFILE", "WRED_PROFILE", "SCHEDULER"}:
        return (_wred_name(key) if table == "WRED_PROFILE" else _name(key)), None
    parts = key.split("|") if isinstance(key, str) else []
    if table == "BUFFER_PG" and len(parts) == 2:
        port, pg = parts
        if not re.fullmatch(r"Ethernet[0-9]+", port):
            _bad()
        if not re.fullmatch(r"[0-7](?:-[0-7])?", pg):
            _bad()
        if "-" in pg and int(pg.split("-")[0]) > int(pg.split("-")[1]):
            _bad()
        return port, pg
    if table in {"BUFFER_QUEUE", "QUEUE"} and len(parts) == 2:
        port, q = parts
        if not (port == "CPU" or re.fullmatch(r"Ethernet[0-9]+", port)):
            _bad()
        q_limit = 48 if table == "QUEUE" and port == "CPU" else 15
        endpoint = r"(?:0|[1-9]|[1-3][0-9]|4[0-8])" if q_limit == 48 else r"(?:1[0-5]|[0-9])"
        if not re.fullmatch(rf"{endpoint}(?:-{endpoint})?", q):
            _bad()
        if "-" in q and int(q.split("-")[0]) > int(q.split("-")[1]):
            _bad()
        return port, q
    _bad()


def _row(table, key, fields):
    if not isinstance(fields, dict) or not fields or set(fields) - FIELD_SETS[table]:
        _bad()
    a, b = _key(table, key)
    row = {"key": key, "fields": dict(fields)}
    if table in {"BUFFER_POOL", "BUFFER_PROFILE", "WRED_PROFILE", "SCHEDULER"}:
        row["name"] = a
    elif table == "BUFFER_PG":
        row.update(port=a, priority_group=b)
    else:
        row.update(port=a, queue=b)
    for field, value in fields.items():
        if not isinstance(value, str):
            _bad()
        if field in {"type"} and (table == "BUFFER_POOL"):
            if value not in {"ingress", "egress", "both"}:
                _bad()
        elif field == "mode":
            if value not in {"static", "dynamic"}:
                _bad()
        elif field in {"headroom_type"}:
            if value not in {"static", "dynamic"}:
                _bad()
        elif field == "packet_discard_action":
            if value not in {"drop", "trim"}:
                _bad()
        elif field == "ecn":
            if value not in {
                "ecn_none",
                "ecn_green",
                "ecn_yellow",
                "ecn_red",
                "ecn_green_yellow",
                "ecn_green_red",
                "ecn_yellow_red",
                "ecn_all",
            }:
                _bad()
        elif field.endswith("_enable"):
            if value not in {"true", "false"}:
                _bad()
        elif field == "dynamic_th":
            if not re.fullmatch(r"(?:0|-?[1-9][0-9]?)", value) or not -8 <= int(value) <= 7:
                _bad()
        elif field.endswith("_drop_probability"):
            _uint(value, 100)
        elif field == "percentage":
            _uint(value, 100)
        elif field in {"size", "xoff", "xon", "xon_offset", "static_th"} or field.endswith(
            "_threshold"
        ):
            _uint(value)
        elif field == "profile":
            if value != "NULL":
                _name(value)
        elif field == "pool":
            _name(value)
        elif field == "wred_profile":
            _name(value)
        elif field == "scheduler":
            _name(value)
        elif field == "type" and table == "SCHEDULER":
            if value not in {"DWRR", "WRR", "STRICT"}:
                _bad()
        elif field == "meter_type":
            if value not in {"bytes", "packets"}:
                _bad()
        elif field in {"weight", "priority", "cir", "pir", "cbs", "pbs"}:
            _uint(
                value,
                {"weight": 100, "priority": 9, "cbs": (1 << 32) - 1, "pbs": (1 << 32) - 1}.get(
                    field, (1 << 64) - 1
                ),
                1 if field in {"weight", "cir", "pir", "cbs", "pbs"} else 0,
            )
        else:
            _bad()
    return row


def consume(rows, table, key, fields):
    if table not in TABLES:
        return False
    row = _row(table, key, fields)
    kind = TABLES[table]
    # Validate duplicate keys and overlapping ranges once in _validate.
    rows.append({"kind": kind, "key": row["key"], "fields": row["fields"]})
    return True


def _validate(rows):
    if (
        not isinstance(rows, dict)
        or set(rows) != {"profile", "entry"}
        or rows.get("profile") != "sonic"
    ):
        _bad()
    entries = rows.get("entry")
    if not isinstance(entries, list) or not entries:
        _bad()
    seen = set()
    pools = {}
    profiles = {}
    occupied = {}
    wreds = set()
    schedulers = set()
    for row in entries:
        if not isinstance(row, dict) or set(row) != {"kind", "key", "fields"}:
            _bad()
        kind = row.get("kind")
        table = next((table for table, candidate in TABLES.items() if candidate == kind), None)
        if table is None:
            _bad()
        fields = _native_fields(table, row.get("fields"))
        if fields is None:
            _bad()
        rebuilt = _row(table, row.get("key"), fields)
        identity = (table, rebuilt["key"])
        if identity in seen:
            _bad()
        seen.add(identity)
        if table in {"QUEUE", "BUFFER_QUEUE", "BUFFER_PG"}:
            slot = (table, rebuilt["port"])
            bounds = rebuilt.get("queue", rebuilt.get("priority_group")).split("-")
            low, high = int(bounds[0]), int(bounds[-1])
            mask = ((1 << (high - low + 1)) - 1) << low
            if occupied.get(slot, 0) & mask:
                _bad()
            occupied[slot] = occupied.get(slot, 0) | mask
        if table == "BUFFER_POOL":
            if not {"type", "mode"} <= fields.keys():
                _bad()
            if "percentage" in fields and "size" in fields:
                _bad()
            pools[rebuilt["name"]] = fields["type"]
        elif table == "BUFFER_PROFILE":
            if not {"pool", "size"} <= fields.keys() or rebuilt["name"] == "NULL":
                _bad()
            if "static_th" in fields and "dynamic_th" in fields:
                _bad()
            profiles[rebuilt["name"]] = fields["pool"]
        elif table == "WRED_PROFILE":
            for color in ("green", "yellow", "red"):
                low, high = (
                    fields.get(color + "_min_threshold"),
                    fields.get(color + "_max_threshold"),
                )
                if high is not None and low is None:
                    _bad()
                if low is not None and high is not None and _uint(high) < _uint(low):
                    _bad()
            wreds.add(rebuilt["name"])
        elif table == "SCHEDULER":
            if "pbs" in fields and "pir" not in fields:
                _bad()
            if "cbs" in fields and "cir" not in fields:
                _bad()
            if "pbs" in fields and "cbs" in fields and _uint(fields["pbs"]) < _uint(fields["cbs"]):
                _bad()
            if "pir" in fields and "cir" in fields and _uint(fields["pir"]) < _uint(fields["cir"]):
                _bad()
            schedulers.add(rebuilt["name"])
    for row in entries:
        table = next(t for t, candidate in TABLES.items() if candidate == row["kind"])
        fields = _native_fields(table, row["fields"])
        if table == "BUFFER_PROFILE" and fields["pool"] not in pools:
            _bad()
        if table in {"BUFFER_PG", "BUFFER_QUEUE"}:
            profile = fields["profile"]
            if table == "BUFFER_PG" and profile == "NULL":
                continue
            direction = "ingress" if table == "BUFFER_PG" else "egress"
            if pools.get(profiles.get(profile)) not in {direction, "both"}:
                _bad()
        if table == "QUEUE" and "wred_profile" in fields and fields["wred_profile"] not in wreds:
            _bad()
        if table == "QUEUE" and "scheduler" in fields and fields["scheduler"] not in schedulers:
            _bad()


def validate(data):
    _validate(data)


def to_candidate(rows):
    result = {
        "profile": "sonic",
        "entry": [
            {
                "kind": row["kind"],
                "key": row["key"],
                "fields": _typed_fields(row["fields"]),
            }
            for row in rows
        ],
    }
    return result


def _typed_fields(fields):
    result = {}
    for key, value in fields.items():
        if key in BOOLEAN_FIELDS:
            result[key] = value == "true"
        elif key in INTEGER_FIELDS and key not in WIDE_INTEGER_FIELDS:
            result[key] = int(value)
        else:
            result[key] = value
    return result


def _native_fields(table, fields):
    if not isinstance(fields, dict) or set(fields) - FIELD_SETS[table]:
        return None
    result = {}
    for key, value in fields.items():
        if key in INTEGER_FIELDS:
            if key in WIDE_INTEGER_FIELDS:
                if not isinstance(value, str):
                    return None
                native_value = value
            else:
                if type(value) is not int:
                    return None
                native_value = str(value)
            if key == "dynamic_th":
                if (
                    not re.fullmatch(r"(?:0|-?[1-9][0-9]?)", native_value)
                    or not -8 <= int(native_value) <= 7
                ):
                    return None
            elif key in {"weight", "priority", "cir", "pir", "cbs", "pbs"}:
                _uint(
                    native_value,
                    {"weight": 100, "priority": 9, "cbs": (1 << 32) - 1, "pbs": (1 << 32) - 1}.get(
                        key, (1 << 64) - 1
                    ),
                    1 if key in {"weight", "cir", "pir", "cbs", "pbs"} else 0,
                )
            elif key.endswith("_drop_probability"):
                _uint(native_value, 100)
            elif key == "percentage":
                _uint(native_value, 100)
            else:
                _uint(native_value)
            result[key] = native_value
        elif key in BOOLEAN_FIELDS:
            if type(value) is not bool:
                return None
            result[key] = "true" if value else "false"
        elif isinstance(value, str):
            result[key] = value
        else:
            return None
    return result


def config_db(data):
    validate(data)
    result = {}
    for row in data["entry"]:
        table = next(t for t, kind in TABLES.items() if kind == row["kind"])
        key, fields = row["key"], _native_fields(table, row["fields"])
        result.setdefault(table, {})[key] = fields
    return result


def render(data):
    return config_db(data)
