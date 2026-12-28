"""Selected SONiC non-BGP operational CONFIG_DB controls."""

import ipaddress
import re

from .model import ConfigError

PROFILES = {"sonic"}
TABLES = {"COPP_GROUP", "CRM", "WARM_RESTART", "ZTP", "SRV6_MY_LOCATORS"}


def _fail():
    raise ConfigError("Invalid SONiC operational-control configuration")


def _uint(value, maximum):
    if isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]{0,19}", value):
        value = int(value)
    if type(value) is not int or not 0 <= value <= maximum:
        _fail()
    return value


def _bool(value):
    if value not in {"true", "false"}:
        _fail()
    return value == "true"


def _ipv6(value):
    try:
        addr = ipaddress.IPv6Address(value)
    except (ValueError, TypeError):
        _fail()
    if str(addr) != value:
        _fail()
    return str(addr)


def _decode_uint(value, maximum):
    if not isinstance(value, str) or not re.fullmatch(r"0|[1-9][0-9]{0,19}", value):
        _fail()
    return _uint(value, maximum)


def _u64(value):
    if (
        not isinstance(value, str)
        or not re.fullmatch(r"0|[1-9][0-9]{0,19}", value)
        or int(value) > 18446744073709551615
    ):
        _fail()
    return value


def _encode_bool(value):
    return "true" if value else "false"


def _empty(data, names):
    return all(not data.get(name) for name in names)


def parse(tables):
    data = {"profile": "sonic"}

    copp = tables.get("COPP_GROUP", {})
    if copp:
        data["copp-group"] = []
        for name, fields in copp.items():
            allowed = {
                "cbs",
                "cir",
                "meter_type",
                "mode",
                "queue",
                "red_action",
                "trap_action",
                "trap_priority",
            }
            if (
                not isinstance(name, str)
                or not name
                or not isinstance(fields, dict)
                or not fields
                or set(fields) - allowed
            ):
                _fail()
            if not {"meter_type", "mode", "trap_action"} <= set(fields):
                _fail()
            row = {
                "name": name,
                "meter-type": fields["meter_type"],
                "mode": fields["mode"],
                "trap-action": fields["trap_action"],
            }
            for native, model, maximum in (
                ("queue", "queue", 4294967295),
                ("trap_priority", "trap-priority", 4294967295),
                ("cir", "cir", 18446744073709551615),
                ("cbs", "cbs", 18446744073709551615),
            ):
                if native in fields:
                    row[model] = (
                        _u64(fields[native])
                        if native in {"cir", "cbs"}
                        else _decode_uint(fields[native], maximum)
                    )
            if "red_action" in fields:
                row["red-action"] = fields["red_action"]
            if "cbs" in row and (
                "cir" not in row or int(row["cir"]) == 0 or int(row["cbs"]) < int(row["cir"])
            ):
                row["legacy-cbs-cir-schema-mismatch"] = True
            data["copp-group"].append(row)

    crm = tables.get("CRM", {})
    if crm:
        if set(crm) != {"Config"} or not isinstance(crm["Config"], dict) or not crm["Config"]:
            _fail()
        fields = crm["Config"]
        allowed = {
            "ipv4_route_threshold_type",
            "ipv4_route_high_threshold",
            "ipv4_route_low_threshold",
        }
        if set(fields) - allowed:
            _fail()
        cfg = {}
        if "ipv4_route_threshold_type" in fields:
            if fields["ipv4_route_threshold_type"] not in {"percentage", "used", "free"}:
                _fail()
            cfg["threshold-type"] = fields["ipv4_route_threshold_type"]
        for native, model in (
            ("ipv4_route_high_threshold", "high-threshold"),
            ("ipv4_route_low_threshold", "low-threshold"),
        ):
            if native in fields:
                cfg[model] = _decode_uint(fields[native], 65535)
        if "high-threshold" in cfg and (
            "low-threshold" not in cfg or cfg["high-threshold"] <= cfg["low-threshold"]
        ):
            _fail()
        if cfg.get("threshold-type") == "percentage" and (
            "high-threshold" not in cfg
            or "low-threshold" not in cfg
            or cfg["high-threshold"] >= 100
            or cfg["low-threshold"] >= 100
        ):
            _fail()
        data["crm-route"] = cfg

    warm = tables.get("WARM_RESTART", {})
    if warm:
        if not isinstance(warm, dict):
            _fail()
        data["warm-restart-module"] = []
        for module, fields in warm.items():
            if (
                module != "bgp"
                or not isinstance(fields, dict)
                or not fields
                or set(fields) - {"bgp_timer", "bgp_eoiu"}
            ):
                _fail()
            row = {"module": module}
            if "bgp_timer" in fields:
                row["timer"] = _decode_uint(fields["bgp_timer"], 3600)
                if row["timer"] < 1:
                    _fail()
            if "bgp_eoiu" in fields:
                row["eoiu"] = _bool(fields["bgp_eoiu"])
            data["warm-restart-module"].append(row)

    ztp = tables.get("ZTP", {})
    if ztp:
        if set(ztp) != {"mode"} or not isinstance(ztp["mode"], dict) or not ztp["mode"]:
            _fail()
        raw = ztp["mode"]
        allowed = {"inband", "ipv4", "ipv6", "out-of-band", "profile"}
        if set(raw) - allowed:
            _fail()
        row = {}
        for native in ("inband", "ipv4", "ipv6", "out-of-band"):
            if native in raw:
                row[native] = _bool(raw[native])
        if "profile" in raw:
            if raw["profile"] == "active":
                row["activation-profile"] = "active"
            elif isinstance(raw["profile"], str) and raw["profile"]:
                row["legacy-profile-value"] = raw["profile"]
                row["legacy-profile-schema-mismatch"] = True
            else:
                _fail()
        data["ztp-mode"] = row

    locators = tables.get("SRV6_MY_LOCATORS", {})
    if locators:
        if not isinstance(locators, dict):
            _fail()
        data["srv6-locator"] = []
        for name, fields in locators.items():
            allowed = {"prefix", "block_len", "node_len", "func_len", "arg_len"}
            if (
                not isinstance(name, str)
                or not name
                or not isinstance(fields, dict)
                or "prefix" not in fields
                or set(fields) - allowed
            ):
                _fail()
            row = {"name": name, "prefix": _ipv6(fields["prefix"])}
            for native, model, low, high in (
                ("block_len", "block-length", 1, 128),
                ("node_len", "node-length", 1, 128),
                ("func_len", "function-length", 0, 128),
                ("arg_len", "argument-length", 0, 128),
            ):
                if native in fields:
                    row[model] = _decode_uint(fields[native], high)
                    if row[model] < low:
                        _fail()
            data["srv6-locator"].append(row)

    validate(data)
    return None if len(data) == 1 else data


