"""Ordered Linux sysctl fragments relevant to SONiC host forwarding.

This API describes host kernel state only. It is separate from SONiC CONFIG_DB
and does not read or change a running system.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .model import ConfigError

_KEYS = frozenset(
    {
        "net.ipv4.ip_forward",
        "net.ipv4.conf.all.forwarding",
        "net.ipv6.conf.all.forwarding",
        "net.ipv4.conf.all.send_redirects",
    }
)
_IPV4_FORWARDING_ALIASES = frozenset({"net.ipv4.ip_forward", "net.ipv4.conf.all.forwarding"})
_LINE = re.compile(r"([a-z0-9_.]+)=(0|1)\Z")


@dataclass(frozen=True)
class SysctlSetting:
    key: str
    enabled: bool


@dataclass(frozen=True)
class SonicHostForwardingSysctls:
    """An ordered host-side sysctl fragment; entries retain source order."""

    settings: tuple[SysctlSetting, ...]


def validate_forwarding_sysctls(
    config: SonicHostForwardingSysctls,
) -> SonicHostForwardingSysctls:
    if not isinstance(config, SonicHostForwardingSysctls) or not isinstance(config.settings, tuple):
        raise ConfigError("Expected typed SONiC host forwarding sysctls")
    if not config.settings:
        raise ConfigError("Empty SONiC host forwarding sysctl fragment")
    seen: set[str] = set()
    ipv4_forwarding_alias: str | None = None
    for item in config.settings:
        if (
            not isinstance(item, SysctlSetting)
            or not isinstance(item.key, str)
            or item.key not in _KEYS
            or type(item.enabled) is not bool
            or item.key in seen
        ):
            raise ConfigError("Invalid or duplicate SONiC host forwarding sysctl")
        seen.add(item.key)
        if item.key in _IPV4_FORWARDING_ALIASES:
            if ipv4_forwarding_alias is not None:
                raise ConfigError("Do not mix IPv4 global forwarding sysctl aliases")
            ipv4_forwarding_alias = item.key
    return config


def parse_forwarding_sysctls(text: str) -> SonicHostForwardingSysctls:
    """Parse only exact `key=0|1` lines for the documented kernel settings."""
    if (
        not isinstance(text, str)
        or not text.isascii()
        or any(ord(c) < 32 and c != "\n" for c in text)
    ):
        raise ConfigError("Expected SONiC host forwarding sysctl text")
    settings: list[SysctlSetting] = []
    for line in text.splitlines():
        match = _LINE.fullmatch(line)
        if match is None:
            raise ConfigError("Unsupported SONiC host forwarding sysctl line")
        key, value = match.groups()
        if key not in _KEYS:
            raise ConfigError("Unsupported SONiC host forwarding sysctl key")
        settings.append(SysctlSetting(key, value == "1"))
    return validate_forwarding_sysctls(SonicHostForwardingSysctls(tuple(settings)))


def render_forwarding_sysctls(config: SonicHostForwardingSysctls) -> str:
    """Render recognized settings in their stored order, without side effects."""
    validate_forwarding_sysctls(config)
    return "".join(f"{item.key}={int(item.enabled)}\n" for item in config.settings)
