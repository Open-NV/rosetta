"""Bounded persistent stack-member provisioning for selected Catalyst families."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"ios", "iosxe"}
MODELS = {
    "ios": frozenset({"ws-c3750x-12s", "ws-c3750x-24p", "ws-c3750x-24s", "ws-c3750x-48p"}),
    "iosxe": frozenset(
        {
            "c9300-24s",
            "c9300-24u",
            "c9300-24ux",
            "c9300-48h",
            "c9300-48p",
            "c9300-48t",
            "c9300-48s",
            "c9300-48un",
            "c9300-48uxm",
        }
    ),
}


def _fail(message="Invalid or unsupported stack-member provisioning"):
    raise ConfigError(message)


def _profile(profile):
    if not isinstance(profile, str) or profile not in PROFILES:
        _fail("Unsupported stack-member profile")


def _limit(profile):
    return 9 if profile == "ios" else 8


def validate(data):
    """Validate canonical typed provision rows for a supported Catalyst family."""
    if data is None:
        return None
    if not isinstance(data, dict) or set(data) != {"profile", "stack-member"}:
        _fail("Expected a stack-member provisioning object")
    profile = data["profile"]
    _profile(profile)
    members = data["stack-member"]
    if not isinstance(members, list) or not members:
        _fail("Expected a nonempty stack-member list")
    seen = set()
    for row in members:
        if not isinstance(row, dict) or set(row) != {"number", "model"}:
            _fail("Invalid stack-member row")
        number, model = row["number"], row["model"]
        if type(number) is not int or not 1 <= number <= _limit(profile):
            _fail("Stack-member number is outside the supported range")
        if not isinstance(model, str) or model not in MODELS[profile]:
            _fail("Unsupported or noncanonical stack-member model")
        if number in seen:
            _fail("Duplicate stack-member number")
        seen.add(number)
    if [row["number"] for row in members] != sorted(seen):
        _fail("Stack members must be ordered by member number")
    return data


class Projection:
    def __init__(self, profile):
        _profile(profile)
        self.profile = profile
        self.members = {}

    def consume(self, statement):
        if statement.parents:
            return False
        command = statement.command
        match = re.fullmatch(r"switch ([1-9]) provision (\S+)", command, re.IGNORECASE)
        if match:
            number = int(match[1])
            model = match[2].lower()
            if not 1 <= number <= _limit(self.profile):
                _fail("Stack-member number is outside the supported range")
            if model not in MODELS[self.profile]:
                _fail("Unsupported stack-member model for this profile")
            if number in self.members:
                _fail("Duplicate stack-member provisioning")
            self.members[number] = model
            return True
        if re.match(r"(?i)^no\s+switch\s+\S+\s+provision(?:\s|$)", command):
            _fail("Stack-member deletion commands are not candidate settings")
        if re.match(r"(?i)^switch\s+\S+\s+provision(?:\s|$)", command):
            _fail("Malformed stack-member provisioning command")
        return False

    def data(self):
        if not self.members:
            return None
        data = {
            "profile": self.profile,
            "stack-member": [
                {"number": number, "model": model} for number, model in sorted(self.members.items())
            ],
        }
        validate(data)
        return data


def render(profile, data):
    """Render persistent global configuration with a trailing newline."""
    _profile(profile)
    validate(data)
    if data is None:
        return ""
    if data["profile"] != profile:
        _fail("Stack-member configuration requires its source profile")
    return "".join(
        f"switch {row['number']} provision {row['model']}\n" for row in data["stack-member"]
    )