def validate(data):
    if (
        not isinstance(data, dict)
        or data.get("profile") != "sonic"
        or set(data)
        - {"profile", "copp-group", "crm-route", "warm-restart-module", "ztp-mode", "srv6-locator"}
        or len(data) == 1
    ):
        _fail()
    copp = data.get("copp-group", [])
    if not isinstance(copp, list):
        _fail()
    names = set()
    for row in copp:
        if (
            not isinstance(row, dict)
            or set(row)
            - {
                "name",
                "meter-type",
                "mode",
                "queue",
                "trap-priority",
                "trap-action",
                "red-action",
                "cir",
                "cbs",
                "legacy-cbs-cir-schema-mismatch",
            }
            or not {"name", "meter-type", "mode", "trap-action"} <= set(row)
        ):
            _fail()
        if not isinstance(row["name"], str) or not row["name"] or row["name"] in names:
            _fail()
        names.add(row["name"])
        if row["meter-type"] not in {"packets", "bytes"} or row["mode"] not in {
            "sr_tcm",
            "tr_tcm",
            "storm",
        }:
            _fail()
        if row["trap-action"] not in {"drop", "trap"} or row.get("red-action", "forward") not in {
            "drop",
            "trap",
            "forward",
        }:
            _fail()
        for key, maximum in (("queue", 4294967295), ("trap-priority", 4294967295)):
            if key in row and (type(row[key]) is not int or not 0 <= row[key] <= maximum):
                _fail()
        for key in ("cir", "cbs"):
            if key in row and (
                not isinstance(row[key], str)
                or not re.fullmatch(r"0|[1-9][0-9]{0,19}", row[key])
                or int(row[key]) > 18446744073709551615
            ):
                _fail()
        mismatch = "legacy-cbs-cir-schema-mismatch" in row
        if mismatch and (
            row["legacy-cbs-cir-schema-mismatch"] is not True
            or "cbs" not in row
            or "cir" not in row
            or int(row["cir"]) == 0
            or int(row["cbs"]) >= int(row["cir"])
        ):
            _fail()
        if (
            "cbs" in row
            and not mismatch
            and ("cir" not in row or int(row["cir"]) == 0 or int(row["cbs"]) < int(row["cir"]))
        ):
            _fail()
    crm = data.get("crm-route")
    if crm is not None:
        if (
            not isinstance(crm, dict)
            or set(crm) - {"threshold-type", "high-threshold", "low-threshold"}
            or not crm
        ):
            _fail()
        if "threshold-type" in crm and crm["threshold-type"] not in {"percentage", "used", "free"}:
            _fail()
        for key in ("high-threshold", "low-threshold"):
            if key in crm and (type(crm[key]) is not int or not 0 <= crm[key] <= 65535):
                _fail()
        if "high-threshold" in crm and (
            "low-threshold" not in crm or crm["high-threshold"] <= crm["low-threshold"]
        ):
            _fail()
        if crm.get("threshold-type") == "percentage" and (
            "high-threshold" not in crm
            or "low-threshold" not in crm
            or crm["high-threshold"] >= 100
            or crm["low-threshold"] >= 100
        ):
            _fail()
    warm = data.get("warm-restart-module", [])
    if not isinstance(warm, list) or len(warm) > 1:
        _fail()
    for row in warm:
        if (
            not isinstance(row, dict)
            or row.get("module") != "bgp"
            or set(row) - {"module", "timer", "eoiu"}
            or len(row) == 1
        ):
            _fail()
        if "timer" in row and (type(row["timer"]) is not int or not 1 <= row["timer"] <= 3600):
            _fail()
        if "eoiu" in row and type(row["eoiu"]) is not bool:
            _fail()
    ztp = data.get("ztp-mode")
    if ztp is not None:
        allowed = {
            "inband",
            "ipv4",
            "ipv6",
            "out-of-band",
            "activation-profile",
            "legacy-profile-value",
            "legacy-profile-schema-mismatch",
        }
        if not isinstance(ztp, dict) or not ztp or set(ztp) - allowed:
            _fail()
        for key in ("inband", "ipv4", "ipv6", "out-of-band"):
            if key in ztp and type(ztp[key]) is not bool:
                _fail()
        if "activation-profile" in ztp and ztp["activation-profile"] != "active":
            _fail()
        legacy = "legacy-profile-value" in ztp
        if (
            legacy != (ztp.get("legacy-profile-schema-mismatch") is True)
            or legacy
            and (
                not isinstance(ztp["legacy-profile-value"], str)
                or not ztp["legacy-profile-value"]
                or "activation-profile" in ztp
            )
        ):
            _fail()
        if "legacy-profile-schema-mismatch" in ztp and not legacy:
            _fail()
    locators = data.get("srv6-locator", [])
    if not isinstance(locators, list):
        _fail()
    locator_names = set()
    for row in locators:
        if (
            not isinstance(row, dict)
            or set(row)
            - {
                "name",
                "prefix",
                "block-length",
                "node-length",
                "function-length",
                "argument-length",
            }
            or not {"name", "prefix"} <= set(row)
        ):
            _fail()
        if not isinstance(row["name"], str) or not row["name"] or row["name"] in locator_names:
            _fail()
        locator_names.add(row["name"])
        if _ipv6(row["prefix"]) != row["prefix"]:
            _fail()
        for key, low, high in (
            ("block-length", 1, 128),
            ("node-length", 1, 128),
            ("function-length", 0, 128),
            ("argument-length", 0, 128),
        ):
            if key in row and (type(row[key]) is not int or not low <= row[key] <= high):
                _fail()
        effective = {
            "block-length": row.get("block-length", 32),
            "node-length": row.get("node-length", 16),
            "function-length": row.get("function-length", 16),
            "argument-length": row.get("argument-length", 0),
        }
        if sum(effective.values()) > 128:
            _fail()
    return data


