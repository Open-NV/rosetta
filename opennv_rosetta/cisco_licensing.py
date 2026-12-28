"""Strict, profile-bound Cisco licensing configuration controls."""

from __future__ import annotations

import re

from .model import ConfigError
from .native import inspect

PROFILES = {"ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr"}
TRANSPORTS = {
    "iosxe": {"automatic", "callhome", "cslu", "off", "smart"},
    "iosxe_sdwan": {"cslu", "off", "smart"},
    "nxos": {"callhome", "cslu", "off", "smart"},
    "iosxr": {"cslu", "off", "smart"},
}
IOS_LEVELS = {"ipbase", "ipservices", "lanbase"}


def _fail() -> None:
    raise ConfigError("Invalid or unsupported Cisco licensing configuration")


def validate(data: object) -> dict:
    """Validate one safe licensing control without accepting secrets or actions."""
    if not isinstance(data, dict) or not isinstance(data.get("profile"), str):
        _fail()
    profile = data["profile"]
    control = data.get("control")
    if profile not in PROFILES:
        _fail()
    if profile == "ios":
        if set(data) - {"profile", "control", "level", "switch"}:
            _fail()
        if (
            control != "boot-level"
            or not isinstance(data.get("level"), str)
            or data["level"] not in IOS_LEVELS
        ):
            _fail()
        if "switch" in data and (type(data["switch"]) is not int or not 1 <= data["switch"] <= 9):
            _fail()
        return data
    if set(data) != {"profile", "control", "transport"} or control != "smart-transport":
        _fail()
    if not isinstance(data["transport"], str) or data["transport"] not in TRANSPORTS[profile]:
        _fail()
    return data


class Projection:
    """Consume only supported declarative licensing commands in one profile."""

    def __init__(self, profile: str):
        if profile not in PROFILES:
            _fail()
        self.profile = profile
        self.setting: dict | None = None

    def consume(self, stmt) -> bool:
        line = stmt.command
        is_license = line.startswith(("license ", "no license ")) or any(
            parent.startswith(("license ", "no license ")) for parent in stmt.parents
        )
        if not is_license:
            return False
        if stmt.parents:
            _fail()
        if self.setting is not None:
            _fail()
        if self.profile == "ios":
            match = re.fullmatch(
                r"license boot level (ipbase|ipservices|lanbase)(?: switch ([1-9][0-9]?))?", line
            )
            if match is None:
                _fail()
            self.setting = {"profile": "ios", "control": "boot-level", "level": match[1]}
            if match[2] is not None:
                self.setting["switch"] = int(match[2])
        else:
            match = re.fullmatch(r"license smart transport (\S+)", line)
            if match is None or match[1] not in TRANSPORTS[self.profile]:
                _fail()
            self.setting = {
                "profile": self.profile,
                "control": "smart-transport",
                "transport": match[1],
            }
        return True

    def data(self) -> dict | None:
        if self.setting is None:
            return None
        return validate(self.setting)


def parse(profile: str, text: str) -> dict:
    """Parse a licensing-only configuration fragment for the named profile."""
    projection = Projection(profile)
    for statement in inspect(profile, text).statements:
        if not projection.consume(statement):
            _fail()
    result = projection.data()
    if result is None:
        _fail()
    return result


def render(profile: str, data: dict) -> str:
    """Render a single declarative setting. No registration or file action is emitted."""
    validate(data)
    if profile != data["profile"]:
        _fail()
    if profile == "ios":
        suffix = f" switch {data['switch']}" if "switch" in data else ""
        return f"license boot level {data['level']}{suffix}\n"
    return f"license smart transport {data['transport']}\n"


def review(data: dict) -> tuple[str, ...]:
    """Return review flags for operational obligations outside this projection."""
    validate(data)
    if data["control"] == "boot-level":
        return ("cisco-license-entitlement-reload-and-feature-impact-review-required",)
    return ("cisco-license-transport-and-usage-reporting-review-required",)
