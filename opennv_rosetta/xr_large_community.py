"""Strict offline helpers for the literal IOS XR large-community RPL subset."""

from __future__ import annotations

import re

from .large_community import triple
from .model import ConfigError

_NAME = r"[A-Za-z_][A-Za-z0-9_.-]*"
_TRIPLE = r"[0-9]+:[0-9]+:[0-9]+"
_MATCH_TRIPLE = r"(?:[0-9]+|\*):(?:[0-9]+|\*):(?:[0-9]+|\*)"
_OPERATORS = {"matches-any", "matches-every", "matches-within"}
_RESERVED = {"additive", "all", "none"}


def _members(text: str, *, wildcards: bool = False) -> list[str] | None:
    """Parse a parenthesized, comma-separated list of literal triples."""
    if not (text.startswith("(") and text.endswith(")")):
        return None
    parts = text[1:-1].split(",")
    if not parts or any(not part.strip() for part in parts):
        return None
    values = []
    try:
        for part in parts:
            value = part.strip()
            if wildcards and re.fullmatch(_MATCH_TRIPLE, value):
                checked = ":".join("0" if field == "*" else field for field in value.split(":"))
                triple(checked)
                values.append(value)
            else:
                values.append(triple(value))
    except ConfigError:
        return None
    return values


def _reference(text: str) -> str | None:
    return text if text not in _RESERVED and re.fullmatch(_NAME, text) else None


def parse_condition(cmd: str) -> dict | None:
    """Parse an IOS XR large-community match condition, or return None."""
    if not isinstance(cmd, str):
        return None
    match = re.fullmatch(rf"if large-community ({'|'.join(_OPERATORS)}) (.+) then", cmd)
    if not match:
        return None
    operator, operand = match.groups()
    members = _members(operand, wildcards=True)
    if members is not None:
        return {"profile": "iosxr", "operator": operator, "member": members}
    reference = _reference(operand)
    if reference is not None:
        return {"profile": "iosxr", "operator": operator, "list-ref": reference}
    return None


def parse_action(cmd: str) -> dict | None:
    """Parse a literal/set-reference large-community mutation, or return None."""
    if not isinstance(cmd, str):
        return None
    if cmd == "delete large-community all":
        return {"profile": "iosxr", "operation": "none"}

    set_match = re.fullmatch(r"set large-community (.+?)( additive)?", cmd)
    if set_match:
        operand, additive = set_match.groups()
        members = _members(operand)
        if members is not None:
            return {
                "profile": "iosxr",
                "operation": "add" if additive else "replace",
                "member": members,
            }
        reference = _reference(operand)
        if reference is not None:
            return {
                "profile": "iosxr",
                "operation": "add" if additive else "replace",
                "list-ref": reference,
            }
        return None

    delete_match = re.fullmatch(r"delete large-community (not in|in) (.+)", cmd)
    if delete_match:
        polarity, operand = delete_match.groups()
        members = _members(operand, wildcards=True)
        if members is not None:
            return {
                "profile": "iosxr",
                "operation": "delete-except" if polarity == "not in" else "delete",
                "member": members,
            }
        reference = _reference(operand)
        if reference is not None:
            return {
                "profile": "iosxr",
                "operation": "delete-except" if polarity == "not in" else "delete",
                "list-ref": reference,
            }
    return None


def _validated_members(value, *, wildcards: bool = False) -> list[str]:
    if not isinstance(value, list) or not value:
        raise ConfigError("Invalid IOS XR large-community members")
    result = []
    for item in value:
        if not isinstance(item, str):
            raise ConfigError("Invalid IOS XR large-community member")
        if wildcards and re.fullmatch(_MATCH_TRIPLE, item):
            checked = ":".join("0" if field == "*" else field for field in item.split(":"))
            triple(checked)
            result.append(item)
        else:
            result.append(triple(item))
    return result


def _validated_reference(value) -> str:
    if not isinstance(value, str) or not _reference(value):
        raise ConfigError("Invalid IOS XR large-community set reference")
    return value


def _operand(data: dict, *, wildcards: bool = False) -> str:
    has_members = "member" in data
    has_reference = "list-ref" in data
    if has_members == has_reference:
        raise ConfigError("IOS XR large-community needs exactly one operand")
    if has_members:
        return "(" + ", ".join(_validated_members(data["member"], wildcards=wildcards)) + ")"
    return _validated_reference(data["list-ref"])


def render_condition(data: dict) -> str:
    """Render the supported condition object; reject malformed objects."""
    if not isinstance(data, dict) or data.get("profile") != "iosxr":
        raise ConfigError("Invalid IOS XR large-community condition")
    if not isinstance(data.get("operator"), str) or data["operator"] not in _OPERATORS:
        raise ConfigError("Unsupported IOS XR large-community operator")
    allowed = {"profile", "operator", "member", "list-ref"}
    if set(data) - allowed:
        raise ConfigError("Invalid IOS XR large-community condition fields")
    return f"if large-community {data['operator']} {_operand(data, wildcards=True)} then"


def render_action(data: dict) -> str:
    """Render a supported large-community action; reject malformed objects."""
    if not isinstance(data, dict) or data.get("profile") != "iosxr":
        raise ConfigError("Invalid IOS XR large-community action")
    operation = data.get("operation")
    if isinstance(operation, str) and operation == "none":
        if set(data) != {"profile", "operation"}:
            raise ConfigError("Invalid IOS XR clear large-community action")
        return "delete large-community all"
    if not isinstance(operation, str) or operation not in {
        "replace",
        "add",
        "delete",
        "delete-except",
    }:
        raise ConfigError("Unsupported IOS XR large-community action")
    allowed = {"profile", "operation", "member", "list-ref"}
    if set(data) - allowed:
        raise ConfigError("Invalid IOS XR large-community action fields")
    operand = _operand(data, wildcards=operation in {"delete", "delete-except"})
    if operation in {"delete", "delete-except"}:
        polarity = "not in" if operation == "delete-except" else "in"
        return f"delete large-community {polarity} {operand}"
    suffix = " additive" if operation == "add" else ""
    return f"set large-community {operand}{suffix}"
