"""Typed EOS supervisor redundancy and CPU mirror configuration."""

from __future__ import annotations

import re

from .model import ConfigError

_SESSION = re.compile(r"[A-Za-z0-9_-]{1,32}")
_SOURCE = re.compile(
    r"monitor session (\S+) source (ethernet|port-channel) "
    r"([0-9]+(?:/[0-9]+){0,2})(?: (rx|tx|both))?",
    re.IGNORECASE,
)


def _interface(kind: str, value: str) -> str:
    return ("Ethernet" if kind.lower() == "ethernet" else "Port-Channel") + value


def _native_interface(value: str) -> tuple[str, str]:
    if not isinstance(value, str):
        raise ConfigError("Invalid EOS mirror source interface")
    match = re.fullmatch(r"(Ethernet|Port-Channel)([1-9][0-9]*(?:/[0-9]+){0,2})", value)
    if not match or (match[1] == "Port-Channel" and "/" in match[2]):
        raise ConfigError("Invalid EOS mirror source interface")
    return ("ethernet" if match[1] == "Ethernet" else "port-channel", match[2])


class Projection:
    def __init__(self, platform: str):
        self.platform = platform
        self.redundancy_seen = False
        self.protocol: str | None = None
        self.sessions: dict[str, dict] = {}

    def consume(self, stmt) -> bool:
        if self.platform != "eos":
            return False
        line = stmt.command
        if not stmt.parents and line == "redundancy":
            if self.redundancy_seen:
                raise ConfigError("Duplicate EOS redundancy configuration")
            self.redundancy_seen = True
            return True
        if stmt.parents == ("redundancy",):
            match = re.fullmatch(r"protocol (rpr|simplex|sso)", line)
            if not match:
                return False
            if not self.redundancy_seen:
                raise ConfigError("EOS redundancy protocol has no parent")
            if self.protocol is not None:
                raise ConfigError("Duplicate EOS redundancy protocol")
            self.protocol = match[1]
            return True
        if stmt.parents:
            return False
        destination = re.fullmatch(r"monitor session (\S+) destination cpu", line)
        if destination:
            name = destination[1]
            if not _SESSION.fullmatch(name):
                raise ConfigError("Invalid EOS CPU mirror session name")
            row = self.sessions.setdefault(name, {"name": name, "source": []})
            if row.get("destination"):
                raise ConfigError("Duplicate EOS CPU mirror destination")
            row["destination"] = "cpu"
            return True
        source = _SOURCE.fullmatch(line)
        if source:
            name = source[1]
            if not _SESSION.fullmatch(name):
                raise ConfigError("Invalid EOS CPU mirror session name")
            row = self.sessions.setdefault(name, {"name": name, "source": []})
            interface = _interface(source[2], source[3])
            if any(item["interface"] == interface for item in row["source"]):
                raise ConfigError("Duplicate EOS CPU mirror source")
            row["source"].append(
                {"interface": interface, "direction": (source[4] or "both").lower()}
            )
            return True
        return False

    def data(self):
        if not self.redundancy_seen and not self.sessions:
            return None
        if self.redundancy_seen and self.protocol is None:
            raise ConfigError("EOS redundancy configuration has no protocol")
        sessions = []
        for row in self.sessions.values():
            if row.get("destination") != "cpu" or not row["source"]:
                raise ConfigError("EOS CPU mirror session needs a source and CPU destination")
            sessions.append({"name": row["name"], "source": row["source"]})
        data = {"profile": "eos"}
        if self.protocol is not None:
            data["redundancy-protocol"] = self.protocol
        if sessions:
            data["cpu-mirror-session"] = sessions
        validate(data)
        return data


def validate(data):
    if not isinstance(data, dict) or data.get("profile") != "eos":
        raise ConfigError("EOS chassis configuration requires the EOS profile")
    if set(data) - {"profile", "redundancy-protocol", "cpu-mirror-session"}:
        raise ConfigError("Unsupported EOS chassis setting")
    protocol = data.get("redundancy-protocol")
    if "redundancy-protocol" in data and protocol not in ("rpr", "simplex", "sso"):
        raise ConfigError("Invalid EOS supervisor redundancy protocol")
    sessions = data.get("cpu-mirror-session", [])
    if not isinstance(sessions, list):
        raise ConfigError("EOS CPU mirror sessions must be a list")
    names = set()
    sources = set()
    for session in sessions:
        if not isinstance(session, dict) or set(session) != {"name", "source"}:
            raise ConfigError("Invalid EOS CPU mirror session")
        name = session["name"]
        if not isinstance(name, str) or not _SESSION.fullmatch(name) or name in names:
            raise ConfigError("Invalid or duplicate EOS CPU mirror session name")
        names.add(name)
        source_rows = session["source"]
        if not isinstance(source_rows, list) or not source_rows:
            raise ConfigError("EOS CPU mirror session needs a source")
        for source in source_rows:
            if not isinstance(source, dict) or set(source) != {"interface", "direction"}:
                raise ConfigError("Invalid EOS CPU mirror source")
            interface = source["interface"]
            _native_interface(interface)
            if interface in sources:
                raise ConfigError("EOS mirror source cannot be repeated across sessions")
            sources.add(interface)
            if source["direction"] not in ("rx", "tx", "both"):
                raise ConfigError("Invalid EOS CPU mirror direction")
    if protocol is None and not sessions:
        raise ConfigError("Empty EOS chassis configuration")
    return data


def render(platform: str, data: dict) -> str:
    if platform != "eos":
        raise ConfigError("EOS chassis settings require the EOS renderer")
    validate(data)
    lines = []
    if "redundancy-protocol" in data:
        lines.extend(("redundancy", f" protocol {data['redundancy-protocol']}"))
    for session in data.get("cpu-mirror-session", []):
        for source in session["source"]:
            kind, number = _native_interface(source["interface"])
            direction = "" if source["direction"] == "both" else " " + source["direction"]
            lines.append(f"monitor session {session['name']} source {kind} {number}{direction}")
        lines.append(f"monitor session {session['name']} destination cpu")
    return "".join(line + "\n" for line in lines)
