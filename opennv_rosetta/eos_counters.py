"""Typed projection for EOS IPv4/IPv6 routed Layer 3 counters."""

from __future__ import annotations

import re

from .model import ConfigError

KEY = "eos-counters"
PROFILES = {"eos"}
COMMAND = re.compile(r"(?:(no) )?hardware counter feature ip (in|out) layer3")


def _require(ok: bool, message: str = "Invalid or unsupported EOS counter configuration") -> None:
    if not ok:
        raise ConfigError(message)


class Projection:
    def __init__(self, profile: str):
        _require(isinstance(profile, str) and profile in PROFILES, "EOS counters require EOS")
        self.profile = profile
        self.ip_layer3 = []
        self.directions = set()

    def consume(self, statement) -> bool:
        command = statement.command
        parents = statement.parents
        is_target = (
            command.startswith("hardware counter feature ip")
            or command.startswith("no hardware counter feature ip")
            or command.startswith("default hardware counter feature ip")
        )
        if not is_target:
            return False
        _require(not parents, "EOS IP Layer 3 counter commands are global")
        match = COMMAND.fullmatch(command)
        _require(match is not None)
        direction = match[2]
        _require(direction not in self.directions, "Repeated EOS IP Layer 3 counter direction")
        self.directions.add(direction)
        self.ip_layer3.append({"direction": direction, "enabled": match[1] is None})
        return True

    def data(self):
        if not self.ip_layer3:
            return None
        data = {"profile": self.profile, "ip-layer3": [dict(row) for row in self.ip_layer3]}
        validate(data)
        return data


def validate(subtree):
    _require(
        isinstance(subtree, dict)
        and set(subtree) == {"profile", "ip-layer3"}
        and isinstance(subtree["profile"], str)
        and subtree["profile"] in PROFILES,
        "Invalid EOS counters model",
    )
    rows = subtree["ip-layer3"]
    _require(isinstance(rows, list) and bool(rows), "EOS counters model cannot be empty")
    seen = set()
    for row in rows:
        _require(
            isinstance(row, dict)
            and set(row) == {"direction", "enabled"}
            and isinstance(row["direction"], str)
            and row["direction"] in {"in", "out"}
            and type(row["enabled"]) is bool,
            "Invalid EOS IP Layer 3 counter row",
        )
        _require(row["direction"] not in seen, "Repeated EOS IP Layer 3 counter direction")
        seen.add(row["direction"])


def render(profile: str, subtree) -> str:
    validate(subtree)
    _require(profile == subtree["profile"], "EOS counters data requires its source profile")
    lines = []
    for row in subtree["ip-layer3"]:
        prefix = "" if row["enabled"] else "no "
        lines.append(f"{prefix}hardware counter feature ip {row['direction']} layer3")
    return "".join(line + "\n" for line in lines)
