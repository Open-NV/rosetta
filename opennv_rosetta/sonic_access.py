"""Retain SONiC PAC example dialects and MAC-move guard configuration separately."""

import re

from .model import ConfigError

PROFILES = {"sonic"}
TABLES = {"HOSTAPD_GLOBAL_CONFIG", "PAC_PORT_CONFIG", "MAC_MOVE_GUARD"}
GUARD = {"action", "enabled", "action_interval", "detect_interval", "threshold"}
PAC = {
    "method_list",
    "priority_list",
    "port_pae_role",
    "port_control_mode",
    "host_control_mode",
    "reauth_period",
    "reauth_enable",
    "max_users_per_port",
}
NUMERIC = {"reauth_period", "max_users_per_port"}
BOOLEAN = {"enabled", "reauth_enable"}


def _require(condition):
    if not condition:
        raise ConfigError("Unsupported SONiC access-control row or field")


def _number(value):
    _require(isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]{0,9}", value))
    return int(value)


def _read(fields, allowed):
    _require(fields and fields.keys() <= allowed)
    row = {}
    for name, value in fields.items():
        key = name.replace("_", "-")
        if name in BOOLEAN:
            _require(value in ("true", "false"))
            value = value == "true"
        elif name in NUMERIC:
            # Preserve the input JSON scalar type alongside the typed quantity.
            if type(value) is int:
                row[key + "-encoding"] = "number"
            else:
                row[key + "-encoding"] = "string"
                value = _number(value)
        elif name in {"action_interval", "detect_interval", "threshold"}:
            value = _number(value)
        elif name in {"method_list", "priority_list"}:
            _require(
                isinstance(value, list) and value and all(x in ("dot1x", "mab") for x in value)
            )
        else:
            _require(isinstance(value, str))
        row[key] = value
    return row


class Projection:
    def __init__(self, platform):
        _require(platform == "sonic")
        self.settings = {"profile": "sonic"}

    def consume(self, stmt):
        if len(stmt.parents) != 1 or stmt.parents[0] not in TABLES:
            return False
        table = stmt.parents[0]
        if table == "MAC_MOVE_GUARD":
            _require(stmt.command == "GLOBAL" and "move-guard" not in self.settings)
            self.settings["move-guard"] = _read(stmt.fields, GUARD)
        elif table == "HOSTAPD_GLOBAL_CONFIG":
            _require(stmt.command == "global" and set(stmt.fields) == {"dot1x_system_auth_control"})
            self.settings["system-auth-control"] = stmt.fields["dot1x_system_auth_control"]
        else:
            self.settings.setdefault("pac-port", []).append(
                {"interface": stmt.command, **_read(stmt.fields, PAC)}
            )
        return True

    def data(self):
        if len(self.settings) > 1:
            return self.settings
        return None


def validate(data):
    _require(data["profile"] == "sonic" and len(data) > 1)
    if "move-guard" in data:
        _require(data["move-guard"])
    if "pac-port" in data:
        _require(data["pac-port"])
    for row in data.get("pac-port", []):
        _require(len(row) > 1 and re.fullmatch("Ethernet[0-9]+", row["interface"]))
        for name in ("max-users-per-port", "reauth-period"):
            _require((name in row) == (name + "-encoding" in row))
        for key in ("method-list", "priority-list"):
            if key in row:
                _require(row[key] and len(row[key]) == len(set(row[key])))
        if "priority-list" in row and "method-list" in row:
            _require(set(row["priority-list"]) == set(row["method-list"]))


def _write(row):
    fields = {}
    for key, value in row.items():
        if key == "interface" or key.endswith("-encoding"):
            continue
        if isinstance(value, bool):
            value = "true" if value else "false"
        elif isinstance(value, int) and row.get(key + "-encoding") != "number":
            value = str(value)
        fields[key.replace("-", "_")] = value
    return fields


def config_db(data):
    tables = {}
    if "system-auth-control" in data:
        tables["HOSTAPD_GLOBAL_CONFIG"] = {
            "global": {"dot1x_system_auth_control": data["system-auth-control"]}
        }
    if "pac-port" in data:
        tables["PAC_PORT_CONFIG"] = {row["interface"]: _write(row) for row in data["pac-port"]}
    if "move-guard" in data:
        tables["MAC_MOVE_GUARD"] = {"GLOBAL": _write(data["move-guard"])}
    return tables
