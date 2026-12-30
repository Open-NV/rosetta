"""Offline action plan for Cisco Catalyst stack-member election priority.

This action is separate from persistent switch provisioning and VSS settings.
It only renders the documented `switch <member> priority <value>` command;
callers are responsible for placing it in the family-specific command mode.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from .model import ConfigError

_FAMILIES = {
    "catalyst-3750x": {"profile": "ios", "mode": "global-configuration", "members": (1, 9)},
    "catalyst-9300": {"profile": "iosxe", "mode": "privileged-exec", "members": (1, 8)},
}
_COMMAND = re.compile(r"switch[ \t]+([1-9])[ \t]+priority[ \t]+([1-9][0-9]?)", re.ASCII)


def _fail(message="Invalid or unsupported Catalyst stack election action"):
    raise ConfigError(message) from None


def _spec(profile: str, family: str) -> dict:
    if not isinstance(family, str) or family not in _FAMILIES:
        _fail("Unsupported Catalyst stack family")
    spec = _FAMILIES[family]
    if profile != spec["profile"]:
        _fail("Stack election profile does not match the Catalyst family")
    return spec


@lru_cache(maxsize=1)
def _schema() -> DataModel:
    folder = Path(__file__).with_name("yang")
    return DataModel.from_file(str(folder / "catalyst-election-library.json"), [str(folder)])


def validate(data: dict) -> None:
    """Validate an ordered, typed stack-election action plan."""
    if not isinstance(data, dict) or set(data) != {"profile", "family", "mode", "member"}:
        _fail("Expected exact stack election plan fields")
    spec = _spec(data["profile"], data["family"])
    if data["mode"] != spec["mode"]:
        _fail("Stack election command mode does not match the Catalyst family")
    members = data["member"]
    if not isinstance(members, list) or not members:
        _fail("Expected one or more stack-member priority actions")
    seen = set()
    low, high = spec["members"]
    for row in members:
        if not isinstance(row, dict) or set(row) != {"number", "priority"}:
            _fail("Expected exact member number and priority fields")
        number, priority = row["number"], row["priority"]
        if type(number) is not int or not low <= number <= high:
            _fail(f"Stack member number is outside {low}..{high} for {data['family']}")
        if type(priority) is not int or not 1 <= priority <= 15:
            _fail("Stack priority is outside 1..15")
        if number in seen:
            _fail("Duplicate stack member priority action")
        seen.add(number)
    try:
        node = _schema().from_raw({"opennv-catalyst-election:plan": data})
        node.validate(ctype=ContentType.config)
    except YangsonException:
        _fail("Invalid Catalyst election plan")


def parse(profile: str, family: str, text: str) -> dict:
    """Parse one or more strict stack election commands in input order."""
    spec = _spec(profile, family)
    if (
        not isinstance(text, str)
        or not text.strip()
        or len(text) > 4096
        or re.search(r"[^\x20-\x7e\t\n]", text.replace("\r\n", "\n"))
    ):
        _fail("Expected stack election command text")
    rows = []
    for line in text.splitlines():
        if not line.strip():
            _fail("Blank lines are not valid stack election actions")
        match = _COMMAND.fullmatch(line.strip())
        if not match:
            _fail("Expected only `switch <member> priority <1..15>` commands")
        rows.append({"number": int(match[1]), "priority": int(match[2])})
    data = {"profile": profile, "family": family, "mode": spec["mode"], "member": rows}
    validate(data)
    return data


def render(data: dict) -> str:
    """Render canonical commands with a terminal newline."""
    validate(data)
    return "".join(f"switch {row['number']} priority {row['priority']}\n" for row in data["member"])
