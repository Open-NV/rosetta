"""Strict optional Ethernet breakout and lane-selection projection."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"iosxe", "eos"}
_CISCO = re.compile(r"hw-module breakout module (1) port ([1-4](?:-[1-4])?) switch ([1-8])\Z")
_EOS = re.compile(r"hardware port-group (1) select (Et15/1-4|Et17-20)\Z")
_CISCO_HEAD = "hw-module breakout module"
_EOS_HEAD = "hardware port-group"


def _fail():
    raise ConfigError("Invalid or unsupported Ethernet breakout configuration")


def _ports(port_range: str) -> set[int]:
    if re.fullmatch(r"[1-4]", port_range):
        return {int(port_range)}
    if re.fullmatch(r"[1-4]-[1-4]", port_range):
        start, end = map(int, port_range.split("-"))
        if start < end:
            return set(range(start, end + 1))
    _fail()


class Projection:
    """Consume only documented global IOS XE or EOS breakout statements."""

    def __init__(self, profile: str):
        if not isinstance(profile, str) or profile not in PROFILES:
            _fail()
        self.profile = profile
        self.entries: list[dict] = []

    def consume(self, statement) -> bool:
        if statement.parents:
            return False
        command = statement.command
        if not isinstance(command, str) or any(ord(char) < 32 for char in command):
            _fail()
        if self.profile == "iosxe" and command.startswith(_CISCO_HEAD):
            match = _CISCO.fullmatch(command)
            if not match:
                _fail()
            item = {
                "module": int(match[1]),
                "port-range": match[2],
                "switch": int(match[3]),
            }
            candidate = {"profile": self.profile, "module-breakout": [*self.entries, item]}
            validate(candidate)
            self.entries.append(item)
            return True
        if self.profile == "eos" and command.startswith(_EOS_HEAD):
            match = _EOS.fullmatch(command)
            if not match:
                _fail()
            item = {"group": int(match[1]), "mode": match[2]}
            candidate = {"profile": self.profile, "port-group": [*self.entries, item]}
            validate(candidate)
            self.entries.append(item)
            return True
        return False

    def data(self) -> dict | None:
        if not self.entries:
            return None
        key = "module-breakout" if self.profile == "iosxe" else "port-group"
        result = {"profile": self.profile, key: list(self.entries)}
        return validate(result)


def validate(data: dict) -> dict:
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("profile"), str)
        or data["profile"] not in PROFILES
    ):
        _fail()
    profile = data["profile"]
    key = "module-breakout" if profile == "iosxe" else "port-group"
    if set(data) != {"profile", key} or not isinstance(data[key], list) or not data[key]:
        _fail()
    entries = data[key]
    if profile == "iosxe":
        occupied: dict[tuple[int, int], set[int]] = {}
        for item in entries:
            if (
                not isinstance(item, dict)
                or set(item) != {"module", "port-range", "switch"}
                or type(item["module"]) is not int
                or item["module"] != 1
                or type(item["switch"]) is not int
                or not 1 <= item["switch"] <= 8
                or not isinstance(item["port-range"], str)
            ):
                _fail()
            ports = _ports(item["port-range"])
            key_tuple = (item["switch"], item["module"])
            previous = occupied.setdefault(key_tuple, set())
            if previous & ports:
                _fail()
            previous.update(ports)
    else:
        groups: set[int] = set()
        for item in entries:
            if (
                not isinstance(item, dict)
                or set(item) != {"group", "mode"}
                or type(item["group"]) is not int
                or item["group"] != 1
                or item["group"] in groups
                or not isinstance(item["mode"], str)
                or item["mode"] not in {"Et15/1-4", "Et17-20"}
            ):
                _fail()
            groups.add(item["group"])
    return data


def render(profile: str, data: dict) -> str:
    validate(data)
    if data["profile"] != profile:
        _fail()
    if profile == "iosxe":
        lines = [
            f"hw-module breakout module {item['module']} port {item['port-range']} switch {item['switch']}"
            for item in data["module-breakout"]
        ]
    elif profile == "eos":
        lines = [
            f"hardware port-group {item['group']} select {item['mode']}"
            for item in data["port-group"]
        ]
    else:
        _fail()
    return "\n".join(lines) + "\n"
