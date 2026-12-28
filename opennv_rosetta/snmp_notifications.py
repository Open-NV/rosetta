"""Strict profile-specific SNMP notification-generation configuration."""

from __future__ import annotations

from .model import ConfigError

PROFILES = {"ios", "iosxe", "nxos", "iosxr", "eos"}
_EVENT_ORDER = {
    "envmon": ("fan", "shutdown", "status", "supply", "temperature"),
    "entity": (
        "entity_fan_status_change",
        "entity_mib_change",
        "entity_module_inserted",
        "entity_module_removed",
        "entity_module_status_change",
        "entity_power_out_change",
        "entity_power_status_change",
        "entity_unrecognised_module",
    ),
}
_PREFIXES = {
    "ios": "snmp-server enable traps ",
    "iosxe": "snmp-server enable traps ",
    "nxos": "snmp-server enable traps ",
    "eos": "snmp-server enable traps ",
    "iosxr": "snmp-server traps ",
}


def _fail():
    raise ConfigError("Invalid or unsupported SNMP notification configuration")


def _allowed_families(profile):
    if profile in {"ios", "iosxe"}:
        return {"envmon", "entity"}
    if profile in {"nxos", "eos"}:
        return {"entity"}
    return {"entity", "sensor"}


def _allowed_events(profile, family):
    if family == "envmon" and profile in {"ios", "iosxe"}:
        return set(_EVENT_ORDER["envmon"])
    if family == "entity" and profile == "nxos":
        return set(_EVENT_ORDER["entity"])
    return set()


def validate(data):
    if (
        not isinstance(data, dict)
        or set(data) != {"profile", "notification-group"}
        or not isinstance(data.get("profile"), str)
        or data["profile"] not in PROFILES
        or not isinstance(data.get("notification-group"), list)
        or not data["notification-group"]
    ):
        _fail()
    profile = data["profile"]
    seen = set()
    for row in data["notification-group"]:
        if (
            not isinstance(row, dict)
            or set(row) - {"family", "scope", "event"}
            or not {"family", "scope"} <= row.keys()
        ):
            _fail()
        family, scope = row["family"], row["scope"]
        if (
            not isinstance(family, str)
            or family not in _allowed_families(profile)
            or family in seen
        ):
            _fail()
        seen.add(family)
        events = row.get("event", [])
        allowed = _allowed_events(profile, family)
        if scope == "all":
            if "event" in row:
                _fail()
        elif scope == "selected":
            if (
                not allowed
                or not isinstance(events, list)
                or not events
                or any(not isinstance(event, str) or event not in allowed for event in events)
                or len(events) != len(set(events))
            ):
                _fail()
        else:
            _fail()


class Projection:
    def __init__(self, profile):
        if not isinstance(profile, str) or profile not in PROFILES:
            _fail()
        self.profile = profile
        self.groups = {}

    def consume(self, statement):
        if statement.parents:
            return False
        line = statement.command
        prefix = _PREFIXES[self.profile]
        if not isinstance(line, str):
            _fail()
        if line.startswith(
            (
                "no snmp-server enable traps",
                "no snmp-server traps",
                "default snmp-server enable traps",
            )
        ):
            _fail()
        if not line.startswith(prefix):
            if line.startswith(("snmp-server enable traps", "snmp-server traps")):
                _fail()
            return False
        words = line[len(prefix) :].split()
        if not words:
            _fail()
        family, *events = words
        if family not in _allowed_families(self.profile):
            _fail()
        allowed = _allowed_events(self.profile, family)
        if events and (not allowed or any(event not in allowed for event in events)):
            _fail()
        existing = self.groups.get(family)
        if existing is None:
            self.groups[family] = (
                {"family": family, "scope": "selected", "event": []}
                if events
                else {
                    "family": family,
                    "scope": "all",
                }
            )
            existing = self.groups[family]
        elif not events or existing["scope"] != "selected":
            _fail()
        if events:
            values = existing["event"]
            if any(event in values for event in events):
                _fail()
            values.extend(events)
        validate({"profile": self.profile, "notification-group": list(self.groups.values())})
        return True

    def data(self):
        if not self.groups:
            return None
        result = {"profile": self.profile, "notification-group": list(self.groups.values())}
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
    lines = []
    for row in data["notification-group"]:
        family = row["family"]
        prefix = _PREFIXES[profile]
        if row["scope"] == "all":
            lines.append(prefix + family)
        else:
            events = row["event"]
            lines.append(prefix + family + " " + " ".join(events))
    return "\n".join(lines) + "\n"
