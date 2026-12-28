"""Typed Cisco 8000 IOS XR standalone MAB configuration subset."""

from __future__ import annotations

import re

from .model import ConfigError
from .native import Statement

PROFILES = {"iosxr"}
_PROFILE = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,31}")
_IFACE = re.compile(
    r"(?:GigabitEthernet|TenGigE|HundredGigE|FourHundredGigE)"
    r"[0-9]+(?:/[0-9]+){3}"
)


def _fail() -> None:
    raise ConfigError("Invalid IOS XR MAB configuration")


def _interface(value: str) -> str:
    if not isinstance(value, str):
        _fail()
    match = re.fullmatch(
        r"(GigabitEthernet|TenGigE|HundredGigE|FourHundredGigE)\s*"
        r"([0-9]+(?:/[0-9]+){3})",
        value,
    )
    normalized = match[1] + match[2] if match else value
    if not _IFACE.fullmatch(normalized):
        _fail()
    return normalized


def validate(data: dict) -> None:
    if not isinstance(data, dict) or set(data) != {
        "profile",
        "aaa-method",
        "dot1x-profile",
    }:
        _fail()
    if data["profile"] != "iosxr" or data["aaa-method"] != "radius":
        _fail()
    profiles = data["dot1x-profile"]
    if not isinstance(profiles, list) or not profiles:
        _fail()
    names: set[str] = set()
    interfaces: set[str] = set()
    for row in profiles:
        if not isinstance(row, dict) or set(row) != {
            "name",
            "mab",
            "authenticator",
            "interface",
        }:
            _fail()
        name = row["name"]
        if not isinstance(name, str) or not _PROFILE.fullmatch(name) or name in names:
            _fail()
        names.add(name)
        if row["mab"] is not True:
            _fail()
        auth = row["authenticator"]
        if not isinstance(auth, dict) or set(auth) != {
            "reauth-time",
            "mab-retry-time",
            "host-mode",
            "server-dead-action",
        }:
            _fail()
        if (
            type(auth["reauth-time"]) is not int
            or not 60 <= auth["reauth-time"] <= 5_184_000
            or type(auth["mab-retry-time"]) is not int
            or not 60 <= auth["mab-retry-time"] <= 300
        ):
            _fail()
        if auth["host-mode"] not in {"single-host", "multi-auth"}:
            _fail()
        if auth["server-dead-action"] != "auth-retry":
            _fail()
        attached = row["interface"]
        if not isinstance(attached, list) or not attached:
            _fail()
        local: set[str] = set()
        for item in attached:
            normalized = _interface(item)
            if item != normalized or item in local or item in interfaces:
                _fail()
            local.add(item)
            interfaces.add(item)


