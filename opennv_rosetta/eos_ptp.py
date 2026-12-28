"""Strict, hardware-scoped EOS PTP configuration projection."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"eos"}

_INTERFACE = re.compile(r"Ethernet[1-9][0-9]*(?:/[1-9][0-9]*){0,2}")
_HEADER = re.compile(r"interface (Ethernet\S+)", re.IGNORECASE)
_MODES = {"boundary", "e2etransparent", "p2ptransparent", "gptp"}
_DELAY = {"e2e", "p2p"}


def _interface(value: object) -> str:
    if not isinstance(value, str) or not _INTERFACE.fullmatch(value):
        raise ConfigError("Invalid EOS PTP interface")
    return value


class Projection:
    def __init__(self, platform: str):
        self.platform = platform
        self.mode: str | None = None
        self.domain: int | None = None
        self.one_step = False
        self.interfaces: dict[str, dict] = {}

    def _row(self, name: str) -> dict:
        name = _interface(name)
        return self.interfaces.setdefault(name, {"name": name})

    def consume(self, stmt) -> bool:
        if self.platform != "eos":
            return False
        line = stmt.command
        if not stmt.parents:
            if (
                line.startswith("ptp ")
                or line.startswith("no ptp ")
                or line.startswith("default ptp ")
            ):
                match = re.fullmatch(
                    r"ptp mode (boundary|e2etransparent|p2ptransparent|gptp)( one-step)?", line
                )
                if match:
                    if self.mode is not None:
                        raise ConfigError("Duplicate EOS PTP mode")
                    self.mode = match[1]
                    self.one_step = bool(match[2])
                    return True
                match = re.fullmatch(r"ptp domain ([0-9]+)", line)
                if match:
                    if self.domain is not None:
                        raise ConfigError("Duplicate EOS PTP domain")
                    self.domain = int(match[1])
                    if self.domain > 255:
                        raise ConfigError("Invalid EOS PTP domain")
                    return True
                raise ConfigError("Unsupported EOS PTP global setting")
            return False
        if len(stmt.parents) == 1:
            header = _HEADER.fullmatch(stmt.parents[0])
            if header and line.startswith("ptp "):
                name = header[1]
                row = self._row(name)
                if line == "ptp enable":
                    if "enabled" in row:
                        raise ConfigError("Duplicate EOS PTP interface enablement")
                    row["enabled"] = True
                    return True
                match = re.fullmatch(r"ptp delay-mechanism (e2e|p2p)", line)
                if match:
                    if "delay-mechanism" in row:
                        raise ConfigError("Duplicate EOS PTP delay mechanism")
                    row["delay-mechanism"] = match[1]
                    return True
                raise ConfigError("Unsupported EOS PTP interface setting")
        if any(parent.startswith("interface ") for parent in stmt.parents) and line.startswith(
            "ptp "
        ):
            raise ConfigError("Unsupported nested EOS PTP setting")
        return False

    def data(self):
        if self.mode is None and self.domain is None and not self.interfaces:
            return None
        if self.mode is None or not self.interfaces:
            raise ConfigError("EOS PTP requires a clock mode and enabled Ethernet port")
        result = {"profile": "eos", "mode": self.mode, "interface": list(self.interfaces.values())}
        if self.one_step:
            result["one-step"] = True
        if self.domain is not None:
            result["domain"] = self.domain
        validate(result)
        return result


def validate(data):
    if not isinstance(data, dict) or data.get("profile") != "eos":
        raise ConfigError("EOS PTP settings require the EOS profile")
    if set(data) - {"profile", "mode", "domain", "one-step", "interface"}:
        raise ConfigError("Unsupported EOS PTP setting")
    mode = data.get("mode")
    if "one-step" in data and (data["one-step"] is not True or mode != "boundary"):
        raise ConfigError("Only a boundary clock can use one-step in this subset")
    if not isinstance(mode, str) or mode not in _MODES:
        raise ConfigError("Invalid EOS PTP mode")
    if "domain" in data and (type(data["domain"]) is not int or not 0 <= data["domain"] <= 255):
        raise ConfigError("Invalid EOS PTP domain")
    interfaces = data.get("interface")
    if not isinstance(interfaces, list) or not interfaces:
        raise ConfigError("EOS PTP requires at least one enabled physical Ethernet interface")
    seen = set()
    for row in interfaces:
        if not isinstance(row, dict) or set(row) - {"name", "enabled", "delay-mechanism"}:
            raise ConfigError("Invalid EOS PTP interface")
        name = _interface(row.get("name"))
        if name in seen:
            raise ConfigError("Duplicate EOS PTP interface")
        seen.add(name)
        if row.get("enabled") is not True:
            raise ConfigError("EOS PTP interface must be explicitly enabled")
        if "delay-mechanism" in row:
            if mode != "boundary" or row["delay-mechanism"] not in _DELAY:
                raise ConfigError("Invalid EOS PTP delay mechanism for clock mode")


def render_definitions(profile: str, data: dict) -> str:
    validate(data)
    if profile != "eos":
        raise ConfigError("EOS PTP configuration cannot change profiles")
    suffix = " one-step" if data.get("one-step") else ""
    lines = [f"ptp mode {data['mode']}{suffix}"]
    if "domain" in data:
        lines.append(f"ptp domain {data['domain']}")
    return "\n".join(lines) + "\n"


def interface_commands(profile, data):
    ports = {}
    for row in data["interface"]:
        commands = ["ptp enable"]
        if "delay-mechanism" in row:
            commands.append(f"ptp delay-mechanism {row['delay-mechanism']}")
        ports[row["name"]] = commands
    return ports


def render(profile, data):
    lines = render_definitions(profile, data).splitlines()
    for name, commands in interface_commands(profile, data).items():
        lines.append("interface " + name)
        lines.extend(" " + cmd for cmd in commands)
    return "\n".join(lines) + "\n"
