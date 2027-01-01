"""Bounded VyOS LLDP management addresses, SNMP and per-port location data."""

from __future__ import annotations

import ipaddress
import re
from decimal import Decimal, InvalidOperation

from .model import ConfigError

KEYS = {"vyos-lldp-management-address", "vyos-lldp-snmp", "vyos-lldp-location"}

_IFACE = re.compile(
    r"(?:eth(?:0|[1-9][0-9]{0,4})(?:\.(?:[1-9][0-9]{0,3}))?|bond(?:0|[1-9][0-9]{0,4})|br(?:0|[1-9][0-9]{0,4}))"
)
_COORD = re.compile(r"([0-9]{1,3}(?:\.[0-9]{1,24})?)([NSEWnsew])")
_ELIN = re.compile(r"[0-9]{10,25}")
_DATUMS = {"WGS84", "NAD83", "MLLW"}
_FIELDS = {"name", "latitude", "longitude", "datum", "altitude", "elin"}


def _fail():
    raise ConfigError("Invalid or unsupported VyOS LLDP option")


def _address(value: object) -> str:
    if not isinstance(value, str):
        _fail()
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        _fail()
    if (
        "%" in value
        or address.is_multicast
        or address.is_unspecified
        or value == "255.255.255.255"
        or str(address) != value
    ):
        _fail()
    return str(address)


def _coordinate(value: object, axis: str) -> str:
    if not isinstance(value, str) or (match := _COORD.fullmatch(value)) is None:
        _fail()
    number = match[1]
    hemisphere = match[2].upper()
    expected = {"latitude": {"N", "S"}, "longitude": {"E", "W"}}[axis]
    try:
        magnitude = Decimal(number)
    except InvalidOperation:
        _fail()
    limit = 90 if axis == "latitude" else 180
    if not magnitude.is_finite() or hemisphere not in expected or not 0 <= magnitude <= limit:
        _fail()
    return value


def _interface(value: object) -> bool:
    if not isinstance(value, str) or _IFACE.fullmatch(value) is None:
        return False
    if value.startswith("eth") and "." in value:
        return int(value.rsplit(".", 1)[1]) <= 4094
    return True


def _row(cfg: dict, name: str) -> dict:
    rows = cfg.setdefault("vyos-lldp-location", [])
    if not isinstance(rows, list):
        _fail()
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("name"), str):
            _fail()
        if row["name"] == name:
            return row
    row = {"name": name}
    rows.append(row)
    return row


def consume(cfg: dict, fields: tuple[str, ...]) -> bool:
    """Collect supported full `set service lldp ...` paths into system config."""
    if not isinstance(fields, tuple) or not all(isinstance(part, str) for part in fields):
        _fail()
    if fields[:3] != ("set", "service", "lldp"):
        return False
    if not isinstance(cfg, dict):
        _fail()
    rest = fields[3:]
    if len(rest) == 2 and rest[0] == "management-address":
        address = _address(rest[1])
        addresses = cfg.setdefault("vyos-lldp-management-address", [])
        if not isinstance(addresses, list) or address in addresses:
            _fail()
        addresses.append(address)
        return True
    if rest == ("snmp",):
        if "vyos-lldp-snmp" in cfg:
            _fail()
        cfg["vyos-lldp-snmp"] = True
        return True
    if len(rest) < 3 or rest[0] != "interface" or rest[2] != "location":
        return False
    name = rest[1]
    if not _interface(name):
        _fail()
    if rest[2:4] == ("location", "elin") and len(rest) == 5:
        value = rest[4]
        if not _ELIN.fullmatch(value):
            _fail()
        row = _row(cfg, name)
        if "elin" in row:
            _fail()
        row["elin"] = value
        return True
    if rest[2:4] == ("location", "coordinate-based") and len(rest) == 6:
        leaf, value = rest[4:]
        if leaf == "latitude":
            value = _coordinate(value, leaf)
        elif leaf == "longitude":
            value = _coordinate(value, leaf)
        elif leaf == "datum":
            if value not in _DATUMS:
                _fail()
        elif leaf == "altitude":
            if (
                not re.fullmatch(r"[+-]?[0-9]{1,10}", value)
                or not -(2**31) <= int(value) <= 2**31 - 1
            ):
                _fail()
            value = int(value)
        else:
            _fail()
        row = _row(cfg, name)
        if leaf in row:
            _fail()
        row[leaf] = value
        return True
    _fail()


def validate(cfg: dict) -> None:
    """Validate the extension against the base LLDP rows in the same system config."""
    if not isinstance(cfg, dict):
        _fail()
    if "vyos-lldp-management-address" in cfg:
        addresses = cfg["vyos-lldp-management-address"]
        if not isinstance(addresses, list) or not addresses:
            _fail()
        for address in addresses:
            if _address(address) != address:
                _fail()
        if len(addresses) != len(set(addresses)):
            _fail()
    if "vyos-lldp-snmp" in cfg and cfg["vyos-lldp-snmp"] is not True:
        _fail()
    if "vyos-lldp-location" not in cfg:
        return
    rows = cfg["vyos-lldp-location"]
    if not isinstance(rows, list) or not rows:
        _fail()
    seen = set()
    bare = cfg.get("lldp-interface", [])
    if not isinstance(bare, list):
        _fail()
    for row in rows:
        if not isinstance(row, dict) or set(row) - _FIELDS:
            _fail()
        name = row.get("name")
        if not _interface(name) or name in seen or name in bare:
            _fail()
        seen.add(name)
        coordinate_keys = {"latitude", "longitude", "datum", "altitude"} & row.keys()
        if coordinate_keys and not {"latitude", "longitude"} <= row.keys():
            _fail()
        if "latitude" in row and _coordinate(row["latitude"], "latitude") != row["latitude"]:
            _fail()
        if "longitude" in row and _coordinate(row["longitude"], "longitude") != row["longitude"]:
            _fail()
        if "datum" in row and row["datum"] not in _DATUMS:
            _fail()
        if "altitude" in row and (
            type(row["altitude"]) is not int or not -(2**31) <= row["altitude"] <= 2**31 - 1
        ):
            _fail()
        if "elin" in row and (not isinstance(row["elin"], str) or not _ELIN.fullmatch(row["elin"])):
            _fail()
        if not coordinate_keys and "elin" not in row:
            _fail()


def lines(cfg: dict):
    """Yield native VyOS statements in a stable order."""
    validate(cfg)
    for address in cfg.get("vyos-lldp-management-address", []):
        yield f"set service lldp management-address {address}"
    if cfg.get("vyos-lldp-snmp") is True:
        yield "set service lldp snmp"
    for row in sorted(cfg.get("vyos-lldp-location", []), key=lambda item: item["name"]):
        base = f"set service lldp interface {row['name']} location"
        if "latitude" in row:
            for key in ("latitude", "longitude", "datum", "altitude"):
                if key in row:
                    yield f"{base} coordinate-based {key} {row[key]}"
        if "elin" in row:
            yield f"{base} elin {row['elin']}"
