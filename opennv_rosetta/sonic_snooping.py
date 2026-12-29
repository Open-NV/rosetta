"""Ordered Supermicro Enterprise Advanced SONiC IGMP snooping CLI edits.

This optional model is separate from the community CONFIG_DB parser.
Nothing in this module connects to or changes a switch.
"""

from __future__ import annotations

import json
import re
from copy import deepcopy
from functools import lru_cache
from ipaddress import IPv4Address
from pathlib import Path

from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from .model import ConfigError

ROOT = "opennv-sonic-snooping:igmp-snooping"
PROFILE = "supermicro-enterprise-advanced"
NUMBERS = {
    "query-interval": "query-interval-s",
    "last-member-query-interval": "last-member-interval-ms",
    "query-max-response-time": "max-response-s",
    "version": "version",
}
PREFIX = "ip igmp snooping"


def _require(ok):
    if not ok:
        raise ConfigError("Invalid Supermicro VLAN IGMP snooping edit")


@lru_cache(maxsize=1)
def _schema():
    folder = Path(__file__).with_name("yang")
    return DataModel.from_file(str(folder / "snooping-library.json"), [str(folder)])


def _command(line, position):
    remove = line.startswith("no ")
    text = line.removeprefix("no ")
    _require(text == PREFIX or text.startswith(PREFIX + " "))
    tokens = text.split()[3:]
    kind = tokens[0] if tokens else "snooping"
    row = {"position": position, "operation": "remove" if remove else "set", "kind": kind}
    if kind in NUMBERS and not remove:
        _require(len(tokens) == 2 and re.fullmatch(r"[1-9][0-9]{0,4}", tokens[1]))
        row[NUMBERS[kind]] = int(tokens[1])
    elif kind == "static-group":
        _require(len(tokens) == 4 and tokens[2] == "interface")
        row.update(group=tokens[1], interface=tokens[3])
    elif kind == "mrouter":
        _require(len(tokens) == 3 and tokens[1] == "interface")
        row["interface"] = tokens[2]
    else:
        _require(
            not tokens
            or (len(tokens) == 1 and (kind in {"querier", "fast-leave"} or kind in NUMBERS))
        )
    return row


def parse(text: str) -> dict:
    """Project individual VLAN scopes. Indentation separates commands from headings."""
    _require(isinstance(text, str) and text.isascii() and 0 < len(text) <= 1_048_576)
    text = text.replace("\r\n", "\n")
    _require(not re.search(r"[^\n\x20-\x7e]", text))
    vlans = []
    indent = None
    open_scope = False
    for raw in text.splitlines():
        if not raw.strip():
            continue
        if raw.strip() == "!":
            open_scope = False
            continue
        if raw.startswith(" "):
            _require(open_scope)
            width = len(raw) - len(raw.lstrip())
            _require(indent is None or indent == width)
            indent = width
            commands = vlans[-1]["command"]
            commands.append(_command(" ".join(raw.split()), len(commands) + 1))
        else:
            header = re.fullmatch(r"interface +Vlan +([1-9][0-9]{0,3})", raw.rstrip())
            _require(header)
            vlans.append({"id": int(header[1]), "command": []})
            open_scope = True
            indent = None
    return validate({ROOT: {"profile": PROFILE, "vlan": vlans}})


def validate(candidate: dict) -> dict:
    """Validate the serializable YANG representation and scoped edit keys."""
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
        raise ConfigError("Invalid Supermicro IGMP snooping YANG data") from None
    for vlan in checked[ROOT]["vlan"]:
        seen = set()
        for pos, row in enumerate(vlan["command"], 1):
            _require(pos == row["position"])
            identity = (row["kind"], row.get("interface"), row.get("group"))
            _require(identity not in seen)
            seen.add(identity)
            if row["kind"] == "snooping" and row["operation"] == "remove":
                _require(len(vlan["command"]) == 1)
            if "group" in row:
                try:
                    group = IPv4Address(row["group"])
                except ValueError:
                    raise ConfigError("Invalid IPv4 snooping group") from None
                _require(group.is_multicast and str(group) == row["group"])
    return checked


def render(candidate: dict) -> str:
    """Emit the selected distribution CLI. Omitted settings stay omitted."""
    result = []
    for vlan in validate(candidate)[ROOT]["vlan"]:
        result.append(f"interface Vlan {vlan['id']}")
        for row in vlan["command"]:
            kind = row["kind"]
            command = ["no"] if row["operation"] == "remove" else []
            command.append(PREFIX)
            if kind != "snooping":
                command.append(kind)
            if kind in NUMBERS and row["operation"] == "set":
                command.append(str(row[NUMBERS[kind]]))
            if "group" in row:
                command.append(row["group"])
            if "interface" in row:
                command.extend(["interface", row["interface"]])
            result.append(" " + " ".join(command))
    return "\n".join(result) + "\n"
