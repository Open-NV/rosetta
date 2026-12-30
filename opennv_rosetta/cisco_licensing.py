"""Strict, profile-bound Cisco licensing configuration controls."""

from __future__ import annotations

import re

from .model import ConfigError
from .native import inspect

PROFILES = {"ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr"}
TRANSPORTS = {
    "iosxe": {"automatic", "callhome", "cslu", "off", "smart"},
    "iosxe_sdwan": {"cslu", "off", "smart"},
    "nxos": {"callhome", "cslu", "off", "smart"},
    "iosxr": {"cslu", "off", "smart"},
}
IOS_LEVELS = {"ipbase", "ipservices", "lanbase"}
XE_LEVELS = {
    "network-essentials": "dna-essentials",
    "network-advantage": "dna-advantage",
    "network-premier": "dna-premier",
}


def _fail() -> None:
    raise ConfigError("Invalid or unsupported Cisco licensing configuration")


def _validate_xe_boot(boot):
    if not isinstance(boot, dict):
        _fail()
    if boot == {"action": "reset"}:
        return
    if boot.keys() - {"action", "network", "addon"} or boot.get("action") not in (
        "select",
        "remove",
    ):
        _fail()
    network = boot.get("network")
    if not isinstance(network, str) or network not in XE_LEVELS:
        _fail()
    if "addon" in boot:
        if boot["addon"] != XE_LEVELS[network]:
            _fail()
    elif network == "network-premier" or boot["action"] == "remove":
        # Only the two Catalyst 9300 base tiers have a documented standalone form.
        _fail()


def validate(data: object) -> dict:
    """Keep boot intent separate from reporting transport and active entitlements."""
    if not isinstance(data, dict) or not isinstance(data.get("profile"), str):
        _fail()
    profile = data["profile"]
    control = data.get("control")
    if profile not in PROFILES:
        _fail()
    if profile == "ios":
        if set(data) - {"profile", "control", "level", "switch"}:
            _fail()
        if (
            control != "boot-level"
            or not isinstance(data.get("level"), str)
            or data["level"] not in IOS_LEVELS
        ):
            _fail()
        if "switch" in data and (type(data["switch"]) is not int or not 1 <= data["switch"] <= 9):
            _fail()
        return data
    if profile == "iosxe" and control == "boot-level":
        if data.keys() - {"profile", "control", "boot", "transport"}:
            _fail()
        _validate_xe_boot(data.get("boot"))
        if "transport" not in data:
            return data
    elif set(data) != {"profile", "control", "transport"} or control != "smart-transport":
        _fail()
    if not isinstance(data["transport"], str) or data["transport"] not in TRANSPORTS[profile]:
        _fail()
    return data


class Projection:
    """Consume only supported declarative licensing commands in one profile."""

    def __init__(self, profile: str):
        if profile not in PROFILES:
            _fail()
        self.profile = profile
        self.setting: dict | None = None

    def consume(self, stmt) -> bool:
        line = stmt.command
        is_license = line.startswith(("license ", "no license ")) or any(
            parent.startswith(("license ", "no license ")) for parent in stmt.parents
        )
        if not is_license:
            return False
        if stmt.parents:
            _fail()
        if self.profile == "iosxe" and line.startswith(("license boot ", "no license boot ")):
            if self.setting and "boot" in self.setting:
                _fail()
            if line == "no license boot level":
                boot = {"action": "reset"}
            elif match := re.fullmatch(r"(no )?license boot level (\S+)(?: addon (\S+))?", line):
                boot = {"action": "remove" if match[1] else "select", "network": match[2]}
                if match[3] is not None:
                    boot["addon"] = match[3]
            else:
                _fail()
            _validate_xe_boot(boot)
            self.setting = {
                **(self.setting or {}),
                "profile": self.profile,
                "control": "boot-level",
                "boot": boot,
            }
            return True
        if self.setting is not None and "boot" not in self.setting:
            _fail()
        if self.profile == "ios":
            match = re.fullmatch(
                r"license boot level (ipbase|ipservices|lanbase)(?: switch ([1-9][0-9]?))?", line
            )
            if match is None:
                _fail()
            self.setting = {"profile": "ios", "control": "boot-level", "level": match[1]}
            if match[2] is not None:
                self.setting["switch"] = int(match[2])
        else:
            match = re.fullmatch(r"license smart transport (\S+)", line)
            if match is None or match[1] not in TRANSPORTS[self.profile]:
                _fail()
            if self.setting is None:
                self.setting = {"profile": self.profile, "control": "smart-transport"}
            if "transport" in self.setting:
                _fail()
            self.setting["transport"] = match[1]
        return True

    def data(self) -> dict | None:
        if self.setting is None:
            return None
        return validate(self.setting)


def parse(profile: str, text: str) -> dict:
    """Parse a licensing-only configuration fragment for the named profile."""
    projection = Projection(profile)
    for statement in inspect(profile, text).statements:
        if not projection.consume(statement):
            _fail()
    result = projection.data()
    if result is None:
        _fail()
    return result


def render(profile: str, data: dict) -> str:
    """Render declarations only, without activation, registration or file actions."""
    validate(data)
    if profile != data["profile"]:
        _fail()
    if profile == "ios":
        suffix = f" switch {data['switch']}" if "switch" in data else ""
        return f"license boot level {data['level']}{suffix}\n"
    lines = []
    if boot := data.get("boot"):
        line = "license boot level" if boot["action"] == "select" else "no license boot level"
        if "network" in boot:
            line += " " + boot["network"]
        if "addon" in boot:
            line += " addon " + boot["addon"]
        lines.append(line)
    if "transport" in data:
        lines.append(f"license smart transport {data['transport']}")
    return "".join(line + "\n" for line in lines)


def review(data: dict) -> tuple[str, ...]:
    """Return review flags for operational obligations outside this projection."""
    validate(data)
    issues = []
    if data["control"] == "boot-level":
        issues.append("cisco-license-entitlement-reload-and-feature-impact-review-required")
        if data["profile"] == "iosxe":
            issues.append("iosxe-license-boot-device-family-review-required")
    if "transport" in data:
        issues.append("cisco-license-transport-and-usage-reporting-review-required")
    return tuple(issues)
