"""Strict interface-level storm-control projection for Ethernet ports."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from .model import ConfigError

_PROFILES = {"ios", "iosxe", "nxos", "eos"}
_CISCO_KINDS = {"broadcast", "multicast", "unicast"}
_EOS_KINDS = {"broadcast", "multicast", "unknown-unicast"}
_KINDS = _CISCO_KINDS | _EOS_KINDS
_ETHERNET = re.compile(
    r"(?:Ethernet|FastEthernet|GigabitEthernet|TenGigabitEthernet|"
    r"TwentyFiveGigE|FortyGigabitEthernet|HundredGigE|TenGigE|GigE)"
    r"[0-9]+(?:/[0-9]+){0,3}",
    re.IGNORECASE,
)
_PERCENT = re.compile(r"(?:0|[1-9][0-9]{0,2})(?:\.[0-9]{1,2})?")
_RATE = re.compile(r"(?:0|[1-9][0-9]{0,10})(?:\.[0-9])?")


def _fail(message: str = "Unsupported or malformed Ethernet storm-control setting") -> None:
    raise ConfigError(message)


def _check_name(profile: str, name: str) -> None:
    if profile not in _PROFILES or not isinstance(name, str) or not _ETHERNET.fullmatch(name):
        _fail("Storm control requires a supported physical Ethernet interface")


def _decimal(value: str, pattern: re.Pattern, maximum: Decimal) -> None:
    if not isinstance(value, str) or not pattern.fullmatch(value):
        _fail("Invalid storm-control threshold")
    try:
        number = Decimal(value)
    except InvalidOperation:
        _fail("Invalid storm-control threshold")
    if number <= 0 or number > maximum:
        _fail("Storm-control threshold out of range")


def _entry(profile: str, kind: str, unit: str, rising: str, falling: str | None) -> dict:
    if kind not in (_EOS_KINDS if profile == "eos" else _CISCO_KINDS):
        _fail("Unsupported storm-control traffic type")
    if unit == "percent":
        _decimal(rising, _PERCENT, Decimal("100"))
        if falling is not None:
            _decimal(falling, _PERCENT, Decimal("100"))
    elif unit in {"pps", "bps"}:
        _decimal(rising, _RATE, Decimal("10000000000"))
        if falling is not None:
            _decimal(falling, _RATE, Decimal("10000000000"))
    else:
        _fail("Invalid storm-control unit")
    if falling is not None and Decimal(falling) > Decimal(rising):
        _fail("Storm-control falling threshold exceeds rising threshold")
    if profile == "eos" and falling is not None:
        _fail("EOS interface storm control has no falling-threshold form")
    return {
        "kind": kind,
        "unit": unit,
        "rising": rising,
        **({"falling": falling} if falling else {}),
    }


def _add(config: dict, profile: str, value: dict) -> None:
    storm = config.setdefault("storm-control", {"profile": profile, "threshold": []})
    if not isinstance(storm, dict) or storm.get("profile") != profile:
        _fail("Mixed storm-control profiles")
    if "threshold" not in value:
        if "action" in storm:
            _fail("Duplicate storm-control action")
        storm["action"] = value["action"]
        return
    entries = storm.setdefault("threshold", [])
    if not isinstance(entries, list) or any(
        row.get("kind") == value["threshold"]["kind"] for row in entries
    ):
        _fail("Duplicate storm-control traffic type")
    entries.append(value["threshold"])


def consume(profile: str, name: str, command: str, config: dict) -> bool:
    """Consume one interface child command; unrelated commands return False."""
    if not isinstance(command, str) or not command.startswith("storm-control"):
        return False
    _check_name(profile, name)
    action = re.fullmatch(r"storm-control action (trap|shutdown)", command)
    if action:
        if profile == "eos":
            _fail("EOS storm-control action is not configured per interface")
        _add(config, profile, {"action": action[1]})
        return True

    if profile == "eos":
        match = re.fullmatch(
            r"storm-control (broadcast|multicast|unknown-unicast) level "
            r"(?:pps ([0-9]+)|([0-9]+(?:\.[0-9]{1,2})?))",
            command,
        )
        if not match:
            _fail()
        kind = match[1]
        unit = "pps" if match[2] else "percent"
        rising = match[2] or match[3]
        falling = None
    else:
        match = re.fullmatch(
            r"storm-control (broadcast|multicast|unicast) level "
            r"(?:(pps|bps) )?([0-9]+(?:\.[0-9]{1,2})?)"
            r"(?: ([0-9]+(?:\.[0-9]{1,2})?))?",
            command,
        )
        if not match:
            _fail()
        kind = match[1]
        unit = match[2] or "percent"
        rising = match[3]
        falling = match[4]
    entry = _entry(profile, kind, unit, rising, falling)
    _add(config, profile, {"threshold": entry})
    return True


def validate(name: str, config: dict) -> None:
    """Validate storm-control in a complete interface config object."""
    if not isinstance(config, dict) or "storm-control" not in config:
        return
    storm = config["storm-control"]
    if not isinstance(storm, dict) or set(storm) - {"profile", "threshold", "action"}:
        _fail()
    profile = storm.get("profile")
    _check_name(profile, name)
    thresholds = storm.get("threshold")
    if not isinstance(thresholds, list) or not thresholds:
        _fail("Storm control requires at least one traffic threshold")
    if "action" in storm and (profile == "eos" or storm["action"] not in {"trap", "shutdown"}):
        _fail("Unsupported storm-control action")
    seen = set()
    for row in thresholds:
        if not isinstance(row, dict) or set(row) - {"kind", "unit", "rising", "falling"}:
            _fail()
        kind = row.get("kind")
        if kind in seen:
            _fail("Duplicate storm-control traffic type")
        seen.add(kind)
        normalized = _entry(profile, kind, row.get("unit"), row.get("rising"), row.get("falling"))
        if row != normalized:
            _fail("Non-canonical storm-control threshold")


def _render_entry(profile: str, row: dict) -> str:
    kind, unit, rising = row["kind"], row["unit"], row["rising"]
    falling = row.get("falling")
    if profile == "eos":
        value = f"pps {rising}" if unit == "pps" else rising
        return f"storm-control {kind} level {value}"
    value = f"{unit} {rising}" if unit != "percent" else rising
    if falling is not None:
        value += f" {falling}"
    return f"storm-control {kind} level {value}"


def lines(profile: str, name: str, config: dict) -> list[str]:
    """Render unindented interface child lines for one physical Ethernet port."""
    if "storm-control" not in config:
        return []
    validate(name, config)
    storm = config["storm-control"]
    if storm["profile"] != profile:
        _fail("Storm-control profile mismatch")
    result = [_render_entry(profile, row) for row in storm["threshold"]]
    if "action" in storm:
        result.append("storm-control action " + storm["action"])
    return result
