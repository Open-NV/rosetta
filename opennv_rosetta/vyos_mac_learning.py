"""VyOS VPP global MAC learning capacity projection."""

from __future__ import annotations

import re

from .model import ConfigError

KEY = "vyos-vpp"
PROFILE = "vyos"
MAX_MAC_LIMIT = 4_294_967_295


def _fail():
    raise ConfigError("Invalid VyOS VPP MAC learning limit")


def consume(fields: tuple[str, ...], data: dict) -> bool:
    """Consume a complete native VPP MAC-limit statement."""
    if fields[:5] != ("set", "vpp", "settings", "resource-allocation", "mac-limit"):
        return False
    if len(fields) != 6:
        _fail()
    value = fields[5]
    if not isinstance(value, str) or not re.fullmatch(r"[1-9][0-9]{0,9}", value):
        _fail()
    parsed = int(value)
    if parsed > MAX_MAC_LIMIT or "mac-limit" in data:
        _fail()
    data["profile"] = PROFILE
    data["mac-limit"] = parsed
    return True


def validate(data: dict) -> None:
    if (
        not isinstance(data, dict)
        or set(data) != {"profile", "mac-limit"}
        or data["profile"] != PROFILE
        or type(data["mac-limit"]) is not int
        or not 1 <= data["mac-limit"] <= MAX_MAC_LIMIT
    ):
        _fail()


def render(data: dict) -> list[str]:
    validate(data)
    return [f"set vpp settings resource-allocation mac-limit {data['mac-limit']}"]


def lines(platform: str, data: dict) -> list[str]:
    if platform != PROFILE:
        raise ConfigError("VyOS VPP MAC learning settings require VyOS")
    return render(data)
