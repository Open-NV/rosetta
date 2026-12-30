"""Bounded EOS custom-role definitions (no user or default-role management)."""

from __future__ import annotations

import re

from .model import ConfigError
from .native import Statement

PROFILE = "eos"
PROFILES = {PROFILE}
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,31}\Z", re.ASCII)
_REGEX_CHARS = re.compile(r"[A-Za-z0-9_ /,.|()?*+{}\[\]\\^$-]+\Z", re.ASCII)
_MODE_REGEX_CHARS = re.compile(r"[A-Za-z0-9_/,.|()?*+{}\[\]\\^$-]+\Z", re.ASCII)
_MODE_META = re.compile(r"[|()?*+{}\[\]\\^$]")
_RULE = re.compile(
    r"(?:(?P<sequence>[0-9]{1,3}) )?(?P<action>permit|deny) "
    r"(?:(?:mode (?P<mode>exec|config|config-all|[A-Za-z0-9_/,.|()?*+{}\[\]\\^$-]{1,64})) )?"
    r"command (?P<command>.+)\Z",
    re.ASCII,
)


def _fail(message="Invalid or unsupported EOS custom-role definition"):
    raise ConfigError(message) from None


def _check_structure(value):
    """Screen balanced expressions without running the operator's pattern."""
    depth = 0
    atom = False
    complete = False
    i = 0
    while i < len(value):
        c = value[i]
        i += 1
        if c == "\\":
            if i == len(value):
                _fail("Dangling escape in EOS role expression")
            i += 1
        elif c == "[":
            match = re.compile(r"\^?(?:\\.|[^\[\]\\])+\]").match(value, i)
            if not match or match[0] == "^]":
                _fail("Unsupported EOS role character class")
            i = match.end()
        elif c == "(":
            depth += 1
            atom = complete = False
            continue
        elif c == ")":
            if not depth or not complete:
                _fail("Invalid EOS role group")
            depth -= 1
        elif c == "|":
            if not complete:
                _fail("Empty EOS role alternative")
            atom = complete = False
            continue
        elif c in "*+?{":
            if not atom:
                _fail("Misplaced EOS role repetition")
            if c == "{":
                count = re.compile(r"([0-9]{1,3})(?:,([0-9]{0,3}))?\}").match(value, i)
                if not count or (count[2] and int(count[2]) < int(count[1])):
                    _fail("Invalid EOS role repetition range")
                i = count.end()
            atom = False
            continue
        elif c in "]}":
            _fail("Unmatched EOS role expression delimiter")
        elif c in "^$":
            atom = False
            complete = True
            continue
        atom = complete = True
    if depth or not complete:
        _fail("Incomplete EOS role expression")


def _pattern(value, label):
    if (
        not isinstance(value, str)
        or not value
        or len(value) > 256
        or value.strip() != value
        or not value.isprintable()
        or not _REGEX_CHARS.fullmatch(value)
        or ";" in value
    ):
        _fail(f"Invalid EOS role {label} expression")
    _check_structure(value)
    return value


