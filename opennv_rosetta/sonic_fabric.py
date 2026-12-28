"""Typed subset for community SONiC SAG and EVPN multihoming global rows."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping

from .model import ConfigError
from .native import Statement

PROFILES = {"sonic"}
_MAC = re.compile(r"(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}")
_FIELDS = {
    "startup_delay": (0, 3600),
    "mac_holdtime": (0, 86400),
    "neigh_holdtime": (0, 86400),
}


def _fail():
    raise ConfigError("Invalid SONiC fabric configuration")


def _mac(value):
    if not isinstance(value, str) or not _MAC.fullmatch(value):
        _fail()
    raw = bytes.fromhex(value.replace(":", ""))
    if raw[0] & 1 or not any(raw):
        _fail()
    return value.lower()


def _uint(value, low, high):
    if type(value) is int:
        number = value
    elif isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]{0,4}", value):
        number = int(value)
    else:
        _fail()
    if not low <= number <= high:
        _fail()
    return number


class Projection:
    """Consume only the exact SAG and EVPN_MH_GLOBAL CONFIG_DB singleton rows."""

    def __init__(self, profile: str):
        if profile != "sonic":
            _fail()
        self.config = {"profile": profile}

    def consume(self, statement: Statement) -> bool:
        if not isinstance(statement, Statement) or not statement.parents:
            return False
        table = statement.parents[0]
        key = statement.command
        fields = statement.fields
        if table == "SAG":
            if key != "GLOBAL" or not isinstance(fields, Mapping) or set(fields) != {"gateway_mac"}:
                _fail()
            sag = self.config.setdefault("sag", {})
            if sag:
                _fail()
            sag["gateway-mac"] = _mac(fields["gateway_mac"])
            return True
        if table == "EVPN_MH_GLOBAL":
            if key != "default" or not isinstance(fields, Mapping) or set(fields) - set(_FIELDS):
                _fail()
            if not fields:
                _fail()
            current = self.config.setdefault("evpn-mh", {})
            if current:
                _fail()
            for native, (low, high) in _FIELDS.items():
                if native in fields:
                    current[native.replace("_", "-")] = _uint(fields[native], low, high)
            return True
        return False

    def data(self):
        if len(self.config) == 1:
            return None
        validate(self.config)
        return self.config


def validate(data):
    if (
        not isinstance(data, dict)
        or data.get("profile") != "sonic"
        or set(data) - {"profile", "sag", "evpn-mh"}
        or not (set(data) & {"sag", "evpn-mh"})
    ):
        _fail()
    if "sag" in data:
        sag = data["sag"]
        if (
            not isinstance(sag, dict)
            or set(sag) != {"gateway-mac"}
            or _mac(sag["gateway-mac"]) != sag["gateway-mac"]
        ):
            _fail()
    if "evpn-mh" in data:
        timers = data["evpn-mh"]
        if (
            not isinstance(timers, dict)
            or not timers
            or set(timers) - {name.replace("_", "-") for name in _FIELDS}
        ):
            _fail()
        for field, (low, high) in _FIELDS.items():
            name = field.replace("_", "-")
            if name in timers and (
                type(timers[name]) is not int or not low <= timers[name] <= high
            ):
                _fail()
    return data


def config_db(data):
    validate(data)
    result = {}
    if "sag" in data:
        result["SAG"] = {"GLOBAL": {"gateway_mac": data["sag"]["gateway-mac"]}}
    if "evpn-mh" in data:
        result["EVPN_MH_GLOBAL"] = {
            "default": {
                field: str(data["evpn-mh"][field.replace("_", "-")])
                for field in _FIELDS
                if field.replace("_", "-") in data["evpn-mh"]
            }
        }
    return result


def render(profile, data):
    if profile != "sonic":
        _fail()
    validate(data)
    return json.dumps(config_db(data), indent=2, sort_keys=True) + "\n"
