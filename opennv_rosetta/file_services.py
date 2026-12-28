"""Narrow Cisco file-service controls with no credentials or transfer payloads."""

from __future__ import annotations

import re

from .model import ConfigError
from .xr_interfaces import BUNDLE, ETHERNET, normalize_name

SCP_PROFILES = {"ios", "iosxe", "iosxe_sdwan"}
PROFILES = SCP_PROFILES | {"iosxr"}
_XR_ETHERNET = re.compile(rf"(?:{ETHERNET})(?:\.(?:0|[1-9][0-9]{{0,8}}))?", re.I)
_XR_BUNDLE = re.compile(rf"(?:{BUNDLE})(?:\.(?:0|[1-9][0-9]{{0,8}}))?", re.I)
_XR_LOOPBACK = re.compile(r"Loopback(?:0|[1-9][0-9]*)")
_XR_BVI = re.compile(r"BVI[1-9][0-9]{0,9}")


def _command(statement: object) -> str | None:
    if isinstance(statement, str):
        return statement
    value = getattr(statement, "command", None)
    return value if isinstance(value, str) else None


def _set(settings: dict, key: str, value: object) -> None:
    if key in settings:
        raise ConfigError("Duplicate file-service setting")
    settings[key] = value


def _source_interface(value: str) -> str:
    if not isinstance(value, str):
        raise ConfigError("Invalid file-service source interface")
    name = normalize_name(value)
    if not any(
        pattern.fullmatch(name) for pattern in (_XR_ETHERNET, _XR_BUNDLE, _XR_LOOPBACK, _XR_BVI)
    ):
        raise ConfigError("Unsupported TFTP client source interface")
    return name


def cli(profile: str, settings: dict, statement: object) -> bool:
    """Consume supported global commands; NX-OS feature activation stays shared."""
    line = _command(statement)
    if line is None or getattr(statement, "parents", ()):
        return False
    if profile in SCP_PROFILES and line in {"ip scp server enable", "no ip scp server enable"}:
        key, value = "scp-server-enabled", not line.startswith("no ")
    elif profile == "iosxr" and (
        match := re.fullmatch(r"tftp client source-interface (\S+(?: \S+)?)", line)
    ):
        key, value = "tftp-client-source-interface", _source_interface(match[1])
    else:
        return False
    if settings.get("profile", profile) != profile:
        raise ConfigError("File services require their source profile")
    _set(settings, key, value)
    settings["profile"] = profile
    return True


def validate(settings: dict) -> None:
    if not isinstance(settings, dict) or settings.get("profile") not in PROFILES:
        raise ConfigError("Invalid file-service profile")
    profile = settings["profile"]
    if profile in SCP_PROFILES:
        if set(settings) != {"profile", "scp-server-enabled"} or not isinstance(
            settings["scp-server-enabled"], bool
        ):
            raise ConfigError("Invalid SCP server settings")
    elif set(settings) != {"profile", "tftp-client-source-interface"}:
        raise ConfigError("Invalid TFTP client settings")
    else:
        if (
            _source_interface(settings["tftp-client-source-interface"])
            != settings["tftp-client-source-interface"]
        ):
            raise ConfigError("Use a canonical TFTP client source interface")


def lines(profile: str, settings: dict):
    """Yield native global commands for one validated file-services container."""
    validate(settings)
    if settings["profile"] != profile:
        raise ConfigError("File services require their source profile")
    if profile in SCP_PROFILES:
        if settings["scp-server-enabled"]:
            yield "ip scp server enable"
        else:
            yield "no ip scp server enable"
    elif profile == "iosxr":
        name = settings["tftp-client-source-interface"]
        # XR syntax accepts type and path as separate words.
        match = re.fullmatch(r"([A-Za-z][A-Za-z-]*?)([0-9]+(?:/[0-9]+)*(?:\.[0-9]+)?)", name)
        if match:
            yield f"tftp client source-interface {match[1]} {match[2]}"
        else:
            raise ConfigError("Invalid TFTP client source interface")
