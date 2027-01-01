"""Ordered IOS XR destination tests with a single disposition per branch."""

import re

from .model import ConfigError

FILTER = "destination-filter"
BRANCH = "destination-branch"
REF = "prefix-set-ref"
DISPOSITIONS = {"pass", "drop"}


def attach(row, branches, otherwise):
    """Keep the established representation for a single pass with an explicit drop."""
    if len(branches) == 1 and branches[0]["disposition"] == "pass" and otherwise == "drop":
        row[REF] = branches[0][REF]
    else:
        row[FILTER] = {BRANCH: branches, "otherwise": otherwise}


def validate(row):
    if FILTER not in row:
        return
    if set(row) != {"name", FILTER}:
        raise ConfigError("An ordered XR destination filter cannot carry other actions")
    block = row[FILTER]
    branches = block[BRANCH]
    for position, item in enumerate(branches, 1):
        if item["position"] != position:
            raise ConfigError("Expected contiguous IOS XR destination branches in evaluation order")
    if len(branches) == 1 and branches[0]["disposition"] == "pass" and block["otherwise"] == "drop":
        raise ConfigError("Use prefix-set-ref for a single pass with an explicit drop")


def advance(row, phase, cmd):
    """Consume a pure if/elseif chain separately from XR policies that set attributes."""
    if phase == "actions" and row.keys() == {"name", REF} and cmd in DISPOSITIONS:
        row[FILTER] = {BRANCH: [{"position": 1, REF: row.pop(REF), "disposition": cmd}]}
        return "next-branch"
    if phase not in {"next-branch", "disposition", "fallback", "close-filter"}:
        return None
    block = row[FILTER]
    branches = block[BRANCH]
    if phase == "next-branch":
        if match := re.fullmatch(r"elseif destination in (\S+) then", cmd):
            branches.append({"position": len(branches) + 1, REF: match[1]})
            return "disposition"
        if cmd == "else":
            return "fallback"
    if phase == "disposition" and cmd in DISPOSITIONS:
        branches[-1]["disposition"] = cmd
        return "next-branch"
    if phase == "fallback" and cmd in DISPOSITIONS:
        block["otherwise"] = cmd
        return "close-filter"
    if phase in {"next-branch", "close-filter"} and cmd == "endif":
        del row[FILTER]
        attach(row, branches, block.get("otherwise", "implicit-drop"))
        return "end-policy"
    raise ConfigError("Expected an ordered IOS XR destination condition and pass or drop")


def render(block):
    for position, branch in enumerate(block[BRANCH], 1):
        keyword = "if" if position == 1 else "elseif"
        yield f" {keyword} destination in {branch[REF]} then"
        yield "  " + branch["disposition"]
    if block["otherwise"] != "implicit-drop":
        yield " else"
        yield "  " + block["otherwise"]
    yield " endif"
