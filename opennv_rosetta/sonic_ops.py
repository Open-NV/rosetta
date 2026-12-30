"""Selected SONiC non-BGP operational CONFIG_DB controls."""

import ipaddress
import re

from .model import ConfigError

PROFILES = {"sonic"}
TABLES = {"COPP_TRAP", "COPP_GROUP", "CRM", "WARM_RESTART", "ZTP", "SRV6_MY_LOCATORS"}
# SWSS host interface trap names. Hardware and feature availability vary.
TRAP_IDS = frozenset(
    """
stp lacp eapol lldp pvrst igmp_query igmp_leave igmp_v1_report igmp_v2_report
igmp_v3_report sample_packet arp_req arp_resp dhcp ospf pim vrrp bgp dhcpv6
ospfv6 isis vrrpv6 bgpv6 neigh_discovery mld_v1_v2 mld_v1_report mld_v1_done
mld_v2_report ip2me ssh snmp l3_mtu_error ttl_error udld bfd bfdv6
src_nat_miss dest_nat_miss ldp bfd_micro bfdv6_micro neighbor_miss
""".split()
)
POLICER_ACTIONS = ("drop", "forward", "copy", "copy_cancel", "trap", "log", "deny", "transit")
POLICER_FIELDS = ("color", "green_action", "yellow_action", "red_action")
# Native field, model leaf and inclusive upper bound for each timer.
WARM_TIMERS = {
    "bgp": ("bgp_timer", "timer", 3600),
    "teamd": ("teamsyncd_timer", "teamsyncd-timer", 3600),
    "swss": ("neighsyncd_timer", "neighsyncd-timer", 9999),
}
CRM_RESOURCES = {
    "dnat_entry",
    "snat_entry",
    "ipmc_entry",
    "mpls_inseg",
    "mpls_nexthop",
    "srv6_my_sid_entry",
    "srv6_nexthop",
    "acl_counter",
    "acl_group",
    "acl_entry",
    "acl_table",
    "fdb_entry",
    "ipv4_neighbor",
    "ipv4_nexthop",
    "ipv4_route",
    "ipv6_neighbor",
    "ipv6_nexthop",
    "ipv6_route",
    "nexthop_group",
    "nexthop_group_member",
}


def _fail():
    raise ConfigError("Invalid SONiC operational-control configuration")


def _uint(value, maximum):
    if isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]{0,19}", value):
        value = int(value)
    if type(value) is not int or not 0 <= value <= maximum:
        _fail()
    return value


def _bool(value):
    if not isinstance(value, str) or value not in {"true", "false"}:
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


def _trap_rows(traps):
    if not isinstance(traps, dict) or not traps:
        _fail()
    for name, fields in traps.items():
        if (
            not isinstance(fields, dict)
            or set(fields) - {"trap_ids", "trap_group", "always_enabled"}
            or not isinstance(fields.get("trap_ids"), str)
        ):
            _fail()
        row = {"name": name, "trap-id": fields["trap_ids"].split(",")}
        if "trap_group" in fields:
            row["trap-group"] = fields["trap_group"]
        if "always_enabled" in fields:
            row["always-enabled"] = _bool(fields["always_enabled"])
        yield row


def _check_traps(rows):
    if not isinstance(rows, list) or not rows:
        _fail()
    names, assigned = set(), set()
    for row in rows:
        if (
            not isinstance(row, dict)
            or set(row) - {"name", "trap-id", "trap-group", "always-enabled"}
            or not {"name", "trap-id"} <= set(row)
            or not isinstance(row["trap-id"], list)
            or not row["trap-id"]
            or type(row.get("always-enabled", False)) is not bool
        ):
            _fail()
        for key in ("name", "trap-group"):
            if key in row and (
                not isinstance(row[key], str) or not re.fullmatch(r"[A-Za-z0-9_.:-]+", row[key])
            ):
                _fail()
        if row["name"] in names:
            _fail()
        names.add(row["name"])
        for trap in row["trap-id"]:
            if not isinstance(trap, str) or trap not in TRAP_IDS or trap in assigned:
                _fail()
            assigned.add(trap)


