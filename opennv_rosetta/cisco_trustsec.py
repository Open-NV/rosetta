"""Strict subset of Cisco TrustSec manual SGT and monitor-mode configuration."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"ios", "iosxe", "nxos"}
_PORTS = {
    "ios": re.compile(r"(?:GigabitEthernet|FastEthernet|TenGigabitEthernet)[0-9]+(?:/[0-9]+){1,3}"),
    "iosxe": re.compile(
        r"(?:GigabitEthernet|TenGigabitEthernet|HundredGigE)[0-9]+(?:/[0-9]+){1,3}"
    ),
    "nxos": re.compile(r"Ethernet[0-9]+(?:/[0-9]+){1,3}"),
}
_DECIMAL_SGT = re.compile(r"[1-9][0-9]{0,4}")
_HEX_SGT = re.compile(r"0x[0-9a-fA-F]{1,4}")


def _fail():
    raise ConfigError("Invalid or unsupported Cisco TrustSec configuration")


def _put(row, key, value):
    if key in row:
        _fail()
    row[key] = value


def _port(profile, value):
    if not isinstance(value, str) or not _PORTS[profile].fullmatch(value):
        _fail()
    return value


def _sgt(profile, text):
    if profile == "ios":
        if not _DECIMAL_SGT.fullmatch(text):
            _fail()
        value = int(text)
        if not 1 <= value <= 65533:
            _fail()
        return value
    if _DECIMAL_SGT.fullmatch(text):
        value = int(text)
    elif _HEX_SGT.fullmatch(text):
        value = int(text, 16)
    else:
        _fail()
    if not 2 <= value <= 65519:
        _fail()
    return value


def validate(data):
    if not isinstance(data, dict) or set(data) - {
        "profile",
        "manual-interface",
        "monitor-enabled",
        "monitor-keyword",
    }:
        _fail()
    profile = data.get("profile")
    if not isinstance(profile, str) or profile not in PROFILES:
        _fail()
    if profile == "iosxe":
        if (
            "manual-interface" in data
            or data.get("monitor-enabled") is not True
            or ("monitor-keyword" in data and data["monitor-keyword"] != "all")
        ):
            _fail()
        return
    if "monitor-enabled" in data or "monitor-keyword" in data:
        _fail()
    rows = data.get("manual-interface")
    if not isinstance(rows, list) or not rows:
        _fail()
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) - {"interface-name", "sgt", "trusted"}:
            _fail()
        name = _port(profile, row.get("interface-name"))
        if name in seen:
            _fail()
        seen.add(name)
        value = row.get("sgt")
        if type(value) is not int:
            _fail()
        low, high = (1, 65533) if profile == "ios" else (2, 65519)
        if not low <= value <= high:
            _fail()
        if "trusted" in row and row["trusted"] is not True:
            _fail()


class Projection:
    """Collect one profile's static SGT or global monitor settings."""

    def __init__(self, profile):
        if not isinstance(profile, str) or profile not in PROFILES:
            _fail()
        self.profile = profile
        self.config = {"profile": profile}
        self._manual_interfaces = {}

    def consume(self, statement):
        line, parents = statement.command, statement.parents
        profile = self.profile
        if profile == "iosxe":
            if not parents and line in {
                "cts role-based monitor enable",
                "cts role-based monitor all",
            }:
                _put(self.config, "monitor-enabled", True)
                if line.endswith(" all"):
                    _put(self.config, "monitor-keyword", "all")
                return True
            if line.startswith("cts role-based monitor"):
                _fail()
            return False

        if not parents and line.startswith("cts manual"):
            _fail()
        if len(parents) == 1 and (match := re.fullmatch(r"interface (.+)", parents[0])):
            if line == "cts manual":
                name = _port(profile, match[1])
                if name in self._manual_interfaces:
                    _fail()
                row = {"interface-name": name}
                self._manual_interfaces[name] = row
                self.config.setdefault("manual-interface", []).append(row)
                return True
        if len(parents) == 2 and parents[1] == "cts manual":
            if not (match := re.fullmatch(r"interface (.+)", parents[0])):
                _fail()
            name = _port(profile, match[1])
            if name not in self._manual_interfaces:
                _fail()
            match = re.fullmatch(r"policy static sgt (\S+)( trusted)?", line)
            if match is None:
                _fail()
            row = self._manual_interfaces[name]
            _put(row, "sgt", _sgt(profile, match[1]))
            if match[2]:
                _put(row, "trusted", True)
            return True
        if line.startswith(("cts manual", "policy static sgt")):
            _fail()
        return False

    def data(self):
        if set(self.config) == {"profile"}:
            return None
        validate(self.config)
        return self.config


def render(profile, data):
    if (
        not isinstance(profile, str)
        or profile not in PROFILES
        or not isinstance(data, dict)
        or data.get("profile") != profile
    ):
        _fail()
    validate(data)
    if profile == "iosxe":
        return f"cts role-based monitor {data.get('monitor-keyword', 'enable')}\n"
    lines = []
    for row in data["manual-interface"]:
        sgt = str(row["sgt"]) if profile == "ios" else f"0x{row['sgt']:x}"
        trusted = " trusted" if row.get("trusted") else ""
        lines.extend(
            (
                f"interface {row['interface-name']}",
                " cts manual",
                f"  policy static sgt {sgt}{trusted}",
            )
        )
    return "\n".join(lines) + "\n"
