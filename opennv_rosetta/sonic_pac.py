"""Strict parser for the documented SONiC Port Access Control CLI subset.

PAC commands are CLI configuration and do not belong to CONFIG_DB JSON. This
module accepts only the command forms published by the upstream PAC CLI HLD.
It validates syntax and a conservative replay order. It never runs commands.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .model import ConfigError

_PORT = re.compile(r"Ethernet(?:0|[1-9][0-9]{0,3})\Z")
_COMMANDS = (
    "config dot1x system-auth-control enable",
    "config interface authentication port-control {port} auto",
    "config interface authentication host-mode {port} multi-auth",
    "config interface authentication order {port} dot1x",
    "config interface authentication priority {port} dot1x",
    "config interface dot1x pae {port} authenticator",
    "config interface authentication periodic {port} enable",
    "config interface authentication reauth-period {port} {seconds}",
    "config interface authentication max-users {port} {count}",
    "config interface mab {port} enable -a pap",
)


@dataclass(frozen=True)
class PacCommand:
    """One allowlisted command represented as an enum-like kind and fields."""

    kind: str
    port: str | None = None
    number: int | None = None


@dataclass(frozen=True)
class PacConfig:
    """Ordered allowlisted SONiC PAC configuration commands."""

    commands: tuple[PacCommand, ...]


def _validate_command(command: PacCommand) -> None:
    if (
        not isinstance(command, PacCommand)
        or not isinstance(command.kind, str)
        or command.kind
        not in {
            "system-auth-control",
            "port-control",
            "host-mode",
            "order",
            "priority",
            "pae",
            "periodic",
            "reauth-period",
            "max-users",
            "mab",
        }
    ):
        raise ConfigError("Unsupported SONiC PAC command")
    if command.kind == "system-auth-control":
        if command.port is not None or command.number is not None:
            raise ConfigError("Invalid SONiC PAC global command")
        return
    if not isinstance(command.port, str) or not _PORT.fullmatch(command.port):
        raise ConfigError("Invalid SONiC PAC interface")
    if command.kind == "reauth-period":
        if type(command.number) is not int or not 1 <= command.number <= 65535:
            raise ConfigError("Invalid SONiC PAC reauthentication interval")
    elif command.kind == "max-users":
        if type(command.number) is not int or not 1 <= command.number <= 16:
            raise ConfigError("Invalid SONiC PAC maximum users")
    elif command.number is not None:
        raise ConfigError("Unexpected SONiC PAC numeric value")


def validate(config: PacConfig) -> PacConfig:
    if (
        not isinstance(config, PacConfig)
        or not isinstance(config.commands, tuple)
        or not config.commands
    ):
        raise ConfigError("Expected nonempty typed SONiC PAC configuration")
    seen: set[tuple[str, str | None]] = set()
    port_rank: dict[str, int] = {}
    global_seen = False
    rank_by_kind = {
        "port-control": 0,
        "host-mode": 1,
        "order": 2,
        "priority": 3,
        "pae": 4,
        "periodic": 5,
        "reauth-period": 6,
        "max-users": 7,
        "mab": 8,
    }
    for index, command in enumerate(config.commands):
        _validate_command(command)
        if command.kind == "system-auth-control":
            if index != 0 or global_seen:
                raise ConfigError("SONiC PAC global command must occur once first")
            global_seen = True
            continue
        if not global_seen:
            raise ConfigError("SONiC PAC global command is required first")
        identity = (command.kind, command.port)
        if identity in seen:
            raise ConfigError("Duplicate SONiC PAC command")
        seen.add(identity)
        rank = rank_by_kind[command.kind]
        previous = port_rank.get(command.port, -1)
        if rank <= previous:
            raise ConfigError("SONiC PAC interface commands are out of order")
        if command.kind == "reauth-period" and previous < rank_by_kind["periodic"]:
            raise ConfigError("SONiC PAC reauthentication requires periodic mode")
        if command.kind == "max-users" and ("host-mode", command.port) not in seen:
            raise ConfigError("SONiC PAC maximum users requires multi-auth on that port")
        port_rank[command.port] = rank
    return config


def parse(text: str) -> PacConfig:
    """Parse only the documented PAC CLI commands, preserving their order."""
    if not isinstance(text, str) or "\x00" in text:
        raise ConfigError("Expected SONiC PAC command text")
    commands: list[PacCommand] = []
    for line in text.splitlines():
        if not line:
            continue
        if any(
            term in line.lower()
            for term in ("password", "secret", "credential", "passkey", "token")
        ):
            raise ConfigError("Credential-bearing SONiC PAC input is unsupported")
        if line == _COMMANDS[0]:
            commands.append(PacCommand("system-auth-control"))
            continue
        matched = False
        patterns = (
            (
                "port-control",
                r"config interface authentication port-control (Ethernet(?:0|[1-9][0-9]{0,3})) auto",
            ),
            (
                "host-mode",
                r"config interface authentication host-mode (Ethernet(?:0|[1-9][0-9]{0,3})) multi-auth",
            ),
            (
                "order",
                r"config interface authentication order (Ethernet(?:0|[1-9][0-9]{0,3})) dot1x",
            ),
            (
                "priority",
                r"config interface authentication priority (Ethernet(?:0|[1-9][0-9]{0,3})) dot1x",
            ),
            ("pae", r"config interface dot1x pae (Ethernet(?:0|[1-9][0-9]{0,3})) authenticator"),
            (
                "periodic",
                r"config interface authentication periodic (Ethernet(?:0|[1-9][0-9]{0,3})) enable",
            ),
            (
                "reauth-period",
                r"config interface authentication reauth-period (Ethernet(?:0|[1-9][0-9]{0,3})) ([1-9][0-9]{0,4})",
            ),
            (
                "max-users",
                r"config interface authentication max-users (Ethernet(?:0|[1-9][0-9]{0,3})) ([1-9][0-9]{0,3})",
            ),
            ("mab", r"config interface mab (Ethernet(?:0|[1-9][0-9]{0,3})) enable -a pap"),
        )
        for kind, pattern in patterns:
            match = re.fullmatch(pattern, line)
            if match:
                number = int(match[2]) if kind in {"reauth-period", "max-users"} else None
                commands.append(PacCommand(kind, match[1], number))
                matched = True
                break
        if not matched:
            raise ConfigError("Unsupported SONiC PAC command")
    return validate(PacConfig(tuple(commands)))


def _render_command(command: PacCommand) -> str:
    port = command.port
    match command.kind:
        case "system-auth-control":
            return _COMMANDS[0]
        case "port-control":
            return _COMMANDS[1].format(port=port)
        case "host-mode":
            return _COMMANDS[2].format(port=port)
        case "order":
            return _COMMANDS[3].format(port=port)
        case "priority":
            return _COMMANDS[4].format(port=port)
        case "pae":
            return _COMMANDS[5].format(port=port)
        case "periodic":
            return _COMMANDS[6].format(port=port)
        case "reauth-period":
            return _COMMANDS[7].format(port=port, seconds=command.number)
        case "max-users":
            return _COMMANDS[8].format(port=port, count=command.number)
        case "mab":
            return _COMMANDS[9].format(port=port)
        case _:
            raise ConfigError("Unsupported SONiC PAC command")


def render(config: PacConfig) -> str:
    """Render an already validated command sequence without executing it."""
    validate(config)
    return "".join(_render_command(command) + "\n" for command in config.commands)
