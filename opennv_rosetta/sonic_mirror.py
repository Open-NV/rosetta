"""Strict SONiC CONFIG_DB mirror-session subset for source-bound SPAN/ERSPAN."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,31}")
PORT = re.compile(r"(?:Ethernet|PortChannel)[0-9]+")
DESTINATION_PORT = re.compile(r"Ethernet[0-9]+")
GRE_TYPE = re.compile(r"(?:0[xX][0-9A-Fa-f]{1,4}|0|[1-9][0-9]{0,4})")
DIRECTIONS = ("RX", "TX", "BOTH")
SPAN_FIELDS = {"type", "src_port", "dst_port", "direction"}
ERSPAN_FIELDS = {"type", "src_port", "src_ip", "dst_ip", "gre_type", "direction", "dscp", "ttl"}


def _uint(value, low, high, field):
    if type(value) is int:
        number = value
    elif (
        isinstance(value, str)
        and len(value) <= len(str(high))
        and re.fullmatch(r"0|[1-9][0-9]*", value)
    ):
        number = int(value)
    else:
        raise ConfigError(f"Invalid SONiC mirror {field}")
    if not low <= number <= high:
        raise ConfigError(f"Invalid SONiC mirror {field}")
    return number


def _address(value, field):
    if not isinstance(value, str):
        raise ConfigError(f"Invalid SONiC mirror {field}")
    try:
        parsed = ipaddress.ip_address(value)
    except ValueError as exc:
        raise ConfigError(f"Invalid SONiC mirror {field}") from exc
    if str(parsed) != value:
        raise ConfigError(f"Noncanonical SONiC mirror {field}")
    return value


def _port(value, *, destination=False):
    pattern = DESTINATION_PORT if destination else PORT
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise ConfigError("Invalid SONiC mirror interface")
    return value


def _native_row(name, fields):
    if not isinstance(name, str) or not NAME.fullmatch(name) or not isinstance(fields, dict):
        raise ConfigError("Invalid SONiC mirror session")
    kind = fields.get("type")
    if kind == "SPAN":
        if set(fields) != SPAN_FIELDS or fields.get("direction") not in DIRECTIONS:
            raise ConfigError("Unsupported SONiC SPAN fields")
        return {
            "name": name,
            "type": "span",
            "source-port": _port(fields["src_port"]),
            "destination-port": _port(fields["dst_port"], destination=True),
            "direction": fields["direction"].lower(),
        }
    if kind == "ERSPAN":
        if set(fields) != ERSPAN_FIELDS or fields.get("direction") not in DIRECTIONS:
            raise ConfigError("Unsupported SONiC ERSPAN fields")
        source = _address(fields["src_ip"], "source address")
        destination = _address(fields["dst_ip"], "destination address")
        if ipaddress.ip_address(source).version != ipaddress.ip_address(destination).version:
            raise ConfigError("SONiC ERSPAN address families differ")
        gre = fields["gre_type"]
        if not isinstance(gre, str) or not GRE_TYPE.fullmatch(gre) or int(gre, 0) > 65535:
            raise ConfigError("Invalid SONiC ERSPAN GRE type")
        return {
            "name": name,
            "type": "erspan",
            "source-port": _port(fields["src_port"]),
            "source-address": source,
            "destination-address": destination,
            "gre-type": gre,
            "direction": fields["direction"].lower(),
            "dscp": _uint(fields["dscp"], 0, 63, "DSCP"),
            "ttl": _uint(fields["ttl"], 0, 255, "TTL"),
        }
    raise ConfigError("Unsupported SONiC mirror session type")


def validate(mirroring):
    if not isinstance(mirroring, dict) or set(mirroring) != {"profile", "session"}:
        raise ConfigError("Invalid SONiC mirror profile")
    if mirroring["profile"] != "sonic" or not isinstance(mirroring["session"], list):
        raise ConfigError("Invalid SONiC mirror profile")
    if not mirroring["session"]:
        raise ConfigError("Empty SONiC mirror session list")
    names = set()
    sources = set()
    destinations = set()
    for row in mirroring["session"]:
        if (
            not isinstance(row, dict)
            or "name" not in row
            or not isinstance(row["name"], str)
            or not NAME.fullmatch(row["name"])
        ):
            raise ConfigError("Invalid SONiC mirror session")
        name = row["name"]
        if name in names:
            raise ConfigError("Duplicate SONiC mirror session")
        names.add(name)
        kind = row.get("type")
        expected = (
            {"name", "type", "source-port", "destination-port", "direction"}
            if kind == "span"
            else {
                "name",
                "type",
                "source-port",
                "source-address",
                "destination-address",
                "gre-type",
                "direction",
                "dscp",
                "ttl",
            }
            if kind == "erspan"
            else set()
        )
        if set(row) != expected:
            raise ConfigError("Unsupported SONiC mirror session fields")
        if row["direction"] not in ("rx", "tx", "both"):
            raise ConfigError("Invalid mirror direction")
        native_fields = _to_native_fields(row)
        if _native_row(name, native_fields) != row:
            raise ConfigError("Noncanonical SONiC mirror model")
        sources.add(row["source-port"])
        if kind == "span":
            destinations.add(row["destination-port"])
        if sources & destinations:
            raise ConfigError("SONiC mirror source and destination ports overlap")


def _to_native_fields(row):
    if row["type"] == "span":
        return {
            "type": "SPAN",
            "src_port": row["source-port"],
            "dst_port": row["destination-port"],
            "direction": row["direction"].upper(),
        }
    return {
        "type": "ERSPAN",
        "src_port": row["source-port"],
        "src_ip": row["source-address"],
        "dst_ip": row["destination-address"],
        "gre_type": row["gre-type"],
        "direction": row["direction"].upper(),
        "dscp": row["dscp"],
        "ttl": row["ttl"],
    }


def consume(sessions, table, key, fields):
    if table != "MIRROR_SESSION":
        return False
    if not isinstance(sessions, list):
        raise ConfigError("Invalid SONiC mirror state")
    if any(row["name"] == key for row in sessions):
        raise ConfigError("Duplicate SONiC mirror session")
    sessions.append(_native_row(key, fields))
    return True


def render(mirroring):
    validate(mirroring)
    table = {}
    for row in mirroring["session"]:
        native = _to_native_fields(row)
        for field in ("dscp", "ttl"):
            if field in native:
                native[field] = str(native[field])
        table[row["name"]] = native
    return {"MIRROR_SESSION": table} if table else {}
