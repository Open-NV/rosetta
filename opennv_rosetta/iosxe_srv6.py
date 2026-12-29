"""Global IOS XE SRv6 locator configuration."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError
from .native import inspect

PROFILE = "iosxe"
PROFILES = {PROFILE}
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,62}")


def _fail() -> None:
    raise ConfigError("Invalid or unsupported IOS XE SRv6 locator configuration")


def _name(value: object) -> str:
    if not isinstance(value, str) or NAME.fullmatch(value) is None:
        _fail()
    return value


def _prefix(value: object) -> str:
    if not isinstance(value, str):
        _fail()
    try:
        network = ipaddress.IPv6Network(value, strict=True)
    except ValueError:
        _fail()
    if (
        str(network) != value
        or network.prefixlen != 48
        or network.network_address.is_multicast
        or "%" in value
    ):
        _fail()
    return value


def validate(data: object) -> dict:
    if not isinstance(data, dict) or data.get("profile") != PROFILE:
        _fail()
    if set(data) != {"profile", "locator"}:
        _fail()
    rows = data["locator"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= 10:
        _fail()
    names = set()
    prefixes = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"name", "format", "prefix"}:
            _fail()
        name = _name(row["name"])
        if name in names or row["format"] != "usid-f3216":
            _fail()
        names.add(name)
        prefix = _prefix(row["prefix"])
        if prefix in prefixes:
            _fail()
        prefixes.add(prefix)
    return data


class Projection:
    def __init__(self, profile):
        if profile != PROFILE:
            _fail()
        self.enabled = False
        self.has_locators = False
        self.rows = []

    def consume(self, stmt):
        command, parents = stmt.command, stmt.parents
        if command == "segment-routing srv6":
            if parents or self.enabled:
                _fail()
            self.enabled = True
            return True
        if not parents or parents[0] != "segment-routing srv6":
            return False
        if not self.enabled:
            _fail()
        if parents == ("segment-routing srv6",) and command == "locators":
            if self.has_locators:
                _fail()
            self.has_locators = True
        elif parents == ("segment-routing srv6", "locators"):
            match = re.fullmatch(r"locator (\S+)", command)
            if not self.has_locators or not match:
                _fail()
            self.rows.append({"name": _name(match[1])})
        elif self.rows and parents == (
            "segment-routing srv6",
            "locators",
            "locator " + self.rows[-1]["name"],
        ):
            current = self.rows[-1]
            if command == "format usid-f3216" and "format" not in current:
                current["format"] = "usid-f3216"
            elif command.startswith("prefix ") and "prefix" not in current and "format" in current:
                current["prefix"] = _prefix(command[7:])
            else:
                _fail()
        else:
            _fail()
        return True

    def data(self):
        if not self.enabled:
            return None
        return validate({"profile": PROFILE, "locator": self.rows})


def parse(profile: str, text: str) -> dict:
    projection = Projection(profile)
    for stmt in inspect(profile, text).statements:
        if not projection.consume(stmt):
            _fail()
    data = projection.data()
    if data is None:
        _fail()
    return data


def render(profile: str, data: dict) -> str:
    validate(data)
    if profile != PROFILE:
        _fail()
    lines = ["segment-routing srv6", " locators"]
    for row in data["locator"]:
        lines.extend(
            [
                f"  locator {row['name']}",
                f"   format {row['format']}",
                f"   prefix {row['prefix']}",
            ]
        )
    return "\n".join(lines) + "\n"
