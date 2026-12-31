"""Classic IOS IR800 guest controls and IOS XE service enablement."""

from __future__ import annotations

import re

from .model import ConfigError
from .native import inspect

PROFILES = {"ios", "iosxe", "iosxe_sdwan"}
KEY = "iox"
_GUEST_PORTS = ("GigabitEthernet2", "GigabitEthernet5")
_LOGIN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_IR800_KEYS = {
    "client-interface",
    "authentication-list",
    "hdm-enabled",
    "vds-cpu-percent",
    "recovery",
}


def _fail() -> None:
    raise ConfigError("Invalid or unsupported Cisco IOx setting")


def _guest_command(command: str):
    if command in ("iox hdm-enable", "no iox hdm-enable"):
        return "hdm-enabled", command == "iox hdm-enable"
    if command == "no iox recovery-enable":
        return "recovery", {"enabled": False}
    if m := re.fullmatch(r"iox recovery-enable(?: ([1-9]|1[0-5]))?", command):
        config = {"enabled": True}
        if m[1]:
            config["timeout-minutes"] = int(m[1])
        return "recovery", config
    if m := re.fullmatch(r"iox hypervisor sched-policy ([1-9]0)", command):
        return "vds-cpu-percent", int(m[1])
    if m := re.fullmatch(r"iox client enable interface (GigabitEthernet) ?([25])", command):
        return "client-interface", m[1] + m[2]
    if m := re.fullmatch(r"iox aaa authentication (\S+)", command):
        return "authentication-list", m[1]
    _fail()


class Projection:
    """Handle only persistent global settings. Keep IOS and XE scopes separate."""

    def __init__(self, profile: str):
        if not isinstance(profile, str) or profile not in PROFILES:
            _fail()
        self.profile = profile
        self.settings = {}

    def consume(self, statement) -> bool:
        command = statement.command
        if command != "iox" and not command.startswith(("iox ", "no iox", "default iox")):
            return False
        if statement.parents:
            _fail()
        if self.profile == "ios":
            key, value = _guest_command(command)
        elif command == "iox":
            key, value = "enabled", True
        else:
            _fail()
        if key in self.settings:
            _fail()
        self.settings[key] = value
        return True

    def data(self) -> dict | None:
        if not self.settings:
            return None
        return validate({"profile": self.profile, **self.settings})


def validate(data: object) -> dict:
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("profile"), str)
        or data["profile"] not in PROFILES
    ):
        _fail()
    if data["profile"] != "ios":
        if set(data) != {"profile", "enabled"} or data.get("enabled") is not True:
            _fail()
        return data
    if len(data) < 2 or set(data) - _IR800_KEYS - {"profile"}:
        _fail()
    if "client-interface" in data and data["client-interface"] not in _GUEST_PORTS:
        _fail()
    if "authentication-list" in data and (
        not isinstance(data["authentication-list"], str)
        or not _LOGIN.fullmatch(data["authentication-list"])
    ):
        _fail()
    if "hdm-enabled" in data and type(data["hdm-enabled"]) is not bool:
        _fail()
    if "vds-cpu-percent" in data:
        percent = data["vds-cpu-percent"]
        if type(percent) is not int or percent not in range(10, 100, 10):
            _fail()
    if "recovery" in data:
        recovery = data["recovery"]
        if (
            not isinstance(recovery, dict)
            or set(recovery) - {"enabled", "timeout-minutes"}
            or type(recovery.get("enabled")) is not bool
        ):
            _fail()
        if "timeout-minutes" in recovery:
            minutes = recovery["timeout-minutes"]
            if not recovery["enabled"] or type(minutes) is not int or not 1 <= minutes <= 15:
                _fail()
    return data


def parse(profile: str, text: str) -> dict:
    projection = Projection(profile)
    for statement in inspect(profile, text).statements:
        if not projection.consume(statement):
            _fail()
    result = projection.data()
    if result is None:
        _fail()
    return result


def render(profile: str, data: dict) -> str:
    validate(data)
    if profile != data["profile"]:
        _fail()
    if profile != "ios":
        return "iox\n"
    lines = []
    if "client-interface" in data:
        lines.append("iox client enable interface " + data["client-interface"])
    if "authentication-list" in data:
        lines.append("iox aaa authentication " + data["authentication-list"])
    if "vds-cpu-percent" in data:
        lines.append(f"iox hypervisor sched-policy {data['vds-cpu-percent']}")
    if "hdm-enabled" in data:
        lines.append(("" if data["hdm-enabled"] else "no ") + "iox hdm-enable")
    if recovery := data.get("recovery"):
        suffix = f" {recovery['timeout-minutes']}" if "timeout-minutes" in recovery else ""
        lines.append(("" if recovery["enabled"] else "no ") + "iox recovery-enable" + suffix)
    return "".join(line + "\n" for line in lines)


def review(data: dict) -> set[str]:
    validate(data)
    issues = {"cisco-iox-platform-support-and-capacity-review-required"}
    if data.get("recovery", {}).get("enabled"):
        issues.add("ios-iox-recovery-may-reinstall-guest-os")
    if data.get("hdm-enabled"):
        issues.add("ios-iox-host-device-management-package-required")
    if "client-interface" in data:
        issues.add("ios-iox-guest-interface-and-registration-review-required")
    if "authentication-list" in data:
        issues.add("ios-iox-guest-login-and-fallback-review-required")
    return issues
