"""Strict projection for the IOS XR host-side ZTP initialization file."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .model import ConfigError

_FETCHERS = ("USB", "Mgmt4", "Mgmt6", "DPort4", "DPort6")
_FETCHER_SET = frozenset(_FETCHERS)
_PRIORITY = re.compile(r"(?:[0-9]|10)\Z")


@dataclass(frozen=True)
class FetcherPriority:
    fetcher: str
    priority: int


@dataclass(frozen=True)
class IosxrZtpIni:
    start: bool
    retry_forever: bool
    fetcher_priorities: tuple[FetcherPriority, ...]


def validate_ztp_ini(config: IosxrZtpIni) -> IosxrZtpIni:
    if not isinstance(config, IosxrZtpIni):
        raise ConfigError("Expected typed IOS XR ZTP initialization profile")
    if type(config.start) is not bool or type(config.retry_forever) is not bool:
        raise ConfigError("Invalid IOS XR ZTP startup flags")
    if not isinstance(config.fetcher_priorities, tuple) or not config.fetcher_priorities:
        raise ConfigError("IOS XR ZTP needs at least one fetcher priority")
    seen: set[str] = set()
    for item in config.fetcher_priorities:
        if (
            not isinstance(item, FetcherPriority)
            or not isinstance(item.fetcher, str)
            or item.fetcher not in _FETCHER_SET
            or item.fetcher in seen
            or isinstance(item.priority, bool)
            or not isinstance(item.priority, int)
            or not 0 <= item.priority <= 10
        ):
            raise ConfigError("Invalid IOS XR ZTP fetcher priority")
        seen.add(item.fetcher)
    return config


def parse_ztp_ini(text: str) -> IosxrZtpIni:
    """Parse a strict, documented Startup and Fetcher Priority subset."""
    if not isinstance(text, str) or not text.isascii() or "\x7f" in text:
        raise ConfigError("Expected IOS XR ZTP initialization text")
    if any(ord(char) < 32 and char not in "\t\r\n" for char in text):
        raise ConfigError("Invalid control character in IOS XR ZTP initialization text")

    sections: dict[str, dict[str, str]] = {}
    current: str | None = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
            if section not in {"Startup", "Fetcher Priority"} or section in sections:
                raise ConfigError("Unsupported or duplicate IOS XR ZTP section")
            sections[section] = {}
            current = section
            continue
        if current is None or line.startswith(("[", "]")):
            raise ConfigError("IOS XR ZTP option is outside a supported section")
        key, separator, value = line.partition(":")
        key = key.strip()
        value = value.strip()
        if not separator or not key or not value or key in sections[current]:
            raise ConfigError("Malformed or duplicate IOS XR ZTP option")
        sections[current][key] = value

    if set(sections) != {"Startup", "Fetcher Priority"}:
        raise ConfigError("IOS XR ZTP Startup and Fetcher Priority sections are required")
    startup = sections["Startup"]
    if set(startup) != {"start", "retry_forever"}:
        raise ConfigError("Unsupported IOS XR ZTP startup options")

    flags: dict[str, bool] = {}
    for key, value in startup.items():
        if value not in {"True", "False"}:
            raise ConfigError("Invalid IOS XR ZTP startup boolean")
        flags[key] = value == "True"

    priorities: list[FetcherPriority] = []
    for fetcher, value in sections["Fetcher Priority"].items():
        if fetcher not in _FETCHER_SET or not _PRIORITY.fullmatch(value):
            raise ConfigError("Unsupported IOS XR ZTP fetcher priority")
        priorities.append(FetcherPriority(fetcher, int(value)))
    return validate_ztp_ini(IosxrZtpIni(flags["start"], flags["retry_forever"], tuple(priorities)))


def render_ztp_ini(config: IosxrZtpIni) -> str:
    """Render only documented startup and fetcher-priority options."""
    validate_ztp_ini(config)
    rows = [
        "[Startup]",
        f"start:          {'True' if config.start else 'False'}",
        f"retry_forever:  {'True' if config.retry_forever else 'False'}",
        "",
        "[Fetcher Priority]",
    ]
    rows.extend(f"{item.fetcher}: {item.priority}" for item in config.fetcher_priorities)
    return "\n".join(rows) + "\n"
