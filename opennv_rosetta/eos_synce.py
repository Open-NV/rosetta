"""Bounded EOS synchronous Ethernet configuration projection."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"eos"}
_INTERFACE = re.compile(r"Ethernet[1-9][0-9]*(?:/[1-9][0-9]*){0,2}")
_HEADER = re.compile(r"interface (\S+)", re.IGNORECASE)


def _require(ok: bool, message: str = "Invalid or unsupported EOS SyncE configuration") -> None:
    if not ok:
        raise ConfigError(message)


def _interface(value: object) -> str:
    _require(
        isinstance(value, str) and _INTERFACE.fullmatch(value) is not None,
        "Expected a canonical physical EOS Ethernet interface",
    )
    return value


class Projection:
    def __init__(self, platform: str):
        _require(
            isinstance(platform, str) and platform in PROFILES,
            "EOS SyncE supports only the EOS profile",
        )
        self.platform = platform
        self.global_mode_seen = False
        self.network_option: int | None = None
        self.interfaces: dict[str, dict] = {}

    def consume(self, statement) -> bool:
        line, parents = statement.command, statement.parents

        if not parents:
            if line == "sync-e":
                _require(not self.global_mode_seen, "Duplicate EOS SyncE global mode")
                self.global_mode_seen = True
                return True
            if line.startswith(("sync-e ", "no sync-e", "default sync-e")):
                raise ConfigError("Malformed or unsupported global EOS SyncE command")
            return False

        if parents == ("sync-e",):
            match = re.fullmatch(r"network option ([12])", line)
            if match:
                _require(self.network_option is None, "Duplicate EOS SyncE network option")
                self.network_option = int(match[1])
                return True
            if line.startswith(("network option", "no network option", "default network option")):
                raise ConfigError("Malformed EOS SyncE network option")
            raise ConfigError("Unsupported command in EOS SyncE global mode")

        if len(parents) == 1 and (header := _HEADER.fullmatch(parents[0])):
            name = header[1]
            if line == "sync-e":
                name = _interface(name)
                _require(name not in self.interfaces, "Duplicate EOS SyncE interface")
                self.interfaces[name] = {"name": name}
                return True
            if line.startswith(("sync-e ", "no sync-e", "default sync-e")):
                _interface(name)
                raise ConfigError("Malformed or unsupported EOS SyncE interface command")
            return False

        if len(parents) == 2 and parents[1] == "sync-e":
            header = _HEADER.fullmatch(parents[0])
            if header:
                name = _interface(header[1])
                _require(name in self.interfaces, "EOS SyncE interface mode requires sync-e")
                match = re.fullmatch(r"priority (disabled|[1-9][0-9]{0,2})", line)
                if match:
                    _require(
                        "priority" not in self.interfaces[name], "Duplicate EOS SyncE priority"
                    )
                    priority = match[1]
                    if priority != "disabled":
                        _require(
                            1 <= int(priority) <= 255, "EOS SyncE priority must be 1 through 255"
                        )
                        priority = int(priority)
                    self.interfaces[name]["priority"] = priority
                    return True
                if line.startswith(("priority", "no priority", "default priority")):
                    raise ConfigError("Malformed EOS SyncE interface priority")
                raise ConfigError("Unsupported command in EOS SyncE interface mode")

        if "sync-e" in parents:
            raise ConfigError("Unsupported nested EOS SyncE command")
        return False

    def data(self):
        if not self.global_mode_seen and self.network_option is None and not self.interfaces:
            return None
        _require(
            self.global_mode_seen and self.network_option in (1, 2),
            "EOS SyncE requires a global network option",
        )
        _require(bool(self.interfaces), "EOS SyncE requires a participating Ethernet interface")
        result = {
            "profile": "eos",
            "network-option": self.network_option,
            "interface": [dict(self.interfaces[name]) for name in sorted(self.interfaces)],
        }
        validate(result)
        return result


def validate(data):
    _require(
        isinstance(data, dict) and data.get("profile") == "eos",
        "EOS SyncE settings require the EOS profile",
    )
    _require(
        set(data) == {"profile", "network-option", "interface"}, "Unsupported EOS SyncE setting"
    )
    _require(
        type(data["network-option"]) is int and data["network-option"] in (1, 2),
        "EOS SyncE network option must be 1 or 2",
    )
    rows = data["interface"]
    _require(
        isinstance(rows, list) and rows, "EOS SyncE requires a participating Ethernet interface"
    )
    seen = set()
    for row in rows:
        _require(
            isinstance(row, dict) and set(row) <= {"name", "priority"} and "name" in row,
            "Invalid EOS SyncE interface",
        )
        name = _interface(row["name"])
        _require(name not in seen, "Duplicate EOS SyncE interface")
        seen.add(name)
        if "priority" in row:
            priority = row["priority"]
            _require(
                priority == "disabled" or (type(priority) is int and 1 <= priority <= 255),
                "Invalid EOS SyncE interface priority",
            )


def render_definitions(profile: str, data: dict) -> str:
    validate(data)
    _require(profile == "eos", "EOS SyncE cannot change profiles")
    return f"sync-e\n network option {data['network-option']}\nexit\n"


def interface_commands(profile, data):
    ports = {}
    for row in sorted(data["interface"], key=lambda item: item["name"]):
        commands = ["sync-e"]
        if "priority" in row:
            commands.append(f" priority {row['priority']}")
        ports[row["name"]] = commands
    return ports


def render(profile, data):
    lines = render_definitions(profile, data).splitlines()
    for name, commands in interface_commands(profile, data).items():
        lines.append("interface " + name)
        lines.extend(" " + command for command in commands)
    return "\n".join(lines) + "\n"
