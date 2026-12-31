"""Read and write the brace notation used by VyOS 'show configuration'."""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass, field

from .model import ConfigError
from .native import Statement, inspect
from .vyos_paths import _arities, _check_statement, _trie

# One node per line. Quotes keep spaces and braces in a value.
_LINE = re.compile(
    r"(?P<name>[a-zA-Z0-9_-]+)"
    r'(?:[ \t]+(?P<value>"(?:[^"\\]|\\["\\])*"|[^\s{}"\'\\;#]+))?'
    r"(?:[ \t]*(?P<block>\{[ \t]*\}?))?"
)
_FORBIDDEN = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u2028\u2029]")
_PLAIN = re.compile(r"[A-Za-z0-9_.:+/@%-]+")
_HEADER = re.compile(r"[a-zA-Z0-9_-]+[ \t]*\{[ \t]*\}?")


def is_tree(text):
    for line in text.splitlines():
        line = line.strip(" \t")
        if line and not line.startswith("//"):
            return bool(_HEADER.fullmatch(line))
    return False


def _require(ok, number):
    if not ok:
        raise ConfigError(f"Invalid or unsupported VyOS tree at line {number}")


def _value(raw, number):
    if raw.startswith('"'):
        value = re.sub(r'\\(["\\])', r"\1", raw[1:-1])
    else:
        _require(not raw.startswith(("//", "/*")), number)
        value = raw
    _require(value and "\t" not in value, number)
    return value


def _segment(node, name, value, number):
    """A tag consumes a key, a leaf consumes a value, and a flag consumes neither."""
    child = node.get("children", {}).get(name)
    _require(child is not None and not name.startswith("{"), number)
    keyed = child.get("children", {}).get("{key}")
    arities = _arities(child)
    needs_value = keyed is not None or bool(arities & {"value", "multi"})
    _require(needs_value == (value is not None), number)
    if keyed is not None:
        child = keyed
    return child, (name, value) if needs_value else (name,)


def _statement(number, path):
    fields = ("set", *path)
    _require(_check_statement(fields)[0], number)
    return Statement(number, (), shlex.join(fields), fields)


def statements(text):
    """Flatten complete paths while retaining the source line for each command."""
    text = text.replace("\r\n", "\n")
    if _FORBIDDEN.search(text):
        raise ConfigError("Unexpected control character in VyOS tree")
    # Each frame holds the schema node, complete path, opening line and child identities.
    stack = [(_trie(), (), 0, set())]
    for number, raw in enumerate(text.split("\n"), 1):
        line = raw.strip(" \t")
        if not line or line.startswith("//"):
            continue
        if line == "}":
            _require(len(stack) > 1, number)
            _, path, start, seen = stack.pop()
            if not seen:
                yield _statement(start, path)
            continue
        match = _LINE.fullmatch(line)
        _require(match, number)
        node, path, _, seen = stack[-1]
        value = match["value"]
        if value is not None:
            value = _value(value, number)
        child, segment = _segment(node, match["name"], value, number)
        identity = segment if "value" not in _arities(child) else segment[:1]
        _require(identity not in seen, number)
        # The NTP transport is a presence node in the Rosetta model. Its
        # enclosing block still enables it when a custom port is supplied.
        if not seen and path == ("service", "ntp", "ptp"):
            yield _statement(stack[-1][2], path)
        seen.add(identity)
        path = (*path, *segment)
        if block := match["block"]:
            _require(child.get("children"), number)
            if not block.endswith("}"):
                stack.append((child, path, number, set()))
                continue
        yield _statement(number, path)
    _require(len(stack) == 1, stack[-1][2])


def _token(value):
    if _PLAIN.fullmatch(value) and not value.startswith("//"):
        return value
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


@dataclass
class _Branch:
    children: dict = field(default_factory=dict)
    terminal: bool = False


def _emit(branch, indent=""):
    for segment, child in branch.children.items():
        header = indent + " ".join(_token(token) for token in segment)
        if child is None:
            yield header
        else:
            yield header + " {"
            yield from _emit(child, indent + "    ")
            yield indent + "}"


def _from_commands(text: str) -> str:
    """Group set paths using the pinned schema. Never guess a tag from token count."""
    if is_tree(text):
        raise ConfigError("Expected VyOS set commands")
    root = _Branch()
    for statement in inspect("vyos", text).statements:
        number, fields = statement.index, statement.fields
        _require(fields[0] == "set" and _check_statement(fields)[0], number)
        node, branch, offset = _trie(), root, 1
        while offset < len(fields):
            name = fields[offset]
            child = node.get("children", {}).get(name)
            _require(child, number)
            arities = _arities(child)
            keyed = "{key}" in child.get("children", {})
            value = None
            if keyed or arities & {"value", "multi"}:
                _require(offset + 1 < len(fields), number)
                value = fields[offset + 1]
            node, segment = _segment(node, name, value, number)
            offset += len(segment)
            if arities:
                _require(offset == len(fields) and segment not in branch.children, number)
                branch.children[segment] = None
            else:
                branch = branch.children.setdefault(segment, _Branch())
                if offset == len(fields):
                    _require(not branch.terminal, number)
                    branch.terminal = True
    if not root.children:
        raise ConfigError("Expected VyOS set commands")
    return "".join(line + "\n" for line in _emit(root))


def render(candidate: dict) -> str:
    """Render a typed device as a configuration fragment and recheck its meaning."""
    from .parsers import parse
    from .render import normalized, translate

    result = _from_commands(translate("vyos", candidate))
    if normalized(parse("vyos", result)) != normalized(candidate):
        raise ConfigError("Cannot represent candidate as a VyOS tree without information loss")
    return result
