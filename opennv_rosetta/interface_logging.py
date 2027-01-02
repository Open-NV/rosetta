"""Preserve independent interface syslog events and SNMP link notifications."""

from __future__ import annotations

import re

from . import xr_interfaces
from .model import ConfigError
from .native import inspect

PROFILES = {"ios", "iosxe", "iosxe_sdwan", "eos", "nxos", "iosxr"}
_ETHERNET = re.compile(
    r"(?i)(?:(?:FastEthernet|GigabitEthernet|TenGigabitEthernet|TwentyFiveGigE|FortyGigabitEthernet|HundredGigE|Ethernet|Fa|Gi|Te|Eth)"
    r"[0-9]+(?:/[0-9]+){0,3})"
)
_XR_LOGICAL = re.compile(
    r"(?i)(?:Bundle-Ether[1-9][0-9]*(?:\.[0-9]+)?|(?:GigabitEthernet|TenGigE|HundredGigE)[0-9]+(?:/[0-9]+){3}\.[0-9]+)"
)
_XR_SNMP = re.compile(
    rf"(?:{xr_interfaces.ETHERNET}|{xr_interfaces.BUNDLE})(?:{xr_interfaces.SUBINTERFACE})?"
)
_XR_HEADER = "snmp-server interface "
_GLOBAL_MODES = {
    "iosxe_sdwan": set(),
    "iosxr": set(),
    "ios": {"default", "boot"},
    "iosxe": {"default", "boot"},
    "nxos": {"enable", "default"},
    "eos": {"global"},
}


def _fail(message: str = "Unsupported interface link-status logging") -> None:
    raise ConfigError(message)


def _interface(value: object, profile: str = "") -> str:
    pattern = _XR_LOGICAL if profile == "iosxr" else _ETHERNET
    if not isinstance(value, str) or not pattern.fullmatch(value):
        _fail("Expected a supported Ethernet interface name")
    return value


def _xr_port(value: object) -> str:
    if not isinstance(value, str):
        _fail("Expected an IOS XR Ethernet port or bundle")
    name = xr_interfaces.normalize_name(value)
    if not _XR_SNMP.fullmatch(name):
        _fail("Expected an IOS XR Ethernet port or bundle")
    return name


def _setting(rows: dict, key: str, value: str) -> dict:
    return rows.setdefault(value, {key: value})


