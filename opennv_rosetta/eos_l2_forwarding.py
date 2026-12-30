"""EOS Ethernet MACsec frame transit and its companion protocol selectors."""

from __future__ import annotations

import re

from .model import ConfigError
from .native import Statement

PROFILES = {"eos"}
PROFILE = "eos"
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,31}", re.ASCII)
_INTERFACE = re.compile(
    r"Ethernet[1-9][0-9]*(?:/(?:0|[1-9][0-9]*)){0,2}(?:\.[1-9][0-9]*)?", re.ASCII
)
_RULE = re.compile(r"(macsec|isis|pause|lldp|lacp|stp)(?: (tagged|untagged))? forward")
_COMPANIONS = {"isis", "pause", "lldp", "lacp", "stp"}


def _fail(message="Invalid or unsupported EOS L2 protocol forwarding profile"):
    raise ConfigError(message) from None


def _frame(frame):
    if not isinstance(frame, dict) or set(frame) != {"tagging", "action"}:
        _fail("Expected explicit frame selection and forwarding action")
    if frame["tagging"] not in ("tagged", "untagged", "all") or frame["action"] != "forward":
        _fail("Unsupported forwarding profile frame selection")


def _collections(data):
    if not isinstance(data, dict) or data.get("profile") != PROFILE:
        _fail("EOS L2 forwarding profile mismatch")
    if set(data) == {"profile", "forwarding-profile", "attachment"}:
        return [data["forwarding-profile"]], [data["attachment"]]
    if set(data) != {"profile", "profile-set"}:
        _fail()
    group = data["profile-set"]
    if not isinstance(group, dict) or set(group) != {"forwarding-profile", "attachment"}:
        _fail()
    profiles, ports = group["forwarding-profile"], group["attachment"]
    if (
        not isinstance(profiles, list)
        or not profiles
        or not isinstance(ports, list)
        or len(ports) < 2
    ):
        _fail("Multiple binding form requires two or more attachments")
    return profiles, ports


def validate(data):
    profiles, ports = _collections(data)
    names = set()
    for forwarding in profiles:
        if not isinstance(forwarding, dict) or set(forwarding) - {"companion-frame"} != {
            "name",
            "macsec-frame",
        }:
            _fail("Expected a named MACsec frame forwarding rule")
        name = forwarding["name"]
        if not isinstance(name, str) or not _NAME.fullmatch(name) or name in names:
            _fail("Invalid or duplicate EOS forwarding profile name")
        names.add(name)
        _frame(forwarding["macsec-frame"])
        if "companion-frame" in forwarding:
            rules = forwarding["companion-frame"]
            if not isinstance(rules, list) or not rules:
                _fail()
            seen = set()
            for rule in rules:
                if not isinstance(rule, dict) or set(rule) != {"protocol", "tagging", "action"}:
                    _fail()
                protocol = rule["protocol"]
                if not isinstance(protocol, str) or protocol not in _COMPANIONS or protocol in seen:
                    _fail("Conflicting or unsupported companion protocol")
                seen.add(protocol)
                _frame({key: rule[key] for key in ("tagging", "action")})
    attached = set()
    interfaces = set()
    for attachment in ports:
        if not isinstance(attachment, dict) or set(attachment) != {"interface", "profile"}:
            _fail("Expected one profile name per Ethernet attachment")
        interface = attachment["interface"]
        if (
            not isinstance(interface, str)
            or not _INTERFACE.fullmatch(interface)
            or interface in interfaces
        ):
            _fail("Expected a unique canonical Ethernet port or subinterface")
        interfaces.add(interface)
        if not isinstance(attachment["profile"], str) or attachment["profile"] not in names:
            _fail("The Ethernet attachment must reference a declared forwarding profile")
        attached.add(attachment["profile"])
    if attached != names:
        _fail("An EOS forwarding profile lacks an Ethernet attachment")
    return data


def attachments(data):
    return _collections(data)[1]


class Projection:
    """Retain the original single-binding shape for existing clients."""

    def __init__(self, profile=PROFILE):
        if profile not in PROFILES:
            _fail("EOS L2 forwarding requires EOS")
        self.profile = profile
        self.header = False
        self.profiles = {}
        self.attachments = {}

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
            name = line.removeprefix("forwarding profile ")
            if (
                not self.header
                or name == line
                or not _NAME.fullmatch(name)
                or name in self.profiles
            ):
                _fail("Expected a unique scoped forwarding profile")
            self.profiles[name] = {"name": name}
            return True
        if (
            len(parents) == 2
            and parents[0] == "l2-protocol"
            and parents[1].startswith("forwarding profile ")
        ):
            name = parents[1].removeprefix("forwarding profile ")
            match = _RULE.fullmatch(line)
            if not match or name not in self.profiles:
                _fail("Unsupported EOS forwarding command or scope")
            row = self.profiles[name]
            frame = {"tagging": match[2] or "all", "action": "forward"}
            if match[1] == "macsec":
                if "macsec-frame" in row:
                    _fail("Duplicate MACsec frame selection")
                row["macsec-frame"] = frame
            else:
                row.setdefault("companion-frame", []).append({"protocol": match[1], **frame})
            return True
        if (
            len(parents) == 1
            and parents[0].startswith("interface ")
            and line.startswith("l2-protocol forwarding profile ")
        ):
            interface = parents[0].removeprefix("interface ")
            if interface in self.attachments:
                _fail("Duplicate Ethernet forwarding profile attachment")
            self.attachments[interface] = {
                "interface": interface,
                "profile": line.removeprefix("l2-protocol forwarding profile "),
            }
            return True
        if parents and parents[0] == "l2-protocol":
            _fail("Unsupported nested EOS L2 forwarding command")
        return False

    def data(self):
        if not self.header and not self.attachments:
            return None
        if not self.header or not self.profiles or not self.attachments:
            _fail("L2 forwarding needs a profile, MACsec frame rule and Ethernet binding")
        profiles = list(self.profiles.values())
        ports = sorted(self.attachments.values(), key=lambda row: row["interface"])
        if len(profiles) == len(ports) == 1:
            return validate(
                {"profile": self.profile, "forwarding-profile": profiles[0], "attachment": ports[0]}
            )
        return validate(
            {
                "profile": self.profile,
                "profile-set": {"forwarding-profile": profiles, "attachment": ports},
            }
        )


def _command(protocol, rule):
    selector = "" if rule["tagging"] == "all" else " " + rule["tagging"]
    return f"      {protocol}{selector} forward\n"


def render_definitions(profile, data):
    if profile != PROFILE:
        _fail("EOS L2 forwarding profile mismatch")
    profiles, _ = _collections(validate(data))
    lines = ["l2-protocol\n"]
    for row in profiles:
        lines.append(f"   forwarding profile {row['name']}\n")
        lines.append(_command("macsec", row["macsec-frame"]))
        for rule in row.get("companion-frame", []):
            lines.append(_command(rule["protocol"], rule))
    return "".join(lines)


def interface_commands(profile, data):
    if profile != PROFILE:
        _fail("EOS L2 forwarding profile mismatch")
    return {
        row["interface"]: ["l2-protocol forwarding profile " + row["profile"]]
        for row in attachments(validate(data))
    }


def render(profile, data):
    return render_definitions(profile, data) + "".join(
        f"interface {name}\n   {lines[0]}\n"
        for name, lines in interface_commands(profile, data).items()
    )
