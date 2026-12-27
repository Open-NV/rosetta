"""Strict, non-executing parser for the VyOS cloud-init command subset."""

from __future__ import annotations

from dataclasses import dataclass

from .model import ConfigError
from .parsers import parse as parse_native
from .vyos_paths import require_valid


@dataclass(frozen=True)
class VyOSCloudConfig:
    """Ordered VyOS configuration statements from a cloud-config payload."""

    commands: tuple[str, ...]


def _fail() -> None:
    # Never include supplied YAML or command values in diagnostics.
    raise ConfigError("Invalid or unsupported VyOS cloud-config") from None


def _check_scalar(command: object) -> str:
    if not isinstance(command, str) or not command or command != command.strip():
        _fail()
    if any(char in command for char in "\r\n\t#") or ": " in command or command.endswith(":"):
        _fail()
    if any((ord(char) < 32) or 0x7F <= ord(char) <= 0x9F for char in command):
        _fail()
    if command[0] in "&*!" or command.startswith(("{", "[", "|", ">")):
        _fail()
    return command


def _profile_text(config: object) -> str:
    if not isinstance(config, VyOSCloudConfig) or not isinstance(config.commands, tuple):
        _fail()
    if not config.commands:
        _fail()
    commands = tuple(_check_scalar(command) for command in config.commands)
    return "#cloud-config\nvyos_config_commands:\n" + "".join(
        f"  - {command}\n" for command in commands
    )


def parse(text: str) -> VyOSCloudConfig:
    """Parse a deliberately narrow YAML subset without loading or executing YAML.

    Accepted form is a ``#cloud-config`` header followed by exactly one
    ``vyos_config_commands`` key and an ordered block list of plain CLI command
    scalars. YAML aliases, tags, directives, flow collections, comments, extra
    keys and alternate indentation are rejected rather than interpreted.
    Native command syntax is checked by OpenNV's existing VyOS parser.
    """
    if not isinstance(text, str) or not text or "\x00" in text:
        _fail()
    if any(char in text for char in "\t\r\x85\u2028\u2029"):
        _fail()
    if any((ord(char) < 32 and char != "\n") or 0x7F <= ord(char) <= 0x9F for char in text):
        _fail()
    lines = text.splitlines()
    if not lines or lines[0] != "#cloud-config":
        _fail()
    if any(
        line.startswith("%") or line.startswith("---") or line.startswith("...")
        for line in lines[1:]
    ):
        _fail()
    if len(lines) < 3 or lines[1] != "vyos_config_commands:":
        _fail()

    commands: list[str] = []
    for line in lines[2:]:
        if not line.startswith("  - ") or line.startswith("   "):
            _fail()
        command = line[4:]
        commands.append(_check_scalar(command))
    if not commands:
        _fail()

    setters = [command for command in commands if command.startswith("set ")]
    deletions = [command for command in commands if command.startswith("delete ")]
    if len(setters) + len(deletions) != len(commands):
        _fail()
    try:
        if setters:
            parse_native("vyos", "\n".join(setters) + "\n")
        # The pinned model checks path/arity for both operations; the public
        # parser additionally limits set statements to supported typed fields.
        require_valid("\n".join(commands) + "\n")
    except ConfigError:
        _fail()
    return VyOSCloudConfig(tuple(commands))


def to_candidate(config: VyOSCloudConfig) -> dict:
    """Return the typed YANG projection when the command list has only sets.

    The project parser has no delete-operation projection, so translating a
    mixed cloud-init command sequence into a final candidate would lose its
    ordered delete semantics. Such sequences remain available as validated
    ``VyOSCloudConfig.commands`` and are rejected by this helper.
    """
    checked = parse(_profile_text(config))
    if any(command.startswith("delete ") for command in checked.commands):
        _fail()
    try:
        return parse_native("vyos", "\n".join(checked.commands) + "\n")
    except ConfigError:
        _fail()


def render(config: VyOSCloudConfig) -> str:
    """Render the supported subset while preserving command order and text."""
    return _profile_text(parse(_profile_text(config)))
