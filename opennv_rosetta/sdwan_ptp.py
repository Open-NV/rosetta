"""Small IOS XE Catalyst SD-WAN PTP clock projection."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"iosxe_sdwan"}
CLOCK = "ptp clock ordinary domain 0"
PORT_FORM = "slave slaveport"
PORT = "clock-port " + PORT_FORM
_INTERVALS = set(range(-6, 5))


def _require(ok: bool, message: str = "Invalid or unsupported managed cEdge PTP configuration"):
    if not ok:
        raise ConfigError(message)


class Projection:
    """Keep both port operands literal until other forms have been qualified."""

    def __init__(self, profile: str):
        _require(profile == "iosxe_sdwan", "Managed cEdge PTP requires iosxe_sdwan")
        self.profile = profile
        self.clock_seen = False
        self.port_seen = False
        self.interval = None

    def consume(self, statement) -> bool:
        command, parents = statement.command, tuple(statement.parents)
        if command.startswith("ptp ") and not parents:
            _require(command == CLOCK and not self.clock_seen)
            self.clock_seen = True
            return True
        if command.startswith("clock-port "):
            _require(command == PORT and parents == (CLOCK,) and not self.port_seen)
            self.port_seen = True
            return True
        if CLOCK in parents:
            _require(parents == (CLOCK, PORT) and self.interval is None)
            match = re.fullmatch(r"sync interval (-[1-6]|[0-4])", command)
            _require(match is not None, "PTP sync interval must be from -6 through 4")
            self.interval = int(match[1])
            return True
        return False

    def data(self):
        if not self.clock_seen:
            _require(not self.port_seen and self.interval is None)
            return None
        _require(self.port_seen, "PTP clock requires the qualified port form")
        port = {"form": PORT_FORM}
        if self.interval is not None:
            port["sync-interval"] = self.interval
        data = {"profile": self.profile, "clock": {"mode": "ordinary", "domain": 0, "port": port}}
        validate(data)
        return data


def validate(data):
    _require(isinstance(data, dict) and data.get("profile") == "iosxe_sdwan")
    _require(set(data) == {"profile", "clock"})
    clock = data["clock"]
    _require(isinstance(clock, dict) and set(clock) == {"mode", "domain", "port"})
    _require(clock["mode"] == "ordinary" and type(clock["domain"]) is int and clock["domain"] == 0)
    port = clock["port"]
    _require(isinstance(port, dict) and set(port) <= {"form", "sync-interval"})
    _require(port.get("form") == PORT_FORM)
    if "sync-interval" in port:
        _require(type(port["sync-interval"]) is int and port["sync-interval"] in _INTERVALS)


def render(profile, data) -> str:
    validate(data)
    _require(profile == data["profile"], "PTP data requires its source profile")
    port = data["clock"]["port"]
    lines = [CLOCK, " " + PORT]
    if "sync-interval" in port:
        lines.append(f"  sync interval {port['sync-interval']}")
    return "\n".join(lines) + "\n"
