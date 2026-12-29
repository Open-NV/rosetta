"""Typed link-status logging controls for IOS, IOS XE, EOS, and NX-OS."""

from __future__ import annotations

import re

from .model import ConfigError
from .native import inspect

PROFILES = {"ios", "iosxe", "eos", "nxos"}
_ETHERNET = re.compile(
    r"(?i)(?:(?:FastEthernet|GigabitEthernet|TenGigabitEthernet|Ethernet|Fa|Gi|Te|Eth)"
    r"[0-9]+(?:/[0-9]+){0,3})"
)
_GLOBAL_MODES = {
    "ios": {"default", "boot"},
    "iosxe": {"default", "boot"},
    "nxos": {"enable", "default"},
    "eos": {"global"},
}


def _fail(message: str = "Unsupported interface link-status logging") -> None:
    raise ConfigError(message)


def _interface(value: object) -> str:
    if not isinstance(value, str) or not _ETHERNET.fullmatch(value):
        _fail("Expected a supported Ethernet interface name")
    return value


def _setting(rows: dict, key: str, value: str) -> dict:
    return rows.setdefault(value, {key: value})


class Projection:
    """Collect only documented interface or global link-status settings."""

    def __init__(self, profile: str):
        if not isinstance(profile, str) or profile not in PROFILES:
            _fail("Unsupported interface logging profile")
        self.profile = profile
        self.settings = {"global-event": {}, "interface": {}}

    def consume(self, statement) -> bool:
        if not hasattr(statement, "command") or not hasattr(statement, "parents"):
            return False
        command = statement.command
        parents = statement.parents

        if command.startswith(
            ("logging event port link-status", "no logging event port link-status")
        ):
            if self.profile != "nxos":
                _fail("NX-OS port logging syntax requires the NX-OS profile")

        if self.profile in {"ios", "iosxe"}:
            match = re.fullmatch(r"(no )?logging event link-status", command)
            if match and len(parents) == 1 and parents[0].startswith("interface "):
                interface = _interface(parents[0].removeprefix("interface "))
                state = "disabled" if match[1] else "enabled"
                row = _setting(self.settings["interface"], "name", interface)
                if "link-status" in row:
                    _fail("Conflicting or duplicate interface logging setting")
                row["link-status"] = state
                return True
            match = re.fullmatch(r"(no )?logging event link-status (default|boot)", command)
            if match and not parents:
                mode = match[2]
                row = _setting(self.settings["global-event"], "mode", mode)
                if "state" in row:
                    _fail("Conflicting or duplicate global logging setting")
                row["state"] = "disabled" if match[1] else "enabled"
                return True
            if command.startswith(("logging event link-status", "no logging event link-status")):
                _fail("Invalid IOS global or interface link-status command")
            return False

        if self.profile == "eos":
            match = re.fullmatch(r"(no |default )?logging event link-status global", command)
            if match and not parents:
                row = _setting(self.settings["global-event"], "mode", "global")
                if "state" in row:
                    _fail("Conflicting or duplicate global logging setting")
                row["state"] = (
                    "default" if match[1] == "default " else ("disabled" if match[1] else "enabled")
                )
                return True
            match = re.fullmatch(r"(no |default )?logging event link-status", command)
            if match and len(parents) == 1 and parents[0].startswith("interface "):
                interface = _interface(parents[0].removeprefix("interface "))
                state = (
                    "default" if match[1] == "default " else ("disabled" if match[1] else "enabled")
                )
                row = _setting(self.settings["interface"], "name", interface)
                if "link-status" in row:
                    _fail("Conflicting or duplicate interface logging setting")
                row["link-status"] = state
                return True
            if command.startswith(
                (
                    "logging event link-status",
                    "no logging event link-status",
                    "default logging event link-status",
                )
            ):
                _fail("Invalid EOS global link-status command")
            return False

        # NX-OS distinguishes a global event setting from a port-level override.
        match = re.fullmatch(r"(no )?logging event link-status (enable|default)", command)
        if match and not parents:
            mode = match[2]
            row = _setting(self.settings["global-event"], "mode", mode)
            if "state" in row:
                _fail("Conflicting or duplicate global logging setting")
            row["state"] = "disabled" if match[1] else "enabled"
            return True
        match = re.fullmatch(r"(no )?logging event port link-status( default)?", command)
        if match and len(parents) == 1 and parents[0].startswith("interface "):
            if match[1] and match[2]:
                _fail("NX-OS port default cannot be combined with no")
            interface = _interface(parents[0].removeprefix("interface "))
            mode = "disabled" if match[1] else ("default" if match[2] else "enabled")
            row = _setting(self.settings["interface"], "name", interface)
            if "link-status" in row:
                _fail("Conflicting or duplicate interface logging setting")
            row["link-status"] = mode
            return True
        if command.startswith(
            (
                "logging event link-status",
                "no logging event link-status",
                "logging event port link-status",
                "no logging event port link-status",
                "default logging event port link-status",
            )
        ):
            _fail("Invalid NX-OS global or interface link-status command")
        return False

    def data(self) -> dict | None:
        if not self.settings["global-event"] and not self.settings["interface"]:
            return None
        return validate(
            {
                "profile": self.profile,
                **{key: list(rows.values()) for key, rows in self.settings.items()},
            }
        )


