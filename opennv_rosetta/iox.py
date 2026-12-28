"""Declarative Cisco IOx service enablement for IOS XE profiles."""

from __future__ import annotations

from .model import ConfigError
from .native import inspect

PROFILES = {"iosxe", "iosxe_sdwan"}
KEY = "iox"


def _fail() -> None:
    raise ConfigError("Invalid or unsupported Cisco IOx setting")


class Projection:
    """Consume only the global affirmative ``iox`` service setting."""

    def __init__(self, profile: str):
        if not isinstance(profile, str) or profile not in PROFILES:
            _fail()
        self.profile = profile
        self.enabled = False

    def consume(self, statement) -> bool:
        command, parents = statement.command, statement.parents
        if command == "iox" or command.startswith(("iox ", "no iox", "default iox")):
            if parents or command != "iox" or self.enabled:
                _fail()
            self.enabled = True
            return True
        return False

    def data(self) -> dict | None:
        if not self.enabled:
            return None
        result = {"profile": self.profile, "enabled": True}
        validate(result)
        return result


def validate(data: object) -> dict:
    if (
        not isinstance(data, dict)
        or set(data) != {"profile", "enabled"}
        or not isinstance(data.get("profile"), str)
        or data["profile"] not in PROFILES
        or data.get("enabled") is not True
    ):
        _fail()
    return data


def parse(profile: str, text: str) -> dict:
    projection = Projection(profile)
    statements = inspect(profile, text).statements
    for statement in statements:
        if not projection.consume(statement):
            _fail()
    result = projection.data()
    if result is None:
        _fail()
    return result


def render(profile: str, data: dict) -> str:
    validate(data)
    if profile != data["profile"]:
        _fail()
    return "iox\n"


def review(data: dict) -> set[str]:
    validate(data)
    return {"cisco-iox-platform-support-and-capacity-review-required"}
