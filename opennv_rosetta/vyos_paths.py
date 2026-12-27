"""Release-pinned VyOS CLI path and arity checks, without configuration execution."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect

MODEL_PATH = Path(__file__).with_name("yang") / "vyos-paths.json"


@dataclass(frozen=True)
class CommandResult:
    """Sanitized validation outcome for one parsed set/delete statement."""

    index: int
    operation: str
    valid: bool
    code: str | None = None


@dataclass(frozen=True)
class ValidationResult:
    """Whole-file results; no command text or supplied values are retained."""

    commands: tuple[CommandResult, ...]

    @property
    def valid(self) -> bool:
        return all(command.valid for command in self.commands)

    @property
    def errors(self) -> tuple[CommandResult, ...]:
        return tuple(command for command in self.commands if not command.valid)


@lru_cache(maxsize=1)
def _trie() -> dict[str, Any]:
    try:
        document = json.loads(MODEL_PATH.read_text(encoding="utf-8"))
        trie = document["trie"]
        if not isinstance(trie, dict) or not isinstance(trie.get("children"), dict):
            raise ValueError
        return trie
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
        raise ConfigError("VyOS path model is unavailable or invalid") from None


def _arities(node: dict[str, Any]) -> frozenset[str]:
    value = node.get("arity", ())
    if isinstance(value, str):
        return frozenset((value,))
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return frozenset(value)
    return frozenset()


def _node_outcome(node: dict[str, Any], remaining: int, operation: str) -> str | None:
    """Return a sanitized result code for a command ending at this trie node."""
    arities = _arities(node)
    if remaining == 0:
        if operation == "delete":
            return None
        if "flag" in arities:
            return None
        if "value" in arities or "multi" in arities:
            return "missing_value"
        if node.get("children"):
            return None
        return "unknown_path"

    if "value" in arities or "multi" in arities:
        if remaining == 1:
            return None
        return "unexpected_value"
    if "flag" in arities:
        return "unexpected_value"
    if operation == "delete" and node.get("children"):
        return "unknown_path"
    return "unknown_path"


def _match(
    node: dict[str, Any], words: tuple[str, ...], offset: int, operation: str
) -> list[str | None]:
    results: list[str | None] = []
    remaining = len(words) - offset
    if offset == len(words):
        results.append(_node_outcome(node, 0, operation))
        return results

    # Exact node names take precedence in normal command trees, but retain key
    # alternatives as well so the extracted grammar remains data-driven.
    children = node.get("children", {})
    token = words[offset]
    for candidate in (token, "{key}", "{id}"):
        child = children.get(candidate)
        if child is not None:
            results.extend(_match(child, words, offset + 1, operation))

    # A terminal leaf consumes one following CLI value. A flag consumes none.
    arities = _arities(node)
    if arities:
        if remaining == 1 and "choices" in node and words[offset] not in node["choices"]:
            results.append("invalid_value")
        else:
            results.append(_node_outcome(node, remaining, operation))
    elif operation == "delete" and not children:
        results.append("unknown_path")
    return results


def _check_statement(words: tuple[str, ...]) -> tuple[bool, str | None]:
    operation = words[0]
    path = words[1:]
    if not path:
        return False, "missing_path"
    outcomes = _match(_trie(), path, 0, operation)
    if not outcomes:
        return False, "unknown_path"
    if None in outcomes:
        return True, None
    # Prefer arity-specific diagnostics where a valid path prefix was found.
    if "invalid_value" in outcomes:
        return False, "invalid_value"
    if "missing_value" in outcomes:
        return False, "missing_value"
    if "unexpected_value" in outcomes:
        return False, "unexpected_value"
    return False, "unknown_path"


def validate(text: str) -> ValidationResult:
    """Check native VyOS paths and leaf arity using the pinned model index.

    Quoting and command tokenization are delegated to ``native.inspect``.
    Errors contain only a statement number and a code, never the input line or
    supplied values. Only literal alternatives from simple constraints are checked. Dynamic
    validators, dependencies and most value semantics require a device.
    """
    try:
        snapshot = inspect("vyos", text)
    except ConfigError:
        raise ConfigError("Invalid VyOS command text") from None

    results = []
    for statement in snapshot.statements:
        words = statement.fields
        valid, code = _check_statement(words)
        results.append(CommandResult(statement.index, words[0], valid, code))
    return ValidationResult(tuple(results))


def require_valid(text: str) -> ValidationResult:
    """Return results or raise a safe error identifying the first bad command."""
    result = validate(text)
    if not result.valid:
        first = result.errors[0]
        raise ConfigError(f"Invalid VyOS command {first.index}: {first.code}") from None
    return result
