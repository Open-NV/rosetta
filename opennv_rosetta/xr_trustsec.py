"""Narrow IOS XR ASR 9000 TrustSec hardware enable projection."""

from __future__ import annotations

from .model import ConfigError
from .native import Statement

PROFILES = {"iosxr"}
_COMMAND = "hw-module cts-enable all"


def _fail() -> None:
    raise ConfigError("Invalid or unsupported IOS XR TrustSec hardware setting")


def validate(data: dict) -> None:
    if (
        not isinstance(data, dict)
        or set(data) != {"profile", "cts-enable-all"}
        or data["profile"] != "iosxr"
        or data["cts-enable-all"] is not True
    ):
        _fail()


class Projection:
    """Consume only the ASR 9000 global CTS enable command."""

    def __init__(self, profile: str):
        if profile not in PROFILES:
            _fail()
        self.profile = profile
        self.enabled = False

    def consume(self, statement: Statement) -> bool:
        if not isinstance(statement, Statement):
            return False
        if statement.parents:
            if statement.command.startswith("hw-module cts-enable"):
                _fail()
            return False
        if statement.command == _COMMAND:
            if self.enabled:
                _fail()
            self.enabled = True
            return True
        if statement.command.startswith(
            ("hw-module cts-enable", "hw-module cts", "no hw-module cts")
        ):
            _fail()
        return False

    def data(self) -> dict | None:
        if not self.enabled:
            return None
        result = {"profile": self.profile, "cts-enable-all": True}
        validate(result)
        return result


def render(profile: str, data: dict) -> str:
    if profile != "iosxr":
        _fail()
    validate(data)
    return _COMMAND + "\n"
