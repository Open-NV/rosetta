"""SONiC TELEMETRY_CLIENT. Keep both supported native row spellings and collector order."""

import re
from ipaddress import IPv4Address, ip_address

from .model import ConfigError

PROFILES = {"sonic"}
TABLE = "TELEMETRY_CLIENT"
GLOBAL = {
    "src_ip": "source-address",
    "retry_interval": "retry-interval",
    "encoding": "encoding",
    "unidirectional": "unidirectional",
}
SUB = {
    "dst_group": "destination-group",
    "report_interval": "report-interval",
    "report_type": "report-type",
    "path_target": "path-target",
    "paths": "path",
}
FORMATS = {"pipe": "|", "underscore": "_"}
NAME = re.compile(r"[A-Za-z0-9_.-]{1,128}")
ROW = re.compile(r"(DestinationGroup|Subscription)([|_])([A-Za-z0-9_.-]{1,128})")
# The client passes each comma-separated path to ygot.StringToPath.
_PATH = re.compile(
    r"/?[A-Za-z0-9_:.*|=-]+(?:\[[A-Za-z0-9_.:-]+=[A-Za-z0-9_:.*|/-]+\])*"
    r"(?:/[A-Za-z0-9_:.*|=-]+(?:\[[A-Za-z0-9_.:-]+=[A-Za-z0-9_:.*|/-]+\])*)*"
)


def _require(condition):
    if not condition:
        raise ConfigError("Invalid SONiC dial-out telemetry configuration")


def _interval(value):
    # YANG uint64 uses decimal strings in RFC 7951 JSON.
    _require(isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]{0,19}", value))
    _require(int(value) < 2**64)


def _address(value, *, ipv4=False):
    _require(isinstance(value, str) and "%" not in value)
    try:
        (IPv4Address if ipv4 else ip_address)(value)
    except ValueError:
        raise ConfigError("Invalid SONiC telemetry IP address") from None


def validate(data):
    _require(isinstance(data, dict) and data.get("profile") == "sonic" and len(data) > 1)
    _require(data.keys() <= {"profile", "global", "destination-group", "subscription"})
    if "global" in data:
        cfg = data["global"]
        _require(isinstance(cfg, dict) and cfg and cfg.keys() <= set(GLOBAL.values()))
        if "source-address" in cfg:
            _address(cfg["source-address"])
        if "retry-interval" in cfg:
            _interval(cfg["retry-interval"])
        if "unidirectional" in cfg:
            _require(type(cfg["unidirectional"]) is bool)
        if "encoding" in cfg:
            _require(cfg["encoding"] in ("JSON_IETF", "ASCII", "BYTES", "PROTO"))

    groups = set()
    for kind in ("destination-group", "subscription"):
        if kind not in data:
            continue
        rows = data[kind]
        _require(isinstance(rows, list) and rows)
        seen = set()
        for row in rows:
            _require(isinstance(row, dict) and isinstance(row.get("name"), str))
            name = row["name"]
            _require(NAME.fullmatch(name) and name not in seen)
            seen.add(name)
            _require(row.get("key-format") in ("pipe", "underscore"))
            if kind == "destination-group":
                _require(row.keys() == {"name", "key-format", "dialout-receiver"})
                groups.add(name)
                receivers = row["dialout-receiver"]
                _require(isinstance(receivers, list) and receivers)
                endpoints = set()
                for item in receivers:
                    _require(isinstance(item, dict) and item.keys() == {"address", "port"})
                    _address(item["address"], ipv4=True)
                    port = item["port"]
                    _require(type(port) is int and 1 <= port <= 65535)
                    endpoint = (item["address"], port)
                    _require(endpoint not in endpoints)
                    endpoints.add(endpoint)
                continue
            _require(row.keys() <= {"name", "key-format", *SUB.values()})
            _require(
                isinstance(row.get("destination-group"), str) and row["destination-group"] in groups
            )
            _require(
                row.get("path-target")
                in ("APPL_DB", "CONFIG_DB", "COUNTERS_DB", "STATE_DB", "OC_YANG", "OTHERS")
            )
            paths = row.get("path")
            _require(isinstance(paths, list) and paths)
            _require(
                all(isinstance(p, str) and len(p) <= 4096 and _PATH.fullmatch(p) for p in paths)
            )
            _require(len(paths) == len(set(paths)))
            if "report-type" in row:
                _require(row["report-type"] in ("periodic", "stream", "once"))
            if "report-interval" in row:
                _interval(row["report-interval"])