def config_db(data):
    validate(data)
    out = {}
    if data.get("copp-group"):
        rows = {}
        for row in data["copp-group"]:
            fields = {
                "meter_type": row["meter-type"],
                "mode": row["mode"],
                "trap_action": row["trap-action"],
            }
            for model, native in (
                ("queue", "queue"),
                ("trap-priority", "trap_priority"),
                ("cir", "cir"),
                ("cbs", "cbs"),
                ("red-action", "red_action"),
            ):
                if model in row:
                    fields[native] = str(row[model])
            rows[row["name"]] = fields
        out["COPP_GROUP"] = rows
    if (crm := data.get("crm-route")) is not None:
        fields = {}
        for model, native in (
            ("threshold-type", "ipv4_route_threshold_type"),
            ("high-threshold", "ipv4_route_high_threshold"),
            ("low-threshold", "ipv4_route_low_threshold"),
        ):
            if model in crm:
                fields[native] = str(crm[model])
        out["CRM"] = {"Config": fields}
    if data.get("warm-restart-module"):
        rows = {}
        for row in data["warm-restart-module"]:
            fields = {}
            if "timer" in row:
                fields["bgp_timer"] = str(row["timer"])
            if "eoiu" in row:
                fields["bgp_eoiu"] = _encode_bool(row["eoiu"])
            rows[row["module"]] = fields
        out["WARM_RESTART"] = rows
    if (ztp := data.get("ztp-mode")) is not None:
        fields = {
            key: _encode_bool(ztp[key])
            for key in ("inband", "ipv4", "ipv6", "out-of-band")
            if key in ztp
        }
        if "activation-profile" in ztp:
            fields["profile"] = ztp["activation-profile"]
        if "legacy-profile-value" in ztp:
            fields["profile"] = ztp["legacy-profile-value"]
        out["ZTP"] = {"mode": fields}
    if data.get("srv6-locator"):
        rows = {}
        for row in data["srv6-locator"]:
            fields = {"prefix": row["prefix"]}
            for model, native in (
                ("block-length", "block_len"),
                ("node-length", "node_len"),
                ("function-length", "func_len"),
                ("argument-length", "arg_len"),
            ):
                if model in row:
                    fields[native] = str(row[model])
            rows[row["name"]] = fields
        out["SRV6_MY_LOCATORS"] = rows
    return out


