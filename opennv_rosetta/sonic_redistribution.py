"""Typed, bounded SONiC route redistribution and source-protocol route maps."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping

from . import sonic_policy_actions
from .model import ConfigError
from .native import Statement

PROFILES = {"sonic"}
TABLES = {"ROUTE_REDISTRIBUTE", "ROUTE_MAP_SET", "ROUTE_MAP"}
_PREFIX_FIELDS = {
    "match_prefix_set": "match-prefix-set",
    "match_ipv6_prefix_set": "match-ipv6-prefix-set",
}
_PROTOCOLS = {"bgp", "connected", "ospf", "ospf3", "static"}
_NAME = re.compile(r"[A-Za-z0-9_.:-]{1,128}\Z", re.ASCII)


def _fail():
    raise ConfigError("Invalid SONiC redistribution configuration")


def _name(value):
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        _fail()
    return value


def _uint(value, low, high):
    if not isinstance(value, str) or not re.fullmatch(r"0|[1-9][0-9]{0,9}", value, re.ASCII):
        _fail()
    result = int(value)
    if not low <= result <= high:
        _fail()
    return result


def _fields(fields, allowed, required=()):
    if (
        not isinstance(fields, Mapping)
        or set(fields) - set(allowed)
        or not set(required) <= set(fields)
    ):
        _fail()
    return fields


def _insert(rows, identity, row):
    fields = identity if isinstance(identity, tuple) else (identity,)
    if any(all(existing[field] == row[field] for field in fields) for existing in rows):
        _fail()
    rows.append(row)


def _redistribution_key(key):
    if not isinstance(key, str):
        _fail()
    parts = key.split("|")
    if len(parts) != 4:
        _fail()
    vrf, source, destination, family = parts
    if vrf != "default":
        _name(vrf)
    if source not in _PROTOCOLS or source == "bgp" or destination != "bgp":
        _fail()
    if (source, family) in {("ospf", "ipv6"), ("ospf3", "ipv4")}:
        _fail()
    if family not in {"ipv4", "ipv6"}:
        _fail()
    return vrf, source, destination, family


def validate_ownership(device):
    data = device["sonic-redistribution"]
    reserved = {r["name"] for r in data.get("route-map-set", [])}
    reserved.update(r["name"] for r in data.get("route-map-statement", []))
    reserved.update(r["route-map"] for r in data.get("redistribution", []) if "route-map" in r)
    if reserved.intersection(
        r["name"] for r in device.get("routing-policy", {}).get("route-map", [])
    ):
        raise ConfigError("Conflicting SONiC route-map ownership")
    identified = {r["name"] for r in data.get("route-map-set", [])}
    identified.update(
        r["name"] for r in data.get("route-map-statement", []) if "match-protocol" in r
    )
    identified.update(r["route-map"] for r in data.get("redistribution", []) if "route-map" in r)
    if reserved - identified:
        raise ConfigError("Unscoped SONiC route-map statement")


class Projection:
    """Consume only the CONFIG_DB rows represented by this projection."""

    def __init__(self, profile: str):
        if profile not in PROFILES:
            _fail()
        self.config = {"profile": profile}
        self.owned = None

    def prepare(self, statements):
        """Route each complete map to exactly one parser, regardless of table order."""
        self.owned = set()
        for statement in statements:
            table = statement.parents[0]
            if table == "ROUTE_MAP_SET":
                self.owned.add(statement.command)
            elif table == "ROUTE_MAP" and "match_protocol" in statement.fields:
                self.owned.add(statement.command.partition("|")[0])
            elif table == "ROUTE_REDISTRIBUTE" and "route_map" in statement.fields:
                names = statement.fields["route_map"]
                if not isinstance(names, list) or len(names) != 1:
                    _fail()
                self.owned.add(_name(names[0]))

    def consume(self, statement: Statement) -> bool:
        if not isinstance(statement, Statement) or not statement.parents:
            return False
        table = statement.parents[0]
        if table not in TABLES:
            return False
        key, fields = statement.command, statement.fields
        if not isinstance(key, str) or not key:
            _fail()

        if table == "ROUTE_MAP_SET":
            name = _name(key)
            _fields(fields, {"name"}, {"name"})
            if fields["name"] != name:
                _fail()
            row = {"name": name}
            _insert(self.config.setdefault("route-map-set", []), "name", row)
            return True

        if table == "ROUTE_MAP":
            name, separator, sequence_text = key.rpartition("|")
            if not separator:
                _fail()
            if self.owned is not None and name not in self.owned:
                return False
            name = _name(name)
            sequence = _uint(sequence_text, 1, 65535)
            _fields(
                fields,
                {"route_operation", "match_protocol", *_PREFIX_FIELDS}
                | sonic_policy_actions.NATIVE,
                {"route_operation"},
            )
            action = fields["route_operation"]
            if not isinstance(action, str) or action not in {"permit", "deny"}:
                _fail()
            row = {"name": name, "sequence": sequence, "action": action}
            if "match_protocol" in fields:
                protocol = fields["match_protocol"]
                if not isinstance(protocol, str) or protocol not in _PROTOCOLS:
                    _fail()
                row["match-protocol"] = protocol
            for field, key in _PREFIX_FIELDS.items():
                if field in fields:
                    row[key] = _name(fields[field])
            sonic_policy_actions.consume(row, fields)
            _insert(
                self.config.setdefault("route-map-statement", []),
                ("name", "sequence"),
                row,
            )
            return True

        vrf, source, destination, family = _redistribution_key(key)
        _fields(fields, {"route_map", "metric"})
        row = {
            "vrf": vrf,
            "source-protocol": source,
            "destination-protocol": destination,
            "address-family": family,
        }
        if "route_map" in fields:
            maps = fields["route_map"]
            if not isinstance(maps, list) or len(maps) != 1:
                _fail()
            row["route-map"] = _name(maps[0])
        if "metric" in fields:
            row["metric"] = _uint(fields["metric"], 0, 4294967295)
        _insert(
            self.config.setdefault("redistribution", []),
            ("vrf", "source-protocol", "destination-protocol", "address-family"),
            row,
        )
        return True

    def data(self):
        if len(self.config) == 1:
            return None
        validate(self.config)
        return self.config


def validate(data):
    allowed = {"profile", "redistribution", "route-map-set", "route-map-statement"}
    if not isinstance(data, dict) or data.get("profile") != "sonic" or set(data) - allowed:
        _fail()
    if set(data) == {"profile"}:
        _fail()

    for key in ("redistribution", "route-map-set", "route-map-statement"):
        if key in data and not isinstance(data[key], list):
            _fail()

    seen = set()
    for row in data.get("route-map-set", []):
        if not isinstance(row, dict) or set(row) != {"name"}:
            _fail()
        name = _name(row["name"])
        if name in seen:
            _fail()
        seen.add(name)
    set_names = seen

    seen = set()
    rule_names = set()
    for row in data.get("route-map-statement", []):
        if not isinstance(row, dict) or set(row) - {
            "name",
            "sequence",
            "action",
            "match-protocol",
            *_PREFIX_FIELDS.values(),
            "sonic-actions",
            "local-preference",
        }:
            _fail()
        name = _name(row.get("name"))
        sequence = row.get("sequence")
        if type(sequence) is not int or not 1 <= sequence <= 65535:
            _fail()
        identity = name, sequence
        if identity in seen:
            _fail()
        seen.add(identity)
        rule_names.add(name)
        if not isinstance(row.get("action"), str) or row["action"] not in {"permit", "deny"}:
            _fail()
        matches = row.keys() & _PREFIX_FIELDS.values()
        if matches:
            if len(matches) != 1 or name not in set_names:
                _fail()
            _name(row[next(iter(matches))])
        if {"local-preference", "sonic-actions"}.intersection(row):
            if name not in set_names:
                _fail()
            sonic_policy_actions.validate(row)
        if "match-protocol" in row:
            if (
                not isinstance(row["match-protocol"], str)
                or row["match-protocol"] not in _PROTOCOLS
            ):
                _fail()
    if "route-map-set" in data and rule_names - set_names:
        _fail()

    seen = set()
    for row in data.get("redistribution", []):
        required = {"vrf", "source-protocol", "destination-protocol", "address-family"}
        if (
            not isinstance(row, dict)
            or not required <= set(row)
            or set(row) - required - {"route-map", "metric"}
        ):
            _fail()
        identity = tuple(
            row[field]
            for field in ("vrf", "source-protocol", "destination-protocol", "address-family")
        )
        if not all(isinstance(value, str) for value in identity):
            _fail()
        if identity != _redistribution_key("|".join(identity)) or identity in seen:
            _fail()
        seen.add(identity)
        if "route-map" in row:
            _name(row["route-map"])
            if "route-map-set" in data and row["route-map"] not in set_names:
                _fail()
            if "route-map-statement" in data and row["route-map"] not in rule_names:
                _fail()
        if "metric" in row and (
            type(row["metric"]) is not int or not 0 <= row["metric"] <= 4294967295
        ):
            _fail()
    return data


def config_db(data):
    validate(data)
    result = {}
    if data.get("route-map-set"):
        result["ROUTE_MAP_SET"] = {
            row["name"]: {"name": row["name"]} for row in data["route-map-set"]
        }
    if data.get("route-map-statement"):
        result["ROUTE_MAP"] = {
            f"{row['name']}|{row['sequence']}": {
                **{"route_operation": row["action"]},
                **({"match_protocol": row["match-protocol"]} if "match-protocol" in row else {}),
                **{field: row[leaf] for field, leaf in _PREFIX_FIELDS.items() if leaf in row},
                **sonic_policy_actions.render(row),
            }
            for row in data["route-map-statement"]
        }
    if data.get("redistribution"):
        result["ROUTE_REDISTRIBUTE"] = {
            "|".join(
                row[field]
                for field in ("vrf", "source-protocol", "destination-protocol", "address-family")
            ): {
                **({"route_map": [row["route-map"]]} if "route-map" in row else {}),
                **({"metric": str(row["metric"])} if "metric" in row else {}),
            }
            for row in data["redistribution"]
        }
    return result


def render(profile, data):
    if profile != "sonic":
        _fail()
    return json.dumps(config_db(data), indent=2, ensure_ascii=False) + "\n"
