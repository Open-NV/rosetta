"""IOS XE global Carrier Grade NAT operating-mode projection."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"iosxe"}
KEY = "ios-cgn"
_MODE = re.compile(r"ip nat settings mode (cgn|default)")


def _require(condition: bool, message: str = "Invalid IOS XE CGN mode projection") -> None:
    if not condition:
        raise ConfigError(message)


class Projection:
    """Consume one exact global CGN-mode command for autonomous IOS XE."""

    def __init__(self, profile: str):
        _require(
            isinstance(profile, str) and profile in PROFILES,
            "CGN operating mode projection requires autonomous IOS XE",
        )
        self.profile = profile
        self.mode = None

    def consume(self, statement) -> bool:
        command, parents = statement.command, statement.parents
        if re.match(r"ip nat settings mode(?:\s|$)", command):
            match = _MODE.fullmatch(command)
            _require(
                not parents and match is not None, "Unsupported IOS XE NAT mode command or scope"
            )
            _require(self.mode is None, "Repeated IOS XE CGN mode command")
            self.mode = match[1]
            return True
        return False

    def data(self) -> dict | None:
        if self.mode is None:
            return None
        result = {"profile": self.profile, "mode": self.mode}
        validate(result)
        return result


def validate(data: dict) -> dict:
    _require(
        isinstance(data, dict)
        and set(data) == {"profile", "mode"}
        and data["mode"] in ("cgn", "default")
        and isinstance(data["profile"], str)
        and data["profile"] in PROFILES,
        "Invalid IOS XE CGN mode data",
    )
    return data


def render(profile: str, data: dict) -> str:
    _require(
        isinstance(profile, str) and profile in PROFILES, "CGN mode requires autonomous IOS XE"
    )
    validate(data)
    _require(data["profile"] == profile, "CGN projection cannot change profiles")
    return f"ip nat settings mode {data['mode']}\n"
