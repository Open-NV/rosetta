"""SONiC flexible counter polling. Settings alone cannot establish ASIC capability."""

import re

from .model import ConfigError

PROFILES = {"sonic"}
TABLE = "FLEX_COUNTER_TABLE"
NO_INTERVAL = {"DEBUG_COUNTER", "PFCWD", "PORT_RATES", "RIF_RATES"}
BULK = {"PG_DROP", "PG_WATERMARK", "PORT", "PORT_BUFFER_DROP", "QUEUE", "QUEUE_WATERMARK"}
GROUPS = (
    NO_INTERVAL
    | BULK
    | {
        "BUFFER_POOL_WATERMARK",
        "ENI",
        "DASH_METER",
        "HA_SET",
        "ICMP_SESSION",
        "PORT_PHY_ATTR",
        "RIF",
        "ACL",
        "FLOW_CNT_TRAP",
        "FLOW_CNT_ROUTE",
        "TUNNEL",
        "WRED_ECN_QUEUE",
        "WRED_ECN_PORT",
        "SRV6",
        "SWITCH",
        "COPP_STATS",
    }
)
FIELDS = {
    "FLEX_COUNTER_STATUS": "enabled",
    "FLEX_COUNTER_DELAY_STATUS": "delayed",
    "POLL_INTERVAL": "poll-ms",
    "BULK_CHUNK_SIZE": "bulk-size",
}


def _require(ok):
    if not ok:
        raise ConfigError("Invalid SONiC flexible counter configuration")


class Projection:
    def __init__(self, platform):
        _require(platform == "sonic")
        self.rows = []

    def consume(self, stmt):
        if stmt.parents != (TABLE,):
            return False
        _require(isinstance(stmt.fields, dict) and bool(stmt.fields))
        row = {"name": stmt.command}
        for field, value in stmt.fields.items():
            _require(field in FIELDS and isinstance(value, str))
            key = FIELDS[field]
            if key == "enabled":
                _require(value in {"enable", "disable"})
                row[key] = value == "enable"
            elif key == "delayed":
                _require(value in {"true", "false", "True", "False"})
                row[key] = value.lower() == "true"
            else:
                _require(re.fullmatch(r"[1-9][0-9]{0,9}", value))
                row[key] = int(value)
        self.rows.append(row)
        return True

    def data(self):
        if self.rows:
            return {"profile": "sonic", "counter-group": self.rows}
        return None


def validate(data):
    _require(data["profile"] == "sonic" and bool(data.get("counter-group")))
    for row in data["counter-group"]:
        name = row["name"]
        _require(name in GROUPS and len(row) > 1)
        if "bulk-size" in row:
            _require(name in BULK)
        if "poll-ms" in row:
            _require(name not in NO_INTERVAL)
        if name == "ICMP_SESSION":
            _require("delayed" not in row)
            if "poll-ms" in row:
                _require(1000 <= row["poll-ms"] <= 30000)


def config_db(data):
    validate(data)
    rows = {}
    for row in data["counter-group"]:
        fields = {}
        for field, key in FIELDS.items():
            if key in row:
                value = row[key]
                fields[field] = (
                    ("enable" if value else "disable") if key == "enabled" else str(value).lower()
                )
        rows[row["name"]] = fields
    return {TABLE: rows}
