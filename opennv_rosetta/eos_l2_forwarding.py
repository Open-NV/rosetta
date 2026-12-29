"""Strict, key-free EOS L2-protocol forwarding profile projection."""

from __future__ import annotations

import re

from .model import ConfigError
from .native import Statement

PROFILES = {"eos"}
PROFILE = "eos"
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,31}", re.ASCII)
_INTERFACE = re.compile(r"Ethernet[0-9]+(?:/[0-9]+){0,2}(?:\.[0-9]+)?", re.ASCII)


def _fail(message="Invalid or unsupported EOS L2 protocol forwarding profile"):
    raise ConfigError(message) from None


def validate(data):
    if not isinstance(data, dict) or set(data) != {"profile", "forwarding-profile", "attachment"}:
        _fail("Expected one EOS L2 forwarding profile and one Ethernet attachment")
    if data["profile"] != PROFILE:
        _fail("EOS L2 forwarding profile mismatch")
    forwarding = data["forwarding-profile"]
    if not isinstance(forwarding, dict) or set(forwarding) != {"name", "macsec-frame"}:
        _fail("Expected one named MACsec frame forwarding rule")
    name = forwarding["name"]
    if not isinstance(name, str) or not _NAME.fullmatch(name):
        _fail("Invalid EOS forwarding profile name")
    frame = forwarding["macsec-frame"]
    if not isinstance(frame, dict) or set(frame) != {"tagging", "action"}:
        _fail("Expected explicit MACsec frame tagging and forwarding action")
    if frame != {"tagging": "tagged", "action": "forward"}:
        _fail("Only documented tagged MACsec frame forwarding is modeled")
    attachment = data["attachment"]
    if not isinstance(attachment, dict) or set(attachment) != {"interface", "profile"}:
        _fail("Expected one Ethernet interface profile attachment")
    interface = attachment["interface"]
    if not isinstance(interface, str) or not _INTERFACE.fullmatch(interface):
        _fail("Expected a canonical Ethernet port or subinterface")
    if attachment["profile"] != name:
        _fail("The Ethernet attachment must reference the declared forwarding profile")
    return data


class Projection:
    """Consume only one L2 MACsec tagged-forward profile and Ethernet binding."""

    def __init__(self, profile=PROFILE):
        if profile not in PROFILES:
            _fail("EOS L2 forwarding requires EOS")
        self.profile = profile
        self.header = False
        self.forwarding = None
        self.rule = False
        self.attachments = []

    def consume(self, statement: Statement) -> bool:
        if not isinstance(statement, Statement):
            return False
        line, parents = statement.command, statement.parents
        if not parents and line == "l2-protocol":
            if self.header:
                _fail("Duplicate L2 protocol configuration header")
            self.header = True
            return True
        if parents == ("l2-protocol",):
            if not self.header:
                _fail("L2 forwarding profile requires its global l2-protocol context")
            match = re.fullmatch(
                r"forwarding profile ([A-Za-z][A-Za-z0-9_.-]{0,31})", line, re.ASCII
            )
            if not match or self.forwarding is not None:
                _fail("Only one named forwarding profile is supported")
            self.forwarding = match[1]
            return True
        if self.forwarding is not None and parents == (
            "l2-protocol",
            f"forwarding profile {self.forwarding}",
        ):
            if line != "macsec tagged forward" or self.rule:
                _fail("Only one tagged MACsec forward rule is supported")
            self.rule = True
            return True
        if len(parents) == 1 and (
            match := re.fullmatch(
                r"interface (Ethernet[0-9]+(?:/[0-9]+){0,2}(?:\.[0-9]+)?)", parents[0], re.ASCII
            )
        ):
            attach = re.fullmatch(
                r"l2-protocol forwarding profile ([A-Za-z][A-Za-z0-9_.-]{0,31})", line, re.ASCII
            )
            if not attach:
                return False
            if any(row["interface"] == match[1] for row in self.attachments):
                _fail("Duplicate Ethernet forwarding profile attachment")
            self.attachments.append({"interface": match[1], "profile": attach[1]})
            return True
        if parents and parents[0] == "l2-protocol":
            _fail("Unsupported nested EOS L2 forwarding command")
        return False

    def data(self):
        if not self.header and self.forwarding is None and not self.attachments:
            return None
        if (
            not self.header
            or self.forwarding is None
            or not self.rule
            or len(self.attachments) != 1
        ):
            _fail("L2 forwarding needs a profile, tagged MACsec rule and one Ethernet attachment")
        data = {
            "profile": self.profile,
            "forwarding-profile": {
                "name": self.forwarding,
                "macsec-frame": {"tagging": "tagged", "action": "forward"},
            },
            "attachment": self.attachments[0],
        }
        validate(data)
        return data


def render_definitions(profile, data):
    if profile != PROFILE:
        _fail("EOS L2 forwarding profile mismatch")
    validate(data)
    name = data["forwarding-profile"]["name"]
    return f"l2-protocol\n   forwarding profile {name}\n      macsec tagged forward\n"


def interface_commands(profile, data):
    if profile != PROFILE:
        _fail("EOS L2 forwarding profile mismatch")
    validate(data)
    attachment = data["attachment"]
    return {attachment["interface"]: ["l2-protocol forwarding profile " + attachment["profile"]]}


def render(profile, data):
    definitions = render_definitions(profile, data)
    ((interface, [command]),) = interface_commands(profile, data).items()
    return definitions + f"interface {interface}\n   {command}\n"