def parse(tables):
    data = {"profile": "sonic"}

    if "COPP_TRAP" in tables:
        data["copp-trap"] = list(_trap_rows(tables["COPP_TRAP"]))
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
                "pir",
                "pbs",
                *POLICER_FIELDS,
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
            for key in ("queue", "trap_priority"):
                if key in fields:
                    row[key.replace("_", "-")] = _decode_uint(fields[key], 4294967295)
            for key in ("cir", "cbs", "pir", "pbs"):
                if key in fields:
                    row[key] = _u64(fields[key])
            for key in POLICER_FIELDS:
                if key in fields:
                    row[key.replace("_", "-")] = fields[key]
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
            f"{resource}_{suffix}"
            for resource in CRM_RESOURCES
            for suffix in ("threshold_type", "high_threshold", "low_threshold")
        }
        if set(fields) - allowed - {"polling_interval"}:
            _fail()
        if "polling_interval" in fields:
            data["crm-polling-interval"] = _decode_uint(fields["polling_interval"], 65535)
        resources = []
        for resource in sorted(CRM_RESOURCES):
            suffixes = ("threshold_type", "high_threshold", "low_threshold")
            if not any(f"{resource}_{suffix}" in fields for suffix in suffixes):
                continue
            row = {"resource": resource}
            for suffix, model in (
                ("threshold_type", "threshold-type"),
                ("high_threshold", "high-threshold"),
                ("low_threshold", "low-threshold"),
            ):
                native = f"{resource}_{suffix}"
                if native in fields:
                    raw = fields[native]
                    if suffix == "threshold_type":
                        if not isinstance(raw, str) or raw not in {
                            "percentage",
                            "used",
                            "free",
                            "PERCENTAGE",
                            "USED",
                            "FREE",
                        }:
                            _fail()
                        row[model] = raw
                    else:
                        row[model] = _decode_uint(raw, 65535)
            if resource == "ipv4_route":
                # Keep the established path even alongside the newer resources.
                data["crm-route"] = {k: v for k, v in row.items() if k != "resource"}
            else:
                resources.append(row)
        if resources:
            data["crm-threshold"] = resources

    warm = tables.get("WARM_RESTART", {})
    if warm:
        if not isinstance(warm, dict):
            _fail()
        data["warm-restart-module"] = []
        for module, fields in warm.items():
            if module not in WARM_TIMERS or not isinstance(fields, dict) or not fields:
                _fail()
            native_timer, model_timer, timer_max = WARM_TIMERS[module]
            allowed = {native_timer, "bgp_eoiu"} if module == "bgp" else {native_timer}
            if set(fields) - allowed:
                _fail()
            row = {"module": module}
            if native_timer in fields:
                row[model_timer] = _decode_uint(fields[native_timer], timer_max)
                if row[model_timer] < 1:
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
        - {
            "profile",
            "copp-group",
            "copp-trap",
            "crm-polling-interval",
            "crm-route",
            "crm-threshold",
            "warm-restart-module",
            "ztp-mode",
            "srv6-locator",
        }
        or len(data) == 1
    ):
        _fail()
    if "copp-trap" in data:
        _check_traps(data["copp-trap"])
    copp = data.get("copp-group", [])
    if not isinstance(copp, list) or ("copp-group" in data and not copp):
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
                "pir",
                "pbs",
                "color",
                "green-action",
                "yellow-action",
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
        if row["meter-type"] not in ("packets", "bytes") or row["mode"] not in (
            "sr_tcm",
            "tr_tcm",
            "storm",
        ):
            _fail()
        if (
            any(
                row[k] not in POLICER_ACTIONS
                for k in ("trap-action", "green-action", "yellow-action", "red-action")
                if k in row
            )
            or row.get("color", "blind") not in ("aware", "blind")
            or (row["mode"] == "storm" and ("yellow-action" in row or "pbs" in row))
        ):
            _fail()
        for key, maximum in (("queue", 4294967295), ("trap-priority", 4294967295)):
            if key in row and (type(row[key]) is not int or not 0 <= row[key] <= maximum):
                _fail()
        for key in ("cir", "cbs", "pir", "pbs"):
            if key in row and (
                not isinstance(row[key], str)
                or not re.fullmatch(r"0|[1-9][0-9]{0,19}", row[key])
                or int(row[key]) > 18446744073709551615
            ):
                _fail()
        if "pir" in row and (
            row["mode"] != "tr_tcm" or not 0 < int(row.get("cir", 0)) <= int(row["pir"])
        ):
            _fail()
        if "pbs" in row and int(row["pbs"]) < int(row.get("cbs", 0)):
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
    if "crm-polling-interval" in data:
        poll = data["crm-polling-interval"]
        if type(poll) is not int or not 0 <= poll <= 65535:
            _fail()
    crm = data.get("crm-route")
    if crm is not None:
        if (
            not isinstance(crm, dict)
            or set(crm) - {"threshold-type", "high-threshold", "low-threshold"}
            or not crm
        ):
            _fail()
    thresholds = data.get("crm-threshold", [])
    if not isinstance(thresholds, list) or ("crm-threshold" in data and not thresholds):
        _fail()
    resources = set()
    if any(isinstance(r, dict) and r.get("resource") == "ipv4_route" for r in thresholds):
        _fail()
    if crm is not None:
        thresholds = [*thresholds, {"resource": "ipv4_route", **crm}]
    for row in thresholds:
        if (
            not isinstance(row, dict)
            or set(row) - {"resource", "threshold-type", "high-threshold", "low-threshold"}
            or len(row) < 2
            or "resource" not in row
            or not isinstance(row["resource"], str)
            or row["resource"] not in CRM_RESOURCES
        ):
            _fail()
        resource = row["resource"]
        if resource in resources:
            _fail()
        resources.add(resource)
        if "threshold-type" in row and (
            not isinstance(row["threshold-type"], str)
            or row["threshold-type"]
            not in {"percentage", "used", "free", "PERCENTAGE", "USED", "FREE"}
        ):
            _fail()
        for key in ("high-threshold", "low-threshold"):
            if key in row and (type(row[key]) is not int or not 0 <= row[key] <= 65535):
                _fail()
        if "high-threshold" in row or "low-threshold" in row:
            if (
                "high-threshold" not in row
                or "low-threshold" not in row
                or row["high-threshold"] <= row["low-threshold"]
            ):
                _fail()
        if row.get("threshold-type", "").lower() == "percentage" and (
            row.get("high-threshold", 100) >= 100
            or row.get("low-threshold", 100) >= 100
            or "high-threshold" not in row
            or "low-threshold" not in row
        ):
            _fail()
    warm = data.get("warm-restart-module", [])
    if not isinstance(warm, list) or len(warm) > 3:
        _fail()
    warm_modules = set()
    for row in warm:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("module"), str)
            or row["module"] not in WARM_TIMERS
            or len(row) == 1
            or row["module"] in warm_modules
        ):
            _fail()
        module = row["module"]
        warm_modules.add(module)
        _, timer_field, timer_max = WARM_TIMERS[module]
        allowed = {timer_field, "eoiu"} if module == "bgp" else {timer_field}
        if set(row) - {"module"} - allowed:
            _fail()
        if timer_field in row and (
            type(row[timer_field]) is not int or not 1 <= row[timer_field] <= timer_max
        ):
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
            for native in ("queue", "trap_priority", "cir", "cbs", "pir", "pbs", *POLICER_FIELDS):
                model = native.replace("_", "-")
                if model in row:
                    fields[native] = str(row[model])
            rows[row["name"]] = fields
        out["COPP_GROUP"] = rows
    if "copp-trap" in data:
        traps = {}
        for row in data["copp-trap"]:
            fields = {"trap_ids": ",".join(row["trap-id"])}
            if "trap-group" in row:
                fields["trap_group"] = row["trap-group"]
            if "always-enabled" in row:
                fields["always_enabled"] = _encode_bool(row["always-enabled"])
            traps[row["name"]] = fields
        out["COPP_TRAP"] = traps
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
    if "crm-polling-interval" in data:
        out.setdefault("CRM", {}).setdefault("Config", {})["polling_interval"] = str(
            data["crm-polling-interval"]
        )
    if data.get("crm-threshold"):
        fields = out.setdefault("CRM", {}).setdefault("Config", {})
        for row in data["crm-threshold"]:
            resource = row["resource"]
            for model, suffix in (
                ("threshold-type", "threshold_type"),
                ("high-threshold", "high_threshold"),
                ("low-threshold", "low_threshold"),
            ):
                if model in row:
                    fields[f"{resource}_{suffix}"] = str(row[model])
    if data.get("warm-restart-module"):
        rows = {}
        for row in data["warm-restart-module"]:
            fields = {}
            native_timer, model_timer, _ = WARM_TIMERS[row["module"]]
            if model_timer in row:
                fields[native_timer] = str(row[model_timer])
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
    if data.get("copp-trap"):
        result.add("sonic-copp-trap-activation-and-forwarding-review-required")
        if any("trap-group" not in row for row in data["copp-trap"]):
            result.add("sonic-copp-trap-group-unspecified")
    if data.get("copp-group"):
        result.add("sonic-copp-policer-hardware-and-trap-mapping-review-required")
        if any("cir" not in row or "cbs" not in row for row in data["copp-group"]):
            result.add("sonic-copp-incomplete-rate-and-burst-vs-schema-review-required")
        if any(row.get("legacy-cbs-cir-schema-mismatch") for row in data["copp-group"]):
            result.add("sonic-copp-cbs-cir-pinned-yang-mismatch")
    if data.keys() & {"crm-route", "crm-threshold", "crm-polling-interval"}:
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
