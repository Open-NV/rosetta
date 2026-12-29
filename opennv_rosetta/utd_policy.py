"""Offline IOS XE UTD threat-inspection policy projections.

Autonomous engine mode and IOS XE SD-WAN unified-policy mode intentionally
have separate model shapes and syntax. Neither projection enables inspection
on interfaces, installs an inspection image, downloads signatures, or runs
operational actions.
"""

from __future__ import annotations

import re

from .model import ConfigError

AUTONOMOUS = "iosxe"
MANAGED = "iosxe_sdwan"
PROFILES = {AUTONOMOUS, MANAGED}
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_AUTONOMOUS_ROOT = "utd engine standard"
_MANAGED_ROOT = "utd engine standard unified-policy"


def _fail(message="Invalid IOS XE UTD threat-inspection policy"):
    raise ConfigError(message)


def _name(value):
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        _fail("Invalid UTD threat-inspection profile or policy name")
    return value


_MODES = ("detection", "protection")
_POLICIES = ("balanced", "connectivity", "security")


def validate(data):
    if not isinstance(data, dict):
        _fail()
    if data.get("profile") == AUTONOMOUS:
        inspection = data.get("threat-inspection")
        if (
            set(data) != {"profile", "threat-inspection"}
            or not isinstance(inspection, dict)
            or set(inspection) != {"mode", "policy"}
            or inspection["mode"] not in _MODES
            or inspection["policy"] not in _POLICIES
        ):
            _fail("Autonomous UTD requires an explicit detection mode and policy")
        return data
    if (
        data.get("profile") != MANAGED
        or len(data) < 2
        or set(data) - {"profile", "inspection-profile", "unified-policy"}
    ):
        _fail()
    for collection, key in (("inspection-profile", "name"), ("unified-policy", "policy-name")):
        if collection not in data:
            continue
        rows = data[collection]
        if not isinstance(rows, list) or not rows:
            _fail()
        seen = set()
        for row in rows:
            if not isinstance(row, dict) or key not in row:
                _fail()
            name = _name(row[key])
            if name in seen:
                _fail("Duplicate managed UTD profile or policy")
            seen.add(name)
            if collection == "unified-policy":
                if set(row) != {key, "threat-inspection-profile"}:
                    _fail("Managed UTD policy requires a profile reference")
                _name(row["threat-inspection-profile"])
            elif row != {"name": name} and row != {
                "name": name,
                "mode": "protection",
                "policy": "security",
            }:
                _fail("Unsupported managed UTD profile settings")
    return data


class Projection:
    def __init__(self, platform):
        if platform not in PROFILES:
            _fail()
        self.platform = platform
        self.root = _AUTONOMOUS_ROOT if platform == AUTONOMOUS else _MANAGED_ROOT
        self.seen = False
        self.inspection = None
        self.profiles = {}
        self.policies = {}

    def consume(self, stmt):
        line, parents = stmt.command, stmt.parents
        if not parents:
            if line == self.root:
                if self.seen:
                    _fail("Duplicate UTD engine configuration")
                self.seen = True
                return True
            if line.startswith(("no utd engine standard", _AUTONOMOUS_ROOT)):
                _fail("UTD engine mode does not match this profile")
            return False
        if parents[0] != self.root:
            return False
        if not self.seen:
            _fail()
        if self.platform == AUTONOMOUS:
            if parents == (self.root,) and line == "threat-inspection":
                if self.inspection is not None:
                    _fail("Duplicate inspection scope")
                self.inspection = {}
                return True
            if parents == (self.root, "threat-inspection") and self.inspection is not None:
                return self._settings(self.inspection, line)
            _fail("Unsupported UTD command hierarchy")
        if len(parents) == 1:
            if match := re.fullmatch(r"threat-inspection profile (\S+)", line):
                name = _name(match[1])
                if name in self.profiles:
                    _fail("Duplicate managed inspection profile")
                self.profiles[name] = {"name": name}
                return True
            if match := re.fullmatch(r"policy (\S+)", line):
                name = _name(match[1])
                if name in self.policies:
                    _fail("Duplicate managed policy")
                self.policies[name] = {"policy-name": name}
                return True
        if len(parents) == 2:
            if match := re.fullmatch(r"threat-inspection profile (\S+)", parents[1]):
                if match[1] not in self.profiles:
                    _fail()
                return self._settings(self.profiles[match[1]], line)
            if match := re.fullmatch(r"policy (\S+)", parents[1]):
                entry = self.policies.get(match[1])
                binding = re.fullmatch(r"threat-inspection profile (\S+)", line)
                if entry and binding and "threat-inspection-profile" not in entry:
                    entry["threat-inspection-profile"] = _name(binding[1])
                    return True
        _fail("Unsupported UTD unified-policy command")

    @staticmethod
    def _settings(row, line):
        match = re.fullmatch(r"(threat|policy) (\S+)", line)
        if not match:
            _fail()
        key = "mode" if match[1] == "threat" else "policy"
        if key in row:
            _fail("Duplicate threat-inspection setting")
        row[key] = match[2]
        return True

    def data(self):
        if not self.seen:
            return None
        data = {"profile": self.platform}
        if self.platform == AUTONOMOUS:
            data["threat-inspection"] = self.inspection
        if self.profiles:
            data["inspection-profile"] = list(self.profiles.values())
        if self.policies:
            data["unified-policy"] = list(self.policies.values())
        return validate(data)


def render(profile, data):
    validate(data)
    if data["profile"] != profile:
        _fail("UTD management mode mismatch")
    if profile == AUTONOMOUS:
        inspection = data["threat-inspection"]
        return (
            "utd engine standard\n threat-inspection\n"
            f"  threat {inspection['mode']}\n  policy {inspection['policy']}\n"
        )
    lines = [_MANAGED_ROOT]
    for definition in data.get("inspection-profile", []):
        lines.append(" threat-inspection profile " + definition["name"])
        if "mode" in definition:
            lines.extend(("  threat protection", "  policy security"))
    for binding in data.get("unified-policy", []):
        lines.append(" policy " + binding["policy-name"])
        lines.append("  threat-inspection profile " + binding["threat-inspection-profile"])
    return "\n".join(lines) + "\n"
