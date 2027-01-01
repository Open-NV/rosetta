"""Explicit Arista cooling policy. Do not infer defaults from missing commands."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"eos"}
ACTIONS = {
    "overheat-action": "environment overheat action",
    "insufficient-fans-action": "environment insufficient-fans action",
}
FAN = "environment fan-speed"
RESETS = ("no", "default")


def validate(data):
    if (
        not isinstance(data, dict)
        or data.get("profile") != "eos"
        or len(data) < 2
        or set(data) - {"profile", "fan-speed", *ACTIONS}
    ):
        raise ConfigError("Invalid EOS environment policy")
    for key in ACTIONS:
        if key in data and data[key] not in ("shutdown", "ignore", *RESETS):
            raise ConfigError("Invalid EOS thermal action")
    if "fan-speed" in data:
        speed = data["fan-speed"]
        if not isinstance(speed, dict):
            raise ConfigError("Expected an EOS fan control mode")
        if speed.get("mode") == "override":
            if (
                set(speed) != {"mode", "percent"}
                or type(speed["percent"]) is not int
                or not 30 <= speed["percent"] <= 100
            ):
                raise ConfigError("Expected an EOS fan override percentage from 30 to 100")
        elif set(speed) != {"mode"} or speed["mode"] not in ("auto", *RESETS):
            raise ConfigError("Invalid EOS fan control mode")


class Projection:
    def __init__(self, platform):
        self.settings = {"profile": platform}

    def consume(self, stmt):
        line = stmt.command
        if self.settings["profile"] != "eos" or stmt.parents:
            return False
        if match := re.fullmatch(
            r"environment (overheat|insufficient-fans) action (shutdown|ignore)", line
        ):
            key, value = match[1] + "-action", match[2]
        elif match := re.fullmatch(
            r"environment fan-speed (auto|override ([1-9][0-9]{1,2}))", line
        ):
            key = "fan-speed"
            value = (
                {"mode": "auto"}
                if match[2] is None
                else {"mode": "override", "percent": int(match[2])}
            )
        elif match := re.fullmatch(
            r"(no|default) environment (?:fan-speed|(overheat|insufficient-fans) action)", line
        ):
            if match[2]:
                key, value = match[2] + "-action", match[1]
            else:
                key, value = "fan-speed", {"mode": match[1]}
        else:
            return False
        if key in self.settings:
            raise ConfigError("Duplicate or conflicting EOS cooling control")
        self.settings[key] = value
        return True

    def data(self):
        if len(self.settings) == 1:
            return None
        validate(self.settings)
        return self.settings


def _command(prefix, mode):
    return f"{mode} {prefix}" if mode in RESETS else f"{prefix} {mode}"


def render(profile, data):
    validate(data)
    if profile != "eos":
        raise ConfigError("Cooling policy requires EOS")
    lines = [_command(command, data[key]) for key, command in ACTIONS.items() if key in data]
    if "fan-speed" in data:
        speed = data["fan-speed"]
        line = _command(FAN, speed["mode"])
        if "percent" in speed:
            line += f" {speed['percent']}"
        lines.append(line)
    return "\n".join(lines) + "\n"