class Projection:
    """Collect only documented interface or global link-status settings."""

    def __init__(self, profile: str):
        if not isinstance(profile, str) or profile not in PROFILES:
            _fail("Unsupported interface logging profile")
        self.profile = profile
        self.settings = {"global-event": {}, "interface": {}}
        self.xr_headers = {}

    def consume(self, statement) -> bool:
        if not hasattr(statement, "command") or not hasattr(statement, "parents"):
            return False
        command = statement.command
        parents = statement.parents

        trap = re.fullmatch(r"(no |default )?snmp trap (link-status|link-change)", command)
        if trap:
            if self.profile == "iosxr" or (
                self.profile != "eos" and (trap[2] != "link-status" or trap[1] == "default ")
            ):
                _fail("Unsupported SNMP link notification syntax for this profile")
            if len(parents) != 1 or not parents[0].startswith("interface "):
                _fail("SNMP link notification requires an Ethernet interface")
            name = _interface(parents[0].removeprefix("interface "))
            row = _setting(self.settings["interface"], "name", name)
            if "snmp-link-status" in row:
                _fail("Duplicate or conflicting SNMP link notification")
            row["snmp-link-status"] = {None: "enabled", "no ": "disabled", "default ": "default"}[
                trap[1]
            ]
            if self.profile == "eos" and trap[2] == "link-status":
                row["eos-trap-keyword"] = "link-status"
            return True
        if re.match(r"(?:(?:no|default) )?snmp trap link", command):
            _fail("Invalid SNMP link notification command")

        if self.profile == "iosxr":
            if not parents and command.startswith(_XR_HEADER):
                name = _xr_port(command.removeprefix(_XR_HEADER))
                if name in self.xr_headers:
                    _fail("Duplicate IOS XR SNMP interface section")
                self.xr_headers[name] = command
                return True
            notification = re.fullmatch(r"(no )?notification linkupdown disable", command)
            if notification:
                if len(parents) != 1 or not parents[0].startswith(_XR_HEADER):
                    _fail("Expected an IOS XR SNMP interface section")
                name = _xr_port(parents[0].removeprefix(_XR_HEADER))
                row = _setting(self.settings["interface"], "name", name)
                if self.xr_headers.get(name) != parents[0] or "snmp-link-status" in row:
                    _fail("Duplicate or misplaced IOS XR link notification")
                row["snmp-link-status"] = "default" if notification[1] else "disabled"
                return True
            if parents and parents[0].startswith(_XR_HEADER):
                _fail("Invalid IOS XR SNMP interface setting")
            event = re.fullmatch(r"(no )?logging events link-status", command)
            if event and len(parents) == 1 and parents[0].startswith("interface "):
                name = _interface(_xr_port(parents[0].removeprefix("interface ")), self.profile)
                row = _setting(self.settings["interface"], "name", name)
                if "link-status" in row:
                    _fail("Duplicate interface logging setting")
                row["link-status"] = "disabled" if event[1] else "enabled"
                return True
            return False

        if command.startswith(
            ("logging event port link-status", "no logging event port link-status")
        ):
            if self.profile != "nxos":
                _fail("NX-OS port logging syntax requires the NX-OS profile")

        if self.profile in {"ios", "iosxe", "iosxe_sdwan"}:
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
            if match and not parents and self.profile != "iosxe_sdwan":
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
        if any(
            "snmp-link-status" not in self.settings["interface"].get(name, {})
            for name in self.xr_headers
        ):
            _fail("Empty IOS XR SNMP interface section")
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
        settings = {"link-status", "snmp-link-status"}
        if (
            not isinstance(row, dict)
            or not settings.intersection(row)
            or set(row) - settings - {"name", "eos-trap-keyword"}
        ):
            _fail("Invalid interface link-status setting")
        if profile == "iosxr" and "snmp-link-status" in row:
            name = _xr_port(row.get("name"))
            if name != row["name"]:
                _fail("Expected a canonical IOS XR SNMP interface name")
            if "link-status" in row:
                _interface(name, profile)
        else:
            name = _interface(row.get("name"), profile)
        if name.casefold() in seen_interfaces:
            _fail("Duplicate interface link-status setting")
        for key in settings.intersection(row):
            states = allowed_states
            if key == "snmp-link-status":
                if profile == "iosxr":
                    states = {"default", "disabled"}
                elif profile != "eos":
                    states = {"enabled", "disabled"}
            if not isinstance(row[key], str) or row[key] not in states:
                _fail("Unsupported interface link-status setting")
        if "eos-trap-keyword" in row and (
            profile != "eos"
            or row["eos-trap-keyword"] != "link-status"
            or "snmp-link-status" not in row
        ):
            _fail("Invalid EOS SNMP keyword")
        seen_interfaces.add(name.casefold())
        checked_interfaces.append(dict(row))

    if profile == "iosxr" and any("snmp-link-status" in row for row in checked_interfaces):
        # The CLI emits every SNMP section before the ordinary interface stanzas.
        checked_interfaces.sort(key=lambda row: row["name"])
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
    if profile == "iosxr":
        for row in checked["interface"]:
            if "snmp-link-status" in row:
                prefix = "no " if row["snmp-link-status"] == "default" else ""
                lines.extend(
                    [_XR_HEADER + row["name"], f" {prefix}notification linkupdown disable", "!"]
                )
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
    return [
        row["name"]
        for row in checked["interface"]
        if checked["profile"] != "iosxr" or "link-status" in row
    ]


def interface_lines(profile: str, name: str, data: dict) -> list[str]:
    key = _xr_port(name) if profile == "iosxr" else _interface(name, profile)
    return interface_commands(profile, data).get(key, [])


def interface_commands(profile: str, data: dict) -> dict[str, list[str]]:
    """Build a shared interface index once for the whole device renderer."""
    checked = validate(data)
    if profile != checked["profile"]:
        _fail("Profile mismatch for interface logging")
    result = {}
    for row in checked["interface"]:
        commands = []
        if "link-status" in row:
            commands.append(_command(profile, row["link-status"]))
        if profile != "iosxr" and "snmp-link-status" in row:
            prefix = {"enabled": "", "disabled": "no ", "default": "default "}[
                row["snmp-link-status"]
            ]
            keyword = row.get(
                "eos-trap-keyword", "link-change" if profile == "eos" else "link-status"
            )
            commands.append(f"{prefix}snmp trap {keyword}")
        if commands:
            result[row["name"]] = commands
    return result


def _command(profile, state):
    if profile == "nxos":
        command = "logging event port link-status"
        if state == "disabled":
            command = "no " + command
        elif state == "default":
            command += " default"
    else:
        command = (
            "logging events link-status" if profile == "iosxr" else "logging event link-status"
        )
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