def project(profile: str, text: str) -> dict | None:
    projection = Projection(profile)
    for statement in inspect(profile, text).statements:
        projection.consume(statement)
    return projection.data()


def validate(data: object) -> dict:
    if not isinstance(data, dict) or set(data) != {"profile", "global-event", "interface"}:
        _fail("Invalid interface logging fields")
    profile = data["profile"]
    if not isinstance(profile, str) or profile not in PROFILES:
        _fail("Unsupported interface logging profile")
    global_events = data["global-event"]
    interfaces = data["interface"]
    if not isinstance(global_events, list) or not isinstance(interfaces, list):
        _fail("Expected interface logging lists")
    if not global_events and not interfaces:
        _fail("At least one global event or interface setting is required")

    checked_global = []
    seen_modes = set()
    for row in global_events:
        if not isinstance(row, dict) or set(row) != {"mode", "state"}:
            _fail("Invalid global link-status event")
        mode = row["mode"]
        if not isinstance(mode, str) or mode not in _GLOBAL_MODES[profile] or mode in seen_modes:
            _fail("Unsupported or duplicate global link-status mode")
        allowed_global_states = {"enabled", "disabled"}
        if profile == "eos":
            allowed_global_states.add("default")
        if not isinstance(row["state"], str) or row["state"] not in allowed_global_states:
            _fail("Unsupported global logging state")
        seen_modes.add(mode)
        checked_global.append({"mode": mode, "state": row["state"]})

    checked_interfaces = []
    seen_interfaces = set()
    allowed_states = {"enabled", "disabled"}
    if profile in {"nxos", "eos"}:
        allowed_states.add("default")
    for row in interfaces:
        if not isinstance(row, dict) or set(row) != {"name", "link-status"}:
            _fail("Invalid interface link-status setting")
        name = _interface(row["name"])
        state = row["link-status"]
        if (
            name.casefold() in seen_interfaces
            or not isinstance(state, str)
            or state not in allowed_states
        ):
            _fail("Unsupported or duplicate interface link-status setting")
        seen_interfaces.add(name.casefold())
        checked_interfaces.append({"name": name, "link-status": state})

    if profile == "eos" and any(row["mode"] != "global" for row in checked_global):
        _fail("Unsupported EOS global event mode")
    if profile != "eos" and any(row["state"] == "default" for row in checked_global):
        _fail("Unsupported global default logging state")
    return {"profile": profile, "global-event": checked_global, "interface": checked_interfaces}


def render_definitions(profile: str, data: dict) -> str:
    checked = validate(data)
    if profile != checked["profile"]:
        _fail("Profile mismatch for interface logging")
    lines = []
    for row in checked["global-event"]:
        mode, state = row["mode"], row["state"]
        if profile == "eos":
            prefix = "default " if state == "default" else ("no " if state == "disabled" else "")
            lines.append(prefix + "logging event link-status global")
        else:
            lines.append(
                ("" if state == "enabled" else "no ") + f"logging event link-status {mode}"
            )
    return "\n".join(lines) + ("\n" if lines else "")


def interface_names(data: dict) -> list[str]:
    checked = validate(data)
    return [row["name"] for row in checked["interface"]]


def interface_lines(profile: str, name: str, data: dict) -> list[str]:
    return interface_commands(profile, data).get(_interface(name), [])


def interface_commands(profile: str, data: dict) -> dict[str, list[str]]:
    """Build a shared interface index once for the whole device renderer."""
    checked = validate(data)
    if profile != checked["profile"]:
        _fail("Profile mismatch for interface logging")
    return {row["name"]: [_command(profile, row["link-status"])] for row in checked["interface"]}


def _command(profile, state):
    if profile == "nxos":
        command = "logging event port link-status"
        if state == "disabled":
            command = "no " + command
        elif state == "default":
            command += " default"
    else:
        command = "logging event link-status"
        if state == "disabled":
            command = "no " + command
        elif state == "default":
            command = "default " + command
    return command


def render(profile: str, data: dict) -> str:
    checked = validate(data)
    if profile != checked["profile"]:
        _fail("Profile mismatch for interface logging")
    lines = render_definitions(profile, checked).splitlines()
    for name, commands in interface_commands(profile, checked).items():
        lines.append(f"interface {name}")
        lines.extend(f" {command}" for command in commands)
        lines.append("!")
    return "\n".join(lines) + ("\n" if lines else "")
