"""Offline typed AsterNOS Enterprise v6 QinQ CLI subset.

This is a distribution-specific command model, separate from community SONiC
CONFIG_DB. It does not qualify a release, SKU, port or forwarding behavior.
"""

from __future__ import annotations

import json
import re
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from .model import ConfigError

ROOT = "opennv-sonic-asternos-qinq:qinq"
PROFILE = "asternos-enterprise-v6"
_HEADER = re.compile(r"interface ethernet ([1-9][0-9]{0,3})\Z")
_PORT = re.compile(r"Ethernet[1-9][0-9]{0,3}\Z")
_VLAN = re.compile(r"(?:[1-9][0-9]{0,2}|[1-3][0-9]{3}|40(?:[0-8][0-9]|9[0-4]))\Z")
_MAX_TEXT = 65536
_MAX_INTERFACES = 64
_MAX_RULES = 128
_TPIDS = {"0x8100", "0x88a8"}


def _require(ok: bool) -> None:
    if not ok:
        raise ConfigError("Invalid AsterNOS Enterprise v6 QinQ configuration")


@lru_cache(maxsize=1)
def _schema() -> DataModel:
    folder = Path(__file__).with_name("yang")
    return DataModel.from_file(str(folder / "asternos-qinq-library.json"), [str(folder)])


def validate(candidate: object) -> dict:
    """Validate the exact local model, YANG shape and command combinations."""
    _require(isinstance(candidate, dict) and set(candidate) == {ROOT})
    try:
        node = _schema().from_raw(deepcopy(candidate))
        node.validate(ctype=ContentType.config)
        checked = node.raw_value()
        _require(json.dumps(checked, sort_keys=True) == json.dumps(candidate, sort_keys=True))
    except (
        YangsonException,
        TypeError,
        AttributeError,
        ValueError,
        KeyError,
        IndexError,
        RecursionError,
    ):
        raise ConfigError("Invalid AsterNOS Enterprise v6 QinQ YANG data") from None

    data = checked[ROOT]
    _require(data["profile"] == PROFILE)
    rows = data["interface"]
    _require(isinstance(rows, list) and 0 < len(rows) <= _MAX_INTERFACES)
    names: set[str] = set()
    rules_total = 0
    for row in rows:
        _require(isinstance(row, dict))
        name = row["name"]
        _require(_PORT.fullmatch(name) is not None and name not in names)
        names.add(name)
        if "protocol" in row:
            _require(row["protocol"] in _TPIDS and row.get("reset-protocol") is not True)
        if "reset-protocol" in row:
            _require(row["reset-protocol"] is True and "protocol" not in row)
        if "basic-enabled" in row:
            _require(row["basic-enabled"] is True)
        rules = row.get("stack-rule", [])
        clears = row.get("clear-stack", [])
        _require(isinstance(rules, list) and isinstance(clears, list))
        _require(("stack-rule" not in row or rules) and ("clear-stack" not in row or clears))
        _require(all(mode in {"tagged", "untagged"} for mode in clears))
        _require(len(clears) == len(set(clears)))
        rule_keys: set[tuple[str, int]] = set()
        for rule in rules:
            _require(isinstance(rule, dict))
            key = (rule["mode"], rule["vlan-id"])
            _require(key not in rule_keys and rule["mode"] not in clears)
            rule_keys.add(key)
            _require(1 <= rule["vlan-id"] <= 4094 and 1 <= rule["stack-id"] <= 4094)
            _require("remark-dot1p" not in rule or 0 <= rule["remark-dot1p"] <= 7)
            _require("remark-tc" not in rule or 0 <= rule["remark-tc"] <= 7)
        rules_total += len(rules)
        _require(not (row.get("basic-enabled") is True and rules))
        _require(
            any(
                k in row
                for k in (
                    "protocol",
                    "reset-protocol",
                    "basic-enabled",
                    "stack-rule",
                    "clear-stack",
                )
            )
        )
    _require(rules_total <= _MAX_RULES)
    return checked


def parse(text: str) -> dict:
    """Parse only the documented Enterprise v6 QinQ command forms."""
    _require(isinstance(text, str) and text.isascii() and 0 < len(text) <= _MAX_TEXT)
    text = text.replace("\r\n", "\n")
    _require("\r" not in text and not re.search(r"[^\x0a\x20-\x7e]", text))
    lines = text.splitlines()
    _require(lines and all(lines))
    interfaces: list[dict] = []
    seen: set[str] = set()
    current: dict | None = None
    for line in lines:
        if current is None:
            match = _HEADER.fullmatch(line)
            _require(match is not None and len(interfaces) < _MAX_INTERFACES)
            name = "Ethernet" + match[1]
            _require(name not in seen)
            seen.add(name)
            current = {"name": name}
            interfaces.append(current)
            continue
        if line == " exit":
            current = None
        elif line == " no qinq protocol":
            _require("protocol" not in current and "reset-protocol" not in current)
            current["reset-protocol"] = True
        elif line == " qinq enable":
            _require("basic-enabled" not in current)
            current["basic-enabled"] = True
        elif line.startswith(" qinq protocol "):
            value = line.removeprefix(" qinq protocol ")
            _require(
                value in _TPIDS and "protocol" not in current and "reset-protocol" not in current
            )
            current["protocol"] = value
        elif line in {" no vlan-stack tagged", " no vlan-stack untagged"}:
            mode = line.removeprefix(" no vlan-stack ")
            clears = current.setdefault("clear-stack", [])
            _require(
                mode not in clears
                and not any(rule["mode"] == mode for rule in current.get("stack-rule", []))
            )
            clears.append(mode)
        else:
            match = re.fullmatch(
                r" vlan-stack (tagged|untagged) ([0-9]+) ([0-9]+)"
                r"(?: remark-dot1p ([0-9]+))?(?: remark-tc ([0-9]+))?",
                line,
            )
            _require(match is not None)
            mode, vlan, stack, dot1p, tc = match.groups()
            _require(_VLAN.fullmatch(vlan) is not None and _VLAN.fullmatch(stack) is not None)
            rule = {"mode": mode, "vlan-id": int(vlan), "stack-id": int(stack)}
            if dot1p is not None:
                rule["remark-dot1p"] = int(dot1p)
            if tc is not None:
                rule["remark-tc"] = int(tc)
            rules = current.setdefault("stack-rule", [])
            _require(len(rules) < _MAX_RULES)
            rules.append(rule)
        if current is None and line != " exit":
            raise ConfigError("Invalid AsterNOS Enterprise v6 QinQ configuration")
    _require(current is None)
    return validate({ROOT: {"profile": PROFILE, "interface": interfaces}})


def render(candidate: object) -> str:
    """Render canonical CLI in documented interface command order."""
    data = validate(candidate)[ROOT]
    result: list[str] = []
    for row in data["interface"]:
        result.append(f"interface ethernet {row['name'].removeprefix('Ethernet')}")
        if "protocol" in row:
            result.append(f" qinq protocol {row['protocol']}")
        if row.get("reset-protocol") is True:
            result.append(" no qinq protocol")
        if row.get("basic-enabled") is True:
            result.append(" qinq enable")
        for rule in row.get("stack-rule", []):
            line = f" vlan-stack {rule['mode']} {rule['vlan-id']} {rule['stack-id']}"
            if "remark-dot1p" in rule:
                line += f" remark-dot1p {rule['remark-dot1p']}"
            if "remark-tc" in rule:
                line += f" remark-tc {rule['remark-tc']}"
            result.append(line)
        for mode in row.get("clear-stack", []):
            result.append(f" no vlan-stack {mode}")
        result.append(" exit")
    return "\n".join(result) + "\n"