def _receivers(text):
    result = []
    for value in text.split(","):
        host, sep, port = value.partition(":")
        _require(sep and re.fullmatch("[1-9][0-9]{0,4}", port))
        result.append({"address": host, "port": int(port)})
    return result


class Projection:
    def __init__(self, platform):
        _require(platform == "sonic")
        self.config = {"profile": platform}

    def consume(self, stmt):
        if stmt.parents != (TABLE,):
            return False
        fields = stmt.fields
        _require(
            isinstance(fields, dict) and fields and all(isinstance(v, str) for v in fields.values())
        )
        if stmt.command == "Global":
            _require("global" not in self.config and fields.keys() <= GLOBAL.keys())
            cfg = {GLOBAL[field]: value for field, value in fields.items()}
            if "unidirectional" in cfg:
                _require(cfg["unidirectional"] in ("true", "false"))
                cfg["unidirectional"] = cfg["unidirectional"] == "true"
            self.config["global"] = cfg
            return True
        match = ROW.fullmatch(stmt.command)
        _require(match)
        row = {"name": match[3], "key-format": "pipe" if match[2] == "|" else "underscore"}
        if match[1] == "DestinationGroup":
            _require(fields.keys() == {"dst_addr"})
            row["dialout-receiver"] = _receivers(fields["dst_addr"])
            self.config.setdefault("destination-group", []).append(row)
        else:
            _require(fields.keys() <= SUB.keys())
            row.update(
                {SUB[k]: value.split(",") if k == "paths" else value for k, value in fields.items()}
            )
            self.config.setdefault("subscription", []).append(row)
        return True

    def data(self):
        if len(self.config) == 1:
            return None
        validate(self.config)
        return self.config


def config_db(data):
    validate(data)
    rows = {}
    if "global" in data:
        cfg = data["global"]
        rows["Global"] = {
            native: str(cfg[key]).lower() if key == "unidirectional" else cfg[key]
            for native, key in GLOBAL.items()
            if key in cfg
        }
    for row in data.get("destination-group", []):
        name = "DestinationGroup" + FORMATS[row["key-format"]] + row["name"]
        rows[name] = {
            "dst_addr": ",".join(f"{x['address']}:{x['port']}" for x in row["dialout-receiver"])
        }
    for row in data.get("subscription", []):
        name = "Subscription" + FORMATS[row["key-format"]] + row["name"]
        rows[name] = {
            native: ",".join(row[key]) if key == "path" else row[key]
            for native, key in SUB.items()
            if key in row
        }
    return {TABLE: rows}


def issues(data):
    flags = {"sonic-dialout-collector-and-data-delivery-unverified"}
    cfg = data.get("global", {})
    # The pinned sonic-gnmi client forces JSON_IETF and one-way publishing.
    # Keep stored requests intact even when its runtime takes a different action.
    if "encoding" in cfg and cfg["encoding"] != "JSON_IETF":
        flags.add("sonic-dialout-client-forces-json-ietf")
    if cfg.get("unidirectional") is False:
        flags.add("sonic-dialout-client-forces-unidirectional")
    if "retry-interval" in cfg and not 0 < int(cfg["retry-interval"]) <= (2**63 - 1) // 10**9:
        flags.add("sonic-dialout-interval-review-required")
    for row in data.get("subscription", []):
        if "report-interval" in row and not 0 < int(row["report-interval"]) <= (2**63 - 1) // 10**6:
            flags.add("sonic-dialout-interval-review-required")
        if row.get("report-type") == "once":
            flags.add("sonic-dialout-once-not-implemented-by-pinned-client")
        if "report-type" not in row:
            flags.add("sonic-dialout-report-type-default-unverified")
        if row["path-target"] == "CONFIG_DB":
            flags.add("sonic-dialout-configuration-data-exposure-review-required")
    if any(
        row["key-format"] == "underscore"
        for k in ("destination-group", "subscription")
        for row in data.get(k, [])
    ):
        flags.add("sonic-dialout-native-key-schema-review-required")
    return flags