def validate(data):
    if not isinstance(data, dict) or set(data) != {"profile", "role"}:
        _fail("Expected an EOS custom-role profile")
    if data["profile"] != PROFILE:
        _fail("EOS custom-role profile mismatch")
    roles = data["role"]
    if not isinstance(roles, list) or not roles:
        _fail("Expected at least one custom role")
    seen_roles = set()
    for role in roles:
        if not isinstance(role, dict) or set(role) != {"name", "rule"}:
            _fail("Invalid EOS custom role")
        name = role["name"]
        if not isinstance(name, str) or not _NAME.fullmatch(name):
            _fail("Invalid EOS role name")
        if name in {"network-admin", "network-operator"} or name in seen_roles:
            _fail("Duplicate or built-in EOS role name")
        seen_roles.add(name)
        rules = role["rule"]
        if not isinstance(rules, list) or not rules:
            _fail("Expected at least one EOS role rule")
        prior = 0
        for rule in rules:
            if not isinstance(rule, dict) or set(rule) - {
                "sequence",
                "action",
                "mode",
                "mode-regex",
                "command",
            }:
                _fail("Invalid EOS role rule")
            if (
                "sequence" not in rule
                or type(rule["sequence"]) is not int
                or not 1 <= rule["sequence"] <= 256
            ):
                _fail("EOS role sequence must be between 1 and 256")
            if rule["sequence"] <= prior:
                _fail("EOS role rules must be uniquely ordered by sequence")
            prior = rule["sequence"]
            if rule.get("action") not in ("permit", "deny"):
                _fail("Invalid EOS role action")
            if "mode" in rule and "mode-regex" in rule:
                _fail("EOS role rule needs exactly one mode selector")
            if "mode" in rule and rule["mode"] not in ("exec", "config", "config-all"):
                _fail("Unsupported EOS role mode")
            if "mode-regex" in rule:
                _pattern(rule["mode-regex"], "mode")
                if (
                    not _MODE_META.search(rule["mode-regex"])
                    or len(rule["mode-regex"]) > 64
                    or not _MODE_REGEX_CHARS.fullmatch(rule["mode-regex"])
                ):
                    _fail("Invalid EOS role mode expression")
            _pattern(rule.get("command"), "command")
    return data


class Projection:
    """Consume EOS role declarations and their permit/deny rule rows."""

    def __init__(self, profile=PROFILE):
        if profile != PROFILE:
            _fail("EOS custom-role profile mismatch")
        self.roles = []
        self.current = None

    def consume(self, statement: Statement) -> bool:
        if not isinstance(statement, Statement):
            return False
        line, parents = statement.command, statement.parents
        if not parents and line.startswith("role "):
            name = line[5:]
            if not _NAME.fullmatch(name) or name in {"network-admin", "network-operator"}:
                _fail("Invalid or built-in EOS role name")
            if any(row["name"] == name for row in self.roles):
                _fail("Duplicate EOS role declaration")
            self.current = {"name": name, "rule": []}
            self.roles.append(self.current)
            return True
        if parents and parents[0].startswith("role "):
            name = parents[0][5:]
            if self.current is None or self.current["name"] != name:
                _fail("Ambiguous EOS role scope")
            if len(parents) != 1:
                _fail("Unsupported nested EOS role statement")
            match = _RULE.fullmatch(line)
            if not match:
                _fail("Unsupported EOS role rule syntax")
            sequence = (
                int(match["sequence"])
                if match["sequence"]
                else (self.current["rule"][-1]["sequence"] + 10 if self.current["rule"] else 10)
            )
            mode = match["mode"]
            rule = {
                "sequence": sequence,
                "action": match["action"],
                "command": match["command"],
            }
            if mode:
                if mode in {"exec", "config", "config-all"}:
                    rule["mode"] = mode
                elif _MODE_META.search(mode):
                    rule["mode-regex"] = mode
                else:
                    _fail("Unsupported EOS role mode")
            self.current["rule"].append(rule)
            return True
        if not parents and (line == "role" or line.startswith(("no role ", "default role "))):
            _fail("Only positive custom-role definitions are modeled")
        return False

    def data(self):
        if not self.roles:
            return None
        result = {"profile": PROFILE, "role": self.roles}
        validate(result)
        return result


def render(profile, data):
    if profile != PROFILE:
        _fail("EOS custom-role profile mismatch")
    validate(data)
    lines = []
    for role in data["role"]:
        lines.append(f"role {role['name']}")
        for rule in role["rule"]:
            mode = rule.get("mode", rule.get("mode-regex"))
            mode_text = f"mode {mode} " if mode else ""
            lines.append(
                f"   {rule['sequence']} {rule['action']} {mode_text}command {rule['command']}"
            )
    return "\n".join(lines) + "\n"
