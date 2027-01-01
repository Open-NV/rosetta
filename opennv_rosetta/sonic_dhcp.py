"""Typed community SONiC DHCP CONFIG_DB projection.

The DHCP_SERVER table contains relay destinations. DHCP_SERVER_IPV4 and its
related tables describe the local DHCPv4 server and its allocation policy.
"""

from __future__ import annotations

import ipaddress
import json
import re
from collections.abc import Mapping

from .model import ConfigError
from .native import Statement

PROFILES = {"sonic"}
TABLES = (
    "DHCP_SERVER",
    "DHCP_SERVER_IPV4",
    "DHCP_SERVER_IPV4_CUSTOMIZED_OPTIONS",
    "DHCP_SERVER_IPV4_RANGE",
    "DHCP_SERVER_IPV4_PORT",
    "DHCP_SERVER_IPV4_MATCH",
    "DHCP_SERVER_IPV4_BINDING",
)
_PORT = re.compile(r"(?:Ethernet[0-9]+(?:/[0-9]+){0,3}|PortChannel[0-9]+)\Z", re.ASCII)
_VLAN = re.compile(r"Vlan(0|[1-9][0-9]{0,3})\Z", re.ASCII)
_CUSTOM_TYPES = {"string", "ipv4-address", "uint8", "uint16", "uint32"}


def _fail():
    raise ConfigError("Invalid SONiC DHCP configuration")


def _name(value, *, max_length=255, delimiters="|,"):
    if (
        not isinstance(value, str)
        or not value
        or len(value) > max_length
        or value != value.strip()
        or any(ord(char) < 32 or ord(char) == 127 or char in delimiters for char in value)
    ):
        _fail()
    return value


def _ip(value):
    if not isinstance(value, str):
        _fail()
    try:
        parsed = ipaddress.ip_address(value)
    except ValueError:
        _fail()
    if str(parsed) != value or "%" in value:
        _fail()
    return value


def _v4(value):
    if _ip(value).find(":") >= 0:
        _fail()
    return value


def _uint_string(value, low, high):
    if not isinstance(value, str) or not re.fullmatch(r"(?:0|[1-9][0-9]{0,9})", value, re.ASCII):
        _fail()
    number = int(value)
    if not low <= number <= high:
        _fail()
    return number


def _match_value(value):
    if not isinstance(value, str) or not value or value != value.strip():
        _fail()
    try:
        size = len(value.encode("utf-8"))
    except UnicodeEncodeError:
        _fail()
    if size > 255:
        _fail()
    return value


def _leaf_list(values, parser, *, minimum=1, maximum=None):
    if not isinstance(values, list) or any(not isinstance(item, str) for item in values):
        _fail()
    if len(values) < minimum or (maximum is not None and len(values) > maximum):
        _fail()
    parsed = [parser(item) for item in values]
    if len(parsed) != len(set(parsed)):
        _fail()
    return parsed


def _mask(value):
    value = _v4(value)
    try:
        if str(ipaddress.IPv4Network(f"0.0.0.0/{value}").netmask) != value:
            _fail()
        return value
    except ValueError:
        _fail()


def _row_fields(fields, allowed, required=()):
    if (
        not isinstance(fields, Mapping)
        or set(fields) - set(allowed)
        or not set(required) <= set(fields)
    ):
        _fail()
    for key, value in fields.items():
        expected = (
            list if key in {"customized_options", "range", "ranges", "matches", "ips"} else str
        )
        if not isinstance(value, expected):
            _fail()
    return fields


def _parse_custom_value(value, custom_type):
    if not isinstance(value, str) or len(value) > 255:
        _fail()
    if custom_type == "ipv4-address":
        return _v4(value)
    if custom_type in {"uint8", "uint16", "uint32"}:
        bits = int(custom_type.removeprefix("uint"))
        _uint_string(value, 0, (1 << bits) - 1)
    return value


