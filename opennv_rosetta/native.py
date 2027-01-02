"""Native syntax inspection is deliberately separate from semantic translation."""

from __future__ import annotations

import json
import re
import shlex
from dataclasses import dataclass
from typing import Any

from .model import PLATFORMS, ConfigError


def unique(items):
    result = {}
    for k, v in items:
        if k in result:
            raise ConfigError("Duplicate JSON member")
        result[k] = v
    return result


def decode_json(text):
    def reject(_):
        raise ConfigError("Non-finite JSON value")

    try:
        return json.loads(text, object_pairs_hook=unique, parse_constant=reject)
    except (ValueError, RecursionError):
        raise ConfigError("Invalid JSON") from None


@dataclass(frozen=True)
class Statement:
    """One command with all indentation ancestors, or a CONFIG_DB row."""

    index: int
    parents: tuple[str, ...]
    command: str
    fields: Any = None


@dataclass(frozen=True)
class Snapshot:
    """Original text plus ordered syntax. This may include secrets, keep it private."""

    platform: str
    source: str
    statements: tuple[Statement, ...]

    def native(self):
        return self.source


def inspect(platform, text):
    if platform not in PLATFORMS:
        raise ConfigError("Unknown platform")
    if not isinstance(text, str) or "\x00" in text:
        raise ConfigError("Expected text without NULs")
    # splitlines() treats several controls as line boundaries. Only LF and
    # CRLF delimit EOS commands and literal banner lines in this projection.
    if platform == "eos" and re.search(r"[\v\f\x1c-\x1e\x85\u2028\u2029]|\r(?!\n)", text):
        raise ConfigError("Unexpected EOS line separator")
    if platform == "vyos":
        from . import vyos_tree

        if vyos_tree.is_tree(text):
            return Snapshot(platform, text, tuple(vyos_tree.statements(text)))
    if platform == "sonic":
        data = decode_json(text)
        if not isinstance(data, dict):
            raise ConfigError("Expected CONFIG_DB object")
        entries = []
        for table, rows in data.items():
            if not table or not isinstance(rows, dict):
                raise ConfigError("Invalid CONFIG_DB table")
            if not rows:
                entries.append(Statement(len(entries) + 1, (table,), "", {}))
            for key, fields in rows.items():
                if not key or not isinstance(fields, dict):
                    raise ConfigError("Invalid CONFIG_DB row")
                entries.append(Statement(len(entries) + 1, (table,), key, fields))
        return Snapshot(platform, text, tuple(entries))
    statements = []
    stack = []
    banner = None
    eos_body = None
    for i, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if eos_body is not None:
            if raw == "EOF":
                original = statements[-1]
                statements[-1] = Statement(
                    original.index, original.parents, original.command, tuple(eos_body)
                )
                eos_body = None
            else:
                eos_body.append(raw)
            continue
        if banner is not None:
            if banner in raw:
                banner = None
            continue
        if not line:
            continue
        if platform == "vyos":
            if line.startswith("#"):
                continue
            try:
                words = shlex.split(line, comments=False)
            except ValueError:
                raise ConfigError(f"Invalid quoting at line {i}") from None
            if len(words) < 2 or words[0] not in {"set", "delete"}:
                raise ConfigError(f"Expected VyOS set/delete at line {i}")
            statements.append(Statement(i, (), line, tuple(words)))
            continue
        indent = len(raw.expandtabs(8)) - len(raw.expandtabs(8).lstrip())
        # IOS may align a submode exit with its header. In that form the
        # indentation walk already closes the submode, leaving router lisp open.
        closing_lisp_child = (
            line == "exit"
            and platform == "ios"
            and len(stack) >= 2
            and stack[0][1] == "router lisp"
            and stack[1][0] == indent
            and stack[1][1].startswith(("site ", "locator-set ", "eid-table "))
        )
        while stack and stack[-1][0] >= indent:
            stack.pop()
        if line.startswith("!"):
            continue
        if line == "exit":
            if stack and not closing_lisp_child:
                stack.pop()
            continue
        if line == "end":
            stack.clear()
            continue
        if len(stack) > 128:
            raise ConfigError(f"Excessive CLI nesting at line {i}")
        statements.append(Statement(i, tuple(s for _, s in stack), line))
        match = re.fullmatch(r"banner\s+\S+\s+(\^.|.)(.*)", line)
        if platform == "eos" and line in ("banner motd", "banner login"):
            eos_body = []
        elif platform != "iosxe_sdwan" and match and match[1] not in match[2]:
            banner = match[1]
        stack.append((indent, line))
    if banner is not None or eos_body is not None:
        raise ConfigError("Unterminated banner")
    return Snapshot(platform, text, tuple(statements))