class Projection:
    """Consume only default RADIUS MAB, its profile, and physical port binding."""

    def __init__(self, profile: str):
        if profile not in PROFILES:
            raise ConfigError("Unsupported IOS XR MAB profile")
        self.profile = profile
        self.config: dict = {"profile": profile}
        self._declared: set[str] = set()

    def _profile(self, name: str) -> dict:
        rows = self.config.setdefault("dot1x-profile", [])
        row = next((item for item in rows if item["name"] == name), None)
        if row is None:
            row = {"name": name}
            rows.append(row)
        return row

    @staticmethod
    def _put(row: dict, key: str, value) -> None:
        if key in row:
            _fail()
        row[key] = value

    def consume(self, statement: Statement) -> bool:
        if not isinstance(statement, Statement):
            return False
        line, parents = statement.command, statement.parents

        if not parents and line == "aaa authentication dot1x default group radius":
            self._put(self.config, "aaa-method", "radius")
            return True
        if not parents and line.startswith("aaa authentication dot1x"):
            _fail()

        if not parents and (match := re.fullmatch(r"dot1x profile (\S+)", line)):
            name = match[1]
            if not _PROFILE.fullmatch(name) or name in self._declared:
                _fail()
            self._declared.add(name)
            self._profile(name)
            return True
        if not parents and line.startswith("dot1x profile"):
            _fail()

        if len(parents) == 1 and (match := re.fullmatch(r"dot1x profile (\S+)", parents[0])):
            name = match[1]
            if name not in self._declared:
                _fail()
            row = self._profile(name)
            if line == "mab":
                self._put(row, "mab", True)
                return True
            if line == "authenticator":
                self._put(row, "authenticator", {})
                return True
            if line.startswith(("mab", "authenticator", "host-mode", "timer ", "server ")):
                _fail()

        if len(parents) == 2 and (match := re.fullmatch(r"dot1x profile (\S+)", parents[0])):
            name = match[1]
            if name not in self._declared or parents[1] != "authenticator":
                _fail()
            row = self._profile(name)
            auth = row.get("authenticator")
            if not isinstance(auth, dict):
                _fail()
            if match := re.fullmatch(r"timer (reauth-time|mab-retry-time) ([1-9][0-9]{0,6})", line):
                self._put(auth, match[1], int(match[2]))
                return True
            if match := re.fullmatch(r"host-mode (single-host|multi-auth)", line):
                self._put(auth, "host-mode", match[1])
                return True
            if line == "server dead action auth-retry":
                self._put(auth, "server-dead-action", "auth-retry")
                return True
            if line.startswith(("timer ", "host-mode ", "server ")):
                _fail()

        if len(parents) == 1 and (match := re.fullmatch(r"interface (.+)", parents[0])):
            if line.startswith("dot1x profile "):
                attach = re.fullmatch(r"dot1x profile (\S+)", line)
                if not attach:
                    _fail()
                name = attach[1]
                if name not in self._declared:
                    _fail()
                row = self._profile(name)
                interfaces = row.setdefault("interface", [])
                interface = _interface(match[1])
                if interface in interfaces:
                    _fail()
                interfaces.append(interface)
                return True
            if line.startswith("dot1x "):
                _fail()

        return False

    def data(self) -> dict | None:
        if set(self.config) == {"profile"}:
            return None
        data = {
            "profile": self.profile,
            "aaa-method": self.config.get("aaa-method"),
            "dot1x-profile": self.config.get("dot1x-profile", []),
        }
        validate(data)
        return data


def render(profile: str, data: dict) -> str:
    """Render the MAB definitions and their physical interface attachments."""
    lines = render_definitions(profile, data).splitlines()
    for name in sorted(interface_names(data)):
        attachments = interface_lines(profile, name, data)
        if attachments:
            lines.extend((f"interface {name}", *[f" {line}" for line in attachments], "!"))
    return "\n".join(lines) + "\n"


def render_definitions(profile: str, data: dict) -> str:
    """Render global RADIUS method and MAB profile definitions only."""
    if profile != "iosxr":
        _fail()
    validate(data)
    lines = ["aaa authentication dot1x default group radius"]
    for row in data["dot1x-profile"]:
        auth = row["authenticator"]
        lines.extend(
            (
                f"dot1x profile {row['name']}",
                " mab",
                " authenticator",
                f"  timer reauth-time {auth['reauth-time']}",
                f"  timer mab-retry-time {auth['mab-retry-time']}",
                f"  host-mode {auth['host-mode']}",
                f"  server dead action {auth['server-dead-action']}",
                "!",
            )
        )
    return "\n".join(lines) + "\n"


def interface_lines(profile: str, name: str, data: dict) -> list[str]:
    if profile != "iosxr":
        _fail()
    validate(data)
    interface = _interface(name)
    return [
        f"dot1x profile {row['name']}"
        for row in data["dot1x-profile"]
        if interface in row["interface"]
    ]


def interface_names(data: dict) -> set[str]:
    validate(data)
    return {name for row in data["dot1x-profile"] for name in row["interface"]}