class Projection:
    """Consume only the seven DHCP CONFIG_DB tables modeled here."""

    def __init__(self, profile: str):
        if profile not in PROFILES:
            _fail()
        self.config = {"profile": profile}

    def _append(self, key, row, name):
        rows = self.config.setdefault(key, [])
        fields = name if isinstance(name, tuple) else (name,)
        if any(all(existing[field] == row[field] for field in fields) for existing in rows):
            _fail()
        rows.append(row)

    def consume(self, statement: Statement) -> bool:
        if not isinstance(statement, Statement) or not statement.parents:
            return False
        table, key, fields = statement.parents[0], statement.command, statement.fields
        if table not in TABLES:
            if table.startswith("DHCP_SERVER_IPV4_"):
                _fail()
            return False
        if not key:
            _fail()
        if table == "DHCP_SERVER":
            if not isinstance(fields, Mapping) or fields:
                _fail()
            self._append("relay-target", {"address": _ip(key)}, "address")
            return True
        if table == "DHCP_SERVER_IPV4":
            match = _VLAN.fullmatch(key)
            if not match or int(match[1]) < 1 or int(match[1]) > 4094:
                _fail()
            _row_fields(
                fields,
                {"gateway", "lease_time", "mode", "netmask", "state", "customized_options"},
                {"lease_time", "mode", "netmask", "state"},
            )
            row = {"name": key}
            if "gateway" in fields:
                row["gateway"] = _v4(fields["gateway"])
            row["lease-time"] = _uint_string(fields["lease_time"], 1, 4294967295)
            if fields["mode"] not in {"PORT", "MATCH"}:
                _fail()
            row["mode"] = fields["mode"]
            row["netmask"] = _mask(fields["netmask"])
            if fields["state"] not in {"enabled", "disabled"}:
                _fail()
            row["state"] = fields["state"]
            if "customized_options" in fields:
                row["customized-options"] = _leaf_list(
                    fields["customized_options"], lambda value: _name(value)
                )
            self._append("vlan-server", row, "name")
            return True
        if table == "DHCP_SERVER_IPV4_RANGE":
            name = _name(key)
            fields = _row_fields(fields, {"range"}, {"range"})
            values = _leaf_list(fields["range"], _v4, minimum=1, maximum=2)
            if len(values) == 2 and int(ipaddress.IPv4Address(values[0])) > int(
                ipaddress.IPv4Address(values[1])
            ):
                _fail()
            self._append("range", {"name": name, "addresses": values}, "name")
            return True
        if table == "DHCP_SERVER_IPV4_PORT":
            if key.count("|") != 1:
                _fail()
            name, port = key.split("|", 1)
            name = _name(name)
            if not _PORT.fullmatch(port):
                _fail()
            fields = _row_fields(fields, {"ips", "ranges"})
            if ("ips" in fields) == ("ranges" in fields):
                _fail()
            row = {"name": name, "port": port}
            if "ips" in fields:
                row["ips"] = _leaf_list(fields["ips"], _v4)
            if "ranges" in fields:
                row["ranges"] = _leaf_list(fields["ranges"], lambda value: _name(value))
            self._append("port-binding", row, ("name", "port"))
            return True
        if table == "DHCP_SERVER_IPV4_BINDING":
            if key.count("|") != 1:
                _fail()
            name, binding = key.split("|")
            fields = _row_fields(fields, {"ips", "ranges", "matches"}, {"matches"})
            if ("ips" in fields) == ("ranges" in fields):
                _fail()
            alloc = "ips" if "ips" in fields else "ranges"
            row = {
                "name": name,
                "binding": _name(binding, delimiters="|"),
                "matches": _leaf_list(fields["matches"], _name, maximum=2),
                alloc: _leaf_list(fields[alloc], _v4 if alloc == "ips" else _name),
            }
            self._append("match-binding", row, ("name", "binding"))
            return True
        if table == "DHCP_SERVER_IPV4_MATCH":
            name = _name(key)
            fields = _row_fields(fields, {"type", "value"}, {"type", "value"})
            if fields["type"] not in {"circuit_id", "option60"}:
                _fail()
            _match_value(fields["value"])
            self._append(
                "match-condition",
                {"name": name, "type": fields["type"], "value": fields["value"]},
                "name",
            )
            return True
        if table == "DHCP_SERVER_IPV4_CUSTOMIZED_OPTIONS":
            name = _name(key)
            fields = _row_fields(fields, {"always_send", "id", "type", "value"}, {"id", "value"})
            option_id = _uint_string(fields["id"], 1, 254)
            row = {"name": name, "id": option_id, "value": fields["value"]}
            if "type" in fields:
                if fields["type"] not in _CUSTOM_TYPES:
                    _fail()
                row["type"] = fields["type"]
                row["value"] = _parse_custom_value(fields["value"], fields["type"])
            else:
                row["value"] = _parse_custom_value(fields["value"], None)
            if "always_send" in fields:
                if fields["always_send"] not in {"true", "false"}:
                    _fail()
                row["always-send"] = fields["always_send"] == "true"
            self._append("custom-option", row, "name")
            return True
        _fail()

    def data(self):
        if len(self.config) == 1:
            return None
        validate(self.config)
        return self.config


