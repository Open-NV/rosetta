"""Profile-specific SNMP view configuration with conservative subtree syntax."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"ios", "iosxe", "iosxe_sdwan", "eos"}
_CISCO_PROFILES = {"ios", "iosxe", "iosxe_sdwan"}
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,31}\Z")
_SYMBOL = re.compile(r"[A-Za-z][A-Za-z0-9_-]*\Z")
_ARC = re.compile(r"(?:0|[1-9][0-9]*)\Z")
_MAX_ARC = 4294967295


def _fail():
    raise ConfigError("Invalid or unsupported SNMP view configuration")


def _validate_subtree(subtree, profile):
    if not isinstance(subtree, str) or not subtree or len(subtree) > 255:
        _fail()
    parts = subtree.split(".")
    if any(not part for part in parts):
        _fail()
    if _ARC.fullmatch(parts[0]):
        if len(parts) < 2 or not _ARC.fullmatch(parts[1]):
            _fail()
        if int(parts[0]) > 2 or (int(parts[0]) < 2 and int(parts[1]) > 39):
            _fail()
        for part in parts:
            if part == "*":
                if profile not in _CISCO_PROFILES:
                    _fail()
            elif not _ARC.fullmatch(part) or int(part) > _MAX_ARC:
                _fail()
        return
    if not _SYMBOL.fullmatch(parts[0]):
        _fail()
    for part in parts[1:]:
        if part == "*":
            if profile not in _CISCO_PROFILES:
                _fail()
        elif not _SYMBOL.fullmatch(part) and not _ARC.fullmatch(part):
            _fail()
        elif _ARC.fullmatch(part) and int(part) > _MAX_ARC:
            _fail()


def _validate_row(row, profile):
    if not isinstance(row, dict) or set(row) != {"name", "subtree", "action"}:
        _fail()
    name, subtree, action = row["name"], row["subtree"], row["action"]
    if not isinstance(name, str) or not _NAME.fullmatch(name):
        _fail()
    allowed = {"include"} if profile == "iosxe_sdwan" else {"include", "exclude"}
    if not isinstance(action, str) or action not in allowed:
        _fail()
    _validate_subtree(subtree, profile)


def validate(data):
    if (
        not isinstance(data, dict)
        or set(data) != {"profile", "view-rule"}
        or not isinstance(data.get("profile"), str)
        or data["profile"] not in PROFILES
        or not isinstance(data.get("view-rule"), list)
        or not data["view-rule"]
        or len(data["view-rule"]) > 256
    ):
        _fail()
    profile = data["profile"]
    seen = set()
    for row in data["view-rule"]:
        _validate_row(row, profile)
        name, subtree = row["name"], row["subtree"]
        key = (name.casefold(), subtree.casefold())
        if key in seen:
            _fail()
        seen.add(key)


class Projection:
    def __init__(self, profile):
        if not isinstance(profile, str) or profile not in PROFILES:
            _fail()
        self.profile = profile
        self.rules = []
        self.keys = set()

    def consume(self, statement):
        if statement.parents:
            return False
        line = statement.command
        if not isinstance(line, str):
            _fail()
        if line.startswith(("no snmp-server view", "default snmp-server view")):
            _fail()
        if not line.startswith("snmp-server view"):
            return False
        words = line.split()
        if len(words) != 5 or words[:2] != ["snmp-server", "view"]:
            _fail()
        _, _, name, subtree, action = words
        if self.profile == "eos":
            # cEOSarm 4.35.8M expands the short manual examples in running-config.
            action_map = {
                "include": "include",
                "exclude": "exclude",
                "included": "include",
                "excluded": "exclude",
            }
        elif self.profile == "iosxe_sdwan":
            action_map = {"included": "include"}
        else:
            action_map = {"included": "include", "excluded": "exclude"}
        if action not in action_map:
            _fail()
        row = {"name": name, "subtree": subtree, "action": action_map[action]}
        _validate_row(row, self.profile)
        key = (name.casefold(), subtree.casefold())
        if key in self.keys:
            _fail()
        if len(self.rules) >= 256:
            _fail()
        self.keys.add(key)
        self.rules.append(row)
        return True

    def data(self):
        if not self.rules:
            return None
        result = {"profile": self.profile, "view-rule": list(self.rules)}
        validate(result)
        return result


def render(profile, data):
    if (
        not isinstance(profile, str)
        or profile not in PROFILES
        or not isinstance(data, dict)
        or data.get("profile") != profile
    ):
        _fail()
    validate(data)
    action_map = {"include": "included", "exclude": "excluded"}
    return "".join(
        f"snmp-server view {row['name']} {row['subtree']} {action_map[row['action']]}\n"
        for row in data["view-rule"]
    )
