"""Offline comparison of an election plan with selected show switch rows."""

from __future__ import annotations

import re
from pathlib import Path

from . import stack_election
from .model import ConfigError

LIMIT = 4096
HEADER = "Switch# Role Mac Address Priority Version State"
ROW = re.compile(
    r"\*? *([1-9]) (Master|Active|Standby|Member) "
    r"((?:[A-Fa-f0-9]{4}\.){2}[A-Fa-f0-9]{4}) "
    r"([1-9]|1[0-5]) (?:V?[0-9]{1,3}) Ready"
)


def read(path: Path) -> str:
    with path.open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ConfigError("Stack input too long")
    return raw.decode("ascii")


def _ready(profile, raw):
    if (
        not isinstance(raw, str)
        or len(raw) > LIMIT
        or re.search(r"[^\x20-\x7e\t\n]", raw.replace("\r\n", "\n"))
    ):
        raise ConfigError("Invalid switch table")
    lines = [" ".join(line.split()) for line in raw.splitlines()]
    if len(lines) < 3 or lines[0] != HEADER or not re.fullmatch("-{8,120}", lines[1]):
        raise ConfigError("Expected the show switch table header and separator")
    roles = {"ios": {"Master", "Member"}, "iosxe": {"Active", "Standby", "Member"}}[profile]
    leader = "Master" if profile == "ios" else "Active"
    members = {}
    addresses = set()
    markers = 0
    for line in lines[2:]:
        m = ROW.fullmatch(line)
        if not m or m[2] not in roles:
            raise ConfigError("Expected complete Ready rows for the selected family")
        number, role, mac, priority = int(m[1]), m[2], m[3].lower(), int(m[4])
        if number in members or number > (9 if profile == "ios" else 8):
            raise ConfigError("Duplicate or out-of-range stack member")
        if mac in addresses or int(mac[:2], 16) & 1 or mac == "0000.0000.0000":
            raise ConfigError("Duplicate or invalid stack member identity")
        addresses.add(mac)
        markers += int(line.startswith("*"))
        members[number] = {"priority": priority, "role": role}
    current = [v["role"] for v in members.values()]
    if current.count(leader) != 1 or current.count("Standby") > 1 or markers > 1:
        raise ConfigError("Ambiguous or incomplete stack role table")
    return members


def audit(profile: str, family: str, text: str, readback: str | None = None) -> dict:
    """Check requested members only. Omit addresses, version strings and raw device output."""
    plan = stack_election.parse(profile, family, text)
    result = {"plan": plan, "comparison": "unobserved", "requires_hardware_review": True}
    if readback is None:
        return result
    members = _ready(profile, readback)
    rows = []
    for entry in plan["member"]:
        number = entry["number"]
        observed = members.pop(number, None)
        match = observed is not None and observed["priority"] == entry["priority"]
        rows.append({"number": number, "observed": observed, "matches": match})
    result["members"] = rows
    result["additional_members"] = sorted(members)
    result["comparison"] = (
        "matching-priorities" if all(row["matches"] for row in rows) else "different"
    )
    return result