def validate(data):
    if (
        not isinstance(data, dict)
        or data.get("profile") != "sonic"
        or set(data)
        - {
            "profile",
            "relay-target",
            "vlan-server",
            "range",
            "port-binding",
            "match-binding",
            "match-condition",
            "custom-option",
        }
    ):
        _fail()
    if set(data) == {"profile"}:
        _fail()
    for field in (
        "relay-target",
        "vlan-server",
        "range",
        "port-binding",
        "match-binding",
        "match-condition",
        "custom-option",
    ):
        rows = data.get(field, [])
        if not isinstance(rows, list) or (field in data and not rows):
            _fail()
        if field == "relay-target":
            key, required = "address", {"address"}
        elif field == "vlan-server":
            key, required = "name", {"name", "lease-time", "mode", "netmask", "state"}
        elif field == "range":
            key, required = "name", {"name", "addresses"}
        elif field == "match-binding":
            key, required = ("name", "binding"), {"name", "binding", "matches"}
        elif field == "port-binding":
            key, required = ("name", "port"), {"name", "port"}
        elif field == "match-condition":
            key, required = "name", {"name", "type", "value"}
        else:
            key, required = "name", {"name", "id", "value"}
        seen = set()
        for row in rows:
            if not isinstance(row, dict) or not required <= set(row):
                _fail()
            identity = tuple(row[k] for k in key) if isinstance(key, tuple) else row[key]
            identities = identity if isinstance(identity, tuple) else (identity,)
            if not all(isinstance(item, str) for item in identities):
                _fail()
            if identity in seen:
                _fail()
            seen.add(identity)
            if field == "relay-target":
                if set(row) != {"address"} or _ip(row["address"]) != row["address"]:
                    _fail()
            elif field == "vlan-server":
                if set(row) - {
                    "name",
                    "gateway",
                    "lease-time",
                    "mode",
                    "netmask",
                    "state",
                    "customized-options",
                }:
                    _fail()
                name = row["name"]
                match = _VLAN.fullmatch(name) if isinstance(name, str) else None
                if not match or not 1 <= int(match[1]) <= 4094:
                    _fail()
                if "gateway" in row:
                    _v4(row["gateway"])
                if type(row["lease-time"]) is not int or not 1 <= row["lease-time"] <= 4294967295:
                    _fail()
                if not isinstance(row["mode"], str) or row["mode"] not in {"PORT", "MATCH"}:
                    _fail()
                if not isinstance(row["state"], str) or row["state"] not in {"enabled", "disabled"}:
                    _fail()
                if _mask(row["netmask"]) != row["netmask"]:
                    _fail()
                if "customized-options" in row:
                    if (
                        not isinstance(row["customized-options"], list)
                        or not row["customized-options"]
                    ):
                        _fail()
                    for name in row["customized-options"]:
                        _name(name)
                    if len(row["customized-options"]) != len(set(row["customized-options"])):
                        _fail()
            elif field == "range":
                if set(row) != {"name", "addresses"}:
                    _fail()
                _name(row["name"])
                addresses = row["addresses"]
                if not isinstance(addresses, list) or not 1 <= len(addresses) <= 2:
                    _fail()
                values = [_v4(value) for value in addresses]
                if len(values) != len(set(values)) or (
                    len(values) == 2
                    and int(ipaddress.IPv4Address(values[0]))
                    > int(ipaddress.IPv4Address(values[1]))
                ):
                    _fail()
            elif field in {"port-binding", "match-binding"}:
                if set(row) - required not in ({"ips"}, {"ranges"}):
                    _fail()
                vlan = _VLAN.fullmatch(row["name"])
                if not vlan or not 1 <= int(vlan[1]) <= 4094:
                    _fail()
                if field == "port-binding":
                    if not _PORT.fullmatch(row["port"]):
                        _fail()
                else:
                    _name(row["binding"], delimiters="|")
                    tags = row["matches"]
                    if not isinstance(tags, list) or not 1 <= len(tags) <= 2:
                        _fail()
                    if len({_name(tag) for tag in tags}) != len(tags):
                        _fail()
                list_key = "ips" if "ips" in row else "ranges"
                values = row[list_key]
                if not isinstance(values, list) or not values:
                    _fail()
                for value in values:
                    _v4(value) if list_key == "ips" else _name(value)
                if len(values) != len(set(values)):
                    _fail()
            elif field == "match-condition":
                if set(row) != {"name", "type", "value"}:
                    _fail()
                _name(row["name"])
                if not isinstance(row["type"], str) or row["type"] not in {
                    "circuit_id",
                    "option60",
                }:
                    _fail()
                _match_value(row["value"])
            else:
                if set(row) - {"name", "id", "type", "value", "always-send"}:
                    _fail()
                _name(row["name"])
                if type(row["id"]) is not int or not 1 <= row["id"] <= 254:
                    _fail()
                if "type" in row and (
                    not isinstance(row["type"], str) or row["type"] not in _CUSTOM_TYPES
                ):
                    _fail()
                _parse_custom_value(row["value"], row.get("type"))
                if "always-send" in row and type(row["always-send"]) is not bool:
                    _fail()
    _validate_available_references(data)
    return data


