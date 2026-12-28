"""Local IOS configuration archive and change logger settings."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"ios", "iosxe"}
MAX_ARCHIVES = 14
MAX_MINUTES = 525_600


def _put(settings: dict, key: str, value: object) -> None:
    if key in settings:
        raise ConfigError("Duplicate configuration archive setting")
    settings[key] = value


def _path(profile: str, value: object) -> str:
    if not isinstance(value, str) or len(value) > 255:
        raise ConfigError("Invalid local configuration archive path")
    volume, separator, suffix = value.partition(":")
    if not separator or not (volume == "flash" or (profile == "iosxe" and volume == "bootflash")):
        raise ConfigError("Unsupported local configuration archive volume")
    components = suffix.removeprefix("/").split("/")
    if any(
        part in {".", ".."} or not re.fullmatch(r"(?:[A-Za-z0-9._-]|\$[ht])+", part)
        for part in components
    ):
        raise ConfigError("Invalid local archive path or substitution")
    if not re.search(r"[A-Za-z0-9_$]", components[-1]):
        raise ConfigError("Archive path requires a filename prefix")
    return value


def _integer(text: str, low: int, high: int, label: str) -> int:
    if len(text) > 6 or not re.fullmatch(r"(?:0|[1-9][0-9]*)", text):
        raise ConfigError(f"Invalid archive {label}")
    value = int(text)
    if not low <= value <= high:
        raise ConfigError(f"Archive {label} is outside the supported range")
    return value


def cli(profile: str, settings: dict, statement: object) -> bool:
    """Consume archive hierarchy commands for IOS and autonomous IOS XE."""
    if profile not in PROFILES:
        return False
    parents = getattr(statement, "parents", None)
    command = getattr(statement, "command", None)
    if not isinstance(parents, (tuple, list)) or not isinstance(command, str):
        return False
    if not parents and command == "archive":
        if settings:
            if settings.get("profile") != profile:
                raise ConfigError("Configuration archive profile mismatch")
            raise ConfigError("Duplicate configuration archive stanza")
        settings.setdefault("profile", profile)
        return True
    if not parents or parents[0] != "archive":
        return False
    if settings.get("profile", profile) != profile:
        raise ConfigError("Configuration archive profile mismatch")
    settings.setdefault("profile", profile)
    if len(parents) == 1:
        if m := re.fullmatch(r"path (\S+)", command):
            _put(settings, "path", _path(profile, m[1]))
            return True
        if m := re.fullmatch(r"maximum (\S+)", command):
            _put(settings, "maximum", _integer(m[1], 1, MAX_ARCHIVES, "retention count"))
            return True
        if m := re.fullmatch(r"time-period (\S+)", command):
            _put(settings, "time-period", _integer(m[1], 1, MAX_MINUTES, "period"))
            return True
        if command == "write-memory":
            _put(settings, "write-memory", True)
            return True
        if command == "log config":
            if "log-config" in settings:
                raise ConfigError("Duplicate archive change logger")
            settings["log-config"] = {}
            return True
        return False
    if len(parents) == 2 and parents[1] == "log config":
        if "log-config" not in settings:
            return False
        logger = settings["log-config"]
        if command == "logging enable":
            _put(logger, "logging-enable", True)
            return True
        if command == "hidekeys":
            _put(logger, "hidekeys", True)
            return True
    return False


def validate(settings: dict) -> None:
    if not isinstance(settings, dict) or settings.get("profile") not in PROFILES:
        raise ConfigError("Invalid configuration archive profile")
    profile = settings["profile"]
    if set(settings) - {"profile", "path", "maximum", "time-period", "write-memory", "log-config"}:
        raise ConfigError("Unsupported configuration archive setting")
    if set(settings) == {"profile"}:
        raise ConfigError("Configuration archive has no settings")
    if "path" in settings:
        _path(profile, settings["path"])
    for key, low, high in (("maximum", 1, MAX_ARCHIVES), ("time-period", 1, MAX_MINUTES)):
        if key in settings:
            value = settings[key]
            if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
                raise ConfigError(f"Invalid archive {key}")
    if "write-memory" in settings and settings["write-memory"] is not True:
        raise ConfigError("write-memory must be enabled when present")
    if "log-config" in settings:
        logger = settings["log-config"]
        if (
            not isinstance(logger, dict)
            or not logger
            or set(logger) - {"logging-enable", "hidekeys"}
        ):
            raise ConfigError("Invalid archive change logger settings")
        if any(value is not True for value in logger.values()):
            raise ConfigError("Archive logger flags must be enabled when present")


def lines(profile: str, settings: dict):
    """Yield native archive commands in canonical configuration order."""
    validate(settings)
    if settings["profile"] != profile:
        raise ConfigError("Configuration archive source profile mismatch")
    yield "archive"
    if "path" in settings:
        yield f" path {settings['path']}"
    if "maximum" in settings:
        yield f" maximum {settings['maximum']}"
    if "time-period" in settings:
        yield f" time-period {settings['time-period']}"
    if settings.get("write-memory"):
        yield " write-memory"
    if logger := settings.get("log-config"):
        yield " log config"
        if logger.get("logging-enable"):
            yield "  logging enable"
        if logger.get("hidekeys"):
            yield "  hidekeys"