def issues(data):
    result = set()
    if data.get("copp-group"):
        result.add("sonic-copp-policer-hardware-and-trap-mapping-review-required")
        if any(row.get("legacy-cbs-cir-schema-mismatch") for row in data["copp-group"]):
            result.add("sonic-copp-cbs-cir-pinned-yang-mismatch")
    if "crm-route" in data:
        result.add("sonic-crm-resource-capacity-review-required")
    if data.get("warm-restart-module"):
        result.add("sonic-warm-restart-recovery-review-required")
    if "ztp-mode" in data:
        result.add("sonic-ztp-external-discovery-and-server-review-required")
        if data["ztp-mode"].get("legacy-profile-schema-mismatch"):
            result.add("sonic-ztp-profile-pinned-yang-mismatch")
    if data.get("srv6-locator"):
        result.add("sonic-srv6-platform-and-routing-review-required")
    return result


class Projection:
    def __init__(self, platform):
        if platform != "sonic":
            _fail()
        self.tables = {}

    def consume(self, stmt):
        if not stmt.parents or stmt.parents[0] not in TABLES:
            return False
        table = stmt.parents[0]
        if (
            len(stmt.parents) != 1
            or not isinstance(stmt.command, str)
            or not isinstance(stmt.fields, dict)
        ):
            _fail()
        rows = self.tables.setdefault(table, {})
        if stmt.command in rows:
            _fail()
        if any(not isinstance(value, str) for value in stmt.fields.values()):
            _fail()
        rows[stmt.command] = dict(stmt.fields)
        return True

    def data(self):
        return parse(self.tables) if self.tables else None