def _validate_available_references(data):
    """Check references when the referenced CONFIG_DB table is in this model."""
    custom_names = {row["name"] for row in data.get("custom-option", [])}
    ranges = {r["name"]: r["addresses"] for r in data.get("range", [])}
    servers = {r["name"]: r for r in data.get("vlan-server", [])}
    matches = {r["name"]: r["type"] for r in data.get("match-condition", [])}
    if "custom-option" in data:
        for server in servers.values():
            if set(server.get("customized-options", [])) - custom_names:
                _fail()
    for kind, mode in (("port-binding", "PORT"), ("match-binding", "MATCH")):
        for binding in data.get(kind, []):
            if ranges and set(binding.get("ranges", [])) - ranges.keys():
                _fail()
            if matches and "matches" in binding:
                tags = binding["matches"]
                if set(tags) - matches.keys() or len({matches[t] for t in tags}) != len(tags):
                    _fail()
            if not servers:
                continue
            scope = servers.get(binding["name"])
            if not scope or scope["mode"] != mode:
                _fail()
            if "gateway" not in scope:
                continue
            router = ipaddress.IPv4Address(scope["gateway"])
            subnet = ipaddress.IPv4Network(f"{router}/{scope['netmask']}", strict=False)
            allocations = [[x] for x in binding.get("ips", [])]
            allocations.extend(ranges[x] for x in binding.get("ranges", []) if x in ranges)
            for allocation in allocations:
                low, high = map(ipaddress.IPv4Address, (allocation[0], allocation[-1]))
                if (
                    not subnet.network_address < low <= high < subnet.broadcast_address
                    or low <= router <= high
                ):
                    _fail()


def config_db(data):
    validate(data)
    result = {}
    if data.get("relay-target"):
        result["DHCP_SERVER"] = {row["address"]: {} for row in data["relay-target"]}
    if data.get("vlan-server"):
        rows = {}
        for row in data["vlan-server"]:
            fields = {
                "lease_time": str(row["lease-time"]),
                "mode": row["mode"],
                "netmask": row["netmask"],
                "state": row["state"],
            }
            if "gateway" in row:
                fields["gateway"] = row["gateway"]
            if "customized-options" in row:
                fields["customized_options"] = list(row["customized-options"])
            rows[row["name"]] = fields
        result["DHCP_SERVER_IPV4"] = rows
    if data.get("custom-option"):
        rows = {}
        for row in data["custom-option"]:
            fields = {"id": str(row["id"]), "value": row["value"]}
            if "type" in row:
                fields["type"] = row["type"]
            if "always-send" in row:
                fields["always_send"] = str(row["always-send"]).lower()
            rows[row["name"]] = fields
        result["DHCP_SERVER_IPV4_CUSTOMIZED_OPTIONS"] = rows
    if data.get("range"):
        result["DHCP_SERVER_IPV4_RANGE"] = {
            row["name"]: {"range": list(row["addresses"])} for row in data["range"]
        }
    if data.get("port-binding"):
        table = {}
        for row in data["port-binding"]:
            list_key = "ips" if "ips" in row else "ranges"
            table[f"{row['name']}|{row['port']}"] = {list_key: list(row[list_key])}
        result["DHCP_SERVER_IPV4_PORT"] = table
    if data.get("match-binding"):
        table = {}
        for row in data["match-binding"]:
            alloc = "ips" if "ips" in row else "ranges"
            table[f"{row['name']}|{row['binding']}"] = {
                "matches": list(row["matches"]),
                alloc: list(row[alloc]),
            }
        result["DHCP_SERVER_IPV4_BINDING"] = table
    if data.get("match-condition"):
        result["DHCP_SERVER_IPV4_MATCH"] = {
            row["name"]: {"type": row["type"], "value": row["value"]}
            for row in data["match-condition"]
        }
    return result


def render(profile, data):
    if profile != "sonic":
        _fail()
    return json.dumps(config_db(data), indent=2, ensure_ascii=False) + "\n"
