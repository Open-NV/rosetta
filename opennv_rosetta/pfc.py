"""Strict interface-scoped Priority Flow Control configuration subset."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"eos", "nxos", "iosxr"}

_INTERFACE = {
    "eos": re.compile(r"Ethernet[1-9][0-9]*(?:/[1-9][0-9]*){0,2}", re.IGNORECASE),
    "nxos": re.compile(r"Ethernet[1-9][0-9]*(?:/[1-9][0-9]*){1,2}", re.IGNORECASE),
    "iosxr": re.compile(r"(?:FortyGigE|HundredGigE|FourHundredGigE)[0-9]+(?:/[0-9]+){3}"),
}
_HEADER = re.compile(r"interface (\S+)", re.IGNORECASE)
_EOS_MODES = {"on"}
_NXOS_MODES = {"auto", "on", "off"}
_XR_MODES = {"on"}


def _require(condition: bool) -> None:
    if not condition:
        raise ConfigError("Unsupported or conflicting PFC configuration")


def _name(profile: str, value: object) -> str:
    _require(
        isinstance(value, str)
        and profile in _INTERFACE
        and bool(_INTERFACE[profile].fullmatch(value))
    )
    return value


class Projection:
    def __init__(self, profile: str):
        self.profile = profile
        self.interfaces: dict[str, dict] = {}

    def _row(self, name: str) -> dict:
        name = _name(self.profile, name)
        return self.interfaces.setdefault(name, {"name": name})

    def consume(self, statement) -> bool:
        if self.profile not in PROFILES:
            return False
        command = statement.command
        parents = statement.parents
        if not command.startswith(("priority-flow-control", "no priority-flow-control")):
            return False
        if len(parents) != 1 or not (header := _HEADER.fullmatch(parents[0])):
            # The selected projection covers only per-physical-interface settings.
            # Global XR line-card/profile commands have separate prerequisites.
            return self._unsupported()
        name = _name(self.profile, header[1])
        row = self._row(name)

        if self.profile == "eos":
            if command == "priority-flow-control on":
                _require("mode" not in row)
                row["mode"] = "on"
                return True
            match = re.fullmatch(r"priority-flow-control priority ([0-7]) (drop|no-drop)", command)
            if match:
                priorities = row.setdefault("priority", [])
                _require(all(item["id"] != int(match[1]) for item in priorities))
                priorities.append({"id": int(match[1]), "disposition": match[2]})
                return True
            return self._unsupported()

        if self.profile == "nxos":
            match = re.fullmatch(r"priority-flow-control mode (auto|on|off)", command)
            if match:
                _require("mode" not in row)
                row["mode"] = match[1]
                return True
            return self._unsupported()

        if self.profile == "iosxr":
            if command == "priority-flow-control mode on":
                _require("mode" not in row)
                row["mode"] = "on"
                return True
            return self._unsupported()
        return False

    @staticmethod
    def _unsupported():
        raise ConfigError("Unsupported PFC command or scope")

    def data(self) -> dict | None:
        if not self.interfaces:
            return None
        result = {"profile": self.profile, "interface": list(self.interfaces.values())}
        validate(result)
        return result


def validate(data: dict) -> None:
    _require(isinstance(data, dict))
    profile = data.get("profile")
    _require(isinstance(profile, str) and profile in PROFILES)
    _require(set(data) == {"profile", "interface"})
    rows = data["interface"]
    _require(isinstance(rows, list) and bool(rows))
    seen = set()
    for row in rows:
        _require(isinstance(row, dict) and set(row) <= {"name", "mode", "priority"})
        name = _name(profile, row.get("name"))
        _require(name.lower() not in seen)
        seen.add(name.lower())
        mode = row.get("mode")
        allowed_modes = {
            "eos": _EOS_MODES,
            "nxos": _NXOS_MODES,
            "iosxr": _XR_MODES,
        }[profile]
        priorities = row.get("priority", [])
        _require(isinstance(priorities, list))
        if "mode" in row:
            _require(isinstance(mode, str) and mode in allowed_modes)
        else:
            # A priority fragment cannot tell us whether the port enables PFC.
            _require(profile == "eos" and bool(priorities))
        if profile != "eos":
            _require(not priorities and "priority" not in row)
        priority_ids = set()
        for priority in priorities:
            _require(
                isinstance(priority, dict)
                and set(priority) == {"id", "disposition"}
                and type(priority.get("id")) is int
                and 0 <= priority["id"] <= 7
                and isinstance(priority.get("disposition"), str)
                and priority["disposition"] in {"drop", "no-drop"}
            )
            _require(priority["id"] not in priority_ids)
            priority_ids.add(priority["id"])


def validate_pause_conflicts(data: dict, interface_rows: list[dict]) -> None:
    """Reject active NX-OS PFC and 802.3x pause on the same interface.

    Other platforms are left for release-specific review because this subset
    does not claim a universal PFC/pause interaction rule.
    """
    validate(data)
    _require(isinstance(interface_rows, list))
    if data["profile"] != "nxos":
        return
    active = {row["name"].lower() for row in data["interface"] if row["mode"] in {"auto", "on"}}
    for interface in interface_rows:
        if not isinstance(interface, dict):
            raise ConfigError("Invalid interface data for PFC conflict check")
        if str(interface.get("name")).lower() not in active:
            continue
        config = interface.get("config", {})
        if not isinstance(config, dict):
            raise ConfigError("Invalid interface config for PFC conflict check")
        settings = config.get("ethernet", {})
        if not isinstance(settings, dict):
            raise ConfigError("Invalid Ethernet settings for PFC conflict check")
        if any(settings.get(key) is True for key in ("send-pause", "receive-pause")):
            raise ConfigError("NX-OS PFC and link-level pause conflict on interface")


def _lines(profile, row):
    lines = []
    if profile == "eos":
        if "mode" in row:
            lines.append("priority-flow-control on")
        for priority in row.get("priority", []):
            lines.append(
                f"priority-flow-control priority {priority['id']} {priority['disposition']}"
            )
    elif profile == "nxos":
        lines.append(f"priority-flow-control mode {row['mode']}")
    else:
        lines.append("priority-flow-control mode on")
    return lines


def interface_commands(profile: str, data: dict) -> dict:
    validate(data)
    _require(profile == data["profile"])
    return {row["name"]: _lines(profile, row) for row in data["interface"]}


def interface_lines(profile: str, name: str, data: dict) -> list[str]:
    return interface_commands(profile, data).get(_name(profile, name), [])


def interface_names(data: dict) -> set[str]:
    validate(data)
    return {row["name"] for row in data["interface"]}


def render(profile: str, data: dict) -> str:
    return "".join(
        f"interface {name}\n" + "".join(f" {line}\n" for line in commands)
        for name, commands in interface_commands(profile, data).items()
    )


def render_definitions(profile, data):
    # Interface mode and priority rows are emitted in the shared port stanza.
    validate(data)
    _require(profile == data["profile"])
    return ""
