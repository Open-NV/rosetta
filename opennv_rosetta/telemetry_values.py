"""Shared syntax and value checks for the telemetry projections."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError

_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,31}")
_PATH = re.compile(
    r"(?:/[A-Za-z0-9_./:*\[\]=-]{1,250}|[A-Za-z][A-Za-z0-9_-]{0,63}:[A-Za-z0-9_./:*\[\]=-]{1,250})"
)


def _fail():
    raise ConfigError("Invalid or unsupported telemetry configuration")


def _uint(value, low, high):
    if not isinstance(value, str) or not re.fullmatch(r"0|[1-9][0-9]{0,9}", value):
        _fail()
    parsed = int(value)
    if not low <= parsed <= high:
        _fail()
    return parsed


def _addr(value):
    if not isinstance(value, str) or "%" in value:
        _fail()
    try:
        parsed = ipaddress.ip_address(value)
    except ValueError:
        _fail()
    if parsed.version != 4 or parsed.is_multicast or parsed.is_unspecified:
        _fail()
    return str(parsed)


def _name(value):
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        _fail()
    return value


def _path(value):
    if not isinstance(value, str) or not _PATH.fullmatch(value) or ".." in value.split("/"):
        _fail()
    return value


def _put(row, key, value):
    if key in row:
        _fail()
    row[key] = value


def _find(rows, key, value):
    row = next((entry for entry in rows if entry[key] == value), None)
    if row is None:
        row = {key: value}
        rows.append(row)
    return row


def _new(rows, key, value):
    if any(entry[key] == value for entry in rows):
        _fail()
    row = {key: value}
    rows.append(row)
    return row
