"""Dynamic MAC address-table aging timers for selected switch profiles."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"ios", "iosxe", "nxos", "eos"}
_NUMBER = r"(?:0|[1-9][0-9]{0,6})"
_IOS_MAX = 1_000_000
_NXOS_MAX = 918_000


def _fail(message="Invalid or unsupported MAC aging configuration"):
    raise ConfigError(message)


def _seconds(profile, value):
    if type(value) is not int or not 0 <= value <= 0xFFFFFFFF:
        _fail("MAC aging seconds must be an unsigned 32-bit integer")
    maximum = _NXOS_MAX if profile == "nxos" else _IOS_MAX
    minimum = 120 if profile == "nxos" else 10
    if value != 0 and not minimum <= value <= maximum:
        _fail("MAC aging seconds outside the documented profile range")


def validate(data):
    if (
        not isinstance(data, dict)
        or set(data) - {"profile", "global-seconds", "routed-seconds", "vlan-timer"}
        or "profile" not in data
        or not isinstance(data["profile"], str)
        or data["profile"] not in PROFILES
    ):
        _fail()
    profile = data["profile"]
    if profile == "eos" and ("routed-seconds" in data or "vlan-timer" in data):
        _fail("EOS aging projection supports global time only")
    if profile == "nxos" and ("routed-seconds" in data or "vlan-timer" in data):
        _fail("NX-OS 9K 10.3 aging projection supports global time only")
    values = 0
    for key in ("global-seconds", "routed-seconds"):
        if key in data:
            if key == "routed-seconds" and profile != "iosxe":
                _fail("Routed MAC aging is supported only for IOS XE")
            _seconds(profile, data[key])
            values += 1
    if "vlan-timer" in data:
        if profile not in {"ios", "iosxe"} or not isinstance(data["vlan-timer"], list):
            _fail("Per-VLAN aging is supported only for IOS and IOS XE")
        seen = set()
        for row in data["vlan-timer"]:
            if not isinstance(row, dict) or set(row) != {"vlan", "seconds"}:
                _fail()
            vlan = row["vlan"]
            if type(vlan) is not int or not 1 <= vlan <= 4094 or vlan in seen:
                _fail("Invalid or duplicate VLAN aging timer")
            _seconds(profile, row["seconds"])
            seen.add(vlan)
            values += 1
        if not data["vlan-timer"]:
            _fail("Empty VLAN aging timer list")
    if not values:
        _fail("At least one MAC aging timer is required")


class Projection:
    def __init__(self, profile):
        if not isinstance(profile, str) or profile not in PROFILES:
            _fail("Unsupported MAC aging profile")
        self.profile = profile
        self.global_seconds = None
        self.routed_seconds = None
        self.vlan_timer = {}

    def consume(self, stmt):
        if stmt.parents:
            return False
        line = stmt.command
        if not isinstance(line, str):
            _fail()
        if line.startswith(
            ("no mac address-table aging-time", "default mac address-table aging-time")
        ):
            _fail("Reset syntax is outside this projection")
        if not line.startswith("mac address-table aging-time"):
            return False
        number = _NUMBER
        if self.profile in {"ios", "iosxe"}:
            match = re.fullmatch(
                rf"mac address-table aging-time ({number})(?: (routed-mac|vlan ({number})))?",
                line,
            )
            if not match:
                _fail()
            seconds, scope, vlan_text = match.groups()
            seconds = int(seconds)
            _seconds(self.profile, seconds)
            if scope == "routed-mac":
                if self.profile != "iosxe" or self.routed_seconds is not None:
                    _fail("Unsupported or duplicate routed MAC aging timer")
                self.routed_seconds = seconds
            elif vlan_text is not None:
                vlan = int(vlan_text)
                if not 1 <= vlan <= 4094 or vlan in self.vlan_timer:
                    _fail("Invalid or duplicate VLAN aging timer")
                self.vlan_timer[vlan] = seconds
            else:
                if self.global_seconds is not None:
                    _fail("Duplicate global MAC aging timer")
                self.global_seconds = seconds
            return True
        match = re.fullmatch(rf"mac address-table aging-time ({number})", line)
        if not match:
            _fail()
        seconds = int(match[1])
        _seconds(self.profile, seconds)
        if self.global_seconds is not None:
            _fail("Duplicate global MAC aging timer")
        self.global_seconds = seconds
        return True

    def data(self):
        result = {"profile": self.profile}
        if self.global_seconds is not None:
            result["global-seconds"] = self.global_seconds
        if self.routed_seconds is not None:
            result["routed-seconds"] = self.routed_seconds
        if self.vlan_timer:
            result["vlan-timer"] = [
                {"vlan": vlan, "seconds": self.vlan_timer[vlan]} for vlan in sorted(self.vlan_timer)
            ]
        if len(result) == 1:
            return None
        validate(result)
        return result


def render(platform, data):
    validate(data)
    if platform != data["profile"]:
        _fail("MAC aging data belongs to a different profile")
    lines = []
    if "global-seconds" in data:
        lines.append(f"mac address-table aging-time {data['global-seconds']}")
    if "routed-seconds" in data:
        lines.append(f"mac address-table aging-time {data['routed-seconds']} routed-mac")
    for row in sorted(data.get("vlan-timer", []), key=lambda item: item["vlan"]):
        lines.append(f"mac address-table aging-time {row['seconds']} vlan {row['vlan']}")
    return "\n".join(lines) + "\n"
