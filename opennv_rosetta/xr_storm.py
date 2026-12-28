"""IOS XR L2VPN attachment-circuit storm-control configuration."""

from __future__ import annotations

import re

from .model import ConfigError
from .native import Statement

PROFILES = {"iosxr"}
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,63}")
_ETHERNET = re.compile(
    r"(?:GigabitEthernet|TenGigE|FortyGigE|HundredGigE|FourHundredGigE)"
    r"[0-9]+(?:/[0-9]+){3}"
)
_RATE = re.compile(r"[1-9][0-9]{0,9}")
_KINDS = {"broadcast", "multicast", "unknown-unicast"}
_RANGES = {"pps": (50, 160000), "kbps": (100, 1280000)}


def _fail(message: str = "Unsupported IOS XR L2VPN storm-control configuration") -> None:
    raise ConfigError(message)


def _rate(unit: str, text: str) -> int:
    if unit not in _RANGES or not isinstance(text, str) or not _RATE.fullmatch(text):
        _fail("Invalid IOS XR storm-control rate")
    value = int(text)
    low, high = _RANGES[unit]
    if not low <= value <= high:
        _fail("IOS XR storm-control rate out of range")
    return value


def _key_name(value: str) -> str:
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        _fail("Invalid IOS XR L2VPN identifier")
    return value


def validate(data: dict) -> None:
    if not isinstance(data, dict) or data.get("profile") != "iosxr":
        _fail("Expected IOS XR storm-control data")
    if set(data) != {"profile", "bridge-group"}:
        _fail("Invalid IOS XR storm-control shape")
    groups = data["bridge-group"]
    if not isinstance(groups, list) or not groups:
        _fail("Storm-control data has no bridge groups")
    seen_groups = set()
    for group in groups:
        if not isinstance(group, dict) or set(group) != {"name", "bridge-domain"}:
            _fail()
        group_name = _key_name(group["name"])
        if group_name in seen_groups:
            _fail("Duplicate IOS XR bridge group")
        seen_groups.add(group_name)
        domains = group["bridge-domain"]
        if not isinstance(domains, list) or not domains:
            _fail("Storm-control bridge group has no bridge domain")
        seen_domains = set()
        for domain in domains:
            if not isinstance(domain, dict) or set(domain) != {"name", "attachment-circuit"}:
                _fail()
            domain_name = _key_name(domain["name"])
            if domain_name in seen_domains:
                _fail("Duplicate IOS XR bridge domain")
            seen_domains.add(domain_name)
            attachments = domain["attachment-circuit"]
            if not isinstance(attachments, list) or not attachments:
                _fail("Storm-control bridge domain has no attachment circuit")
            seen_interfaces = set()
            for attachment in attachments:
                if not isinstance(attachment, dict) or set(attachment) != {
                    "interface",
                    "threshold",
                }:
                    _fail()
                interface = attachment["interface"]
                if not isinstance(interface, str) or not _ETHERNET.fullmatch(interface):
                    _fail("Only physical IOS XR Ethernet attachment circuits are modeled")
                if interface in seen_interfaces:
                    _fail("Duplicate IOS XR attachment circuit")
                seen_interfaces.add(interface)
                thresholds = attachment["threshold"]
                if not isinstance(thresholds, list) or not thresholds:
                    _fail("Attachment circuit has no storm-control threshold")
                seen_kinds = set()
                for threshold in thresholds:
                    if not isinstance(threshold, dict) or set(threshold) != {
                        "kind",
                        "unit",
                        "rate",
                    }:
                        _fail()
                    kind = threshold["kind"]
                    if not isinstance(kind, str) or kind not in _KINDS or kind in seen_kinds:
                        _fail("Unsupported or duplicate IOS XR traffic type")
                    seen_kinds.add(kind)
                    rate = threshold["rate"]
                    unit = threshold["unit"]
                    if type(rate) is not int or not isinstance(unit, str):
                        _fail("Invalid IOS XR storm-control rate")
                    if unit not in _RANGES:
                        _fail("Invalid IOS XR storm-control unit")
                    low, high = _RANGES[unit]
                    if not low <= rate <= high:
                        _fail("IOS XR storm-control rate out of range")


class Projection:
    """Consume only storm-control under one IOS XR L2VPN bridge AC."""

    def __init__(self, profile: str):
        if profile not in PROFILES:
            raise ConfigError("Unsupported IOS XR storm-control profile")
        self.profile = profile
        self.config: dict = {"profile": profile, "bridge-group": []}
        self.pending_interface: tuple[str, str, str, tuple[str, ...]] | None = None

    def _attachment(self, group_name: str, domain_name: str, interface: str) -> dict:
        group_name = _key_name(group_name)
        domain_name = _key_name(domain_name)
        if not _ETHERNET.fullmatch(interface):
            _fail("Only physical IOS XR Ethernet attachment circuits are modeled")
        groups = self.config["bridge-group"]
        group = next((row for row in groups if row["name"] == group_name), None)
        if group is None:
            group = {"name": group_name, "bridge-domain": []}
            groups.append(group)
        domains = group["bridge-domain"]
        domain = next((row for row in domains if row["name"] == domain_name), None)
        if domain is None:
            domain = {"name": domain_name, "attachment-circuit": []}
            domains.append(domain)
        attachments = domain["attachment-circuit"]
        attachment = next((row for row in attachments if row["interface"] == interface), None)
        if attachment is None:
            attachment = {"interface": interface, "threshold": []}
            attachments.append(attachment)
        return attachment

    def consume(self, statement: Statement) -> bool:
        if not isinstance(statement, Statement):
            return False
        pending = self.pending_interface
        self.pending_interface = None
        if pending and pending[-1] != statement.parents:
            _fail("Empty attachment circuit")
        if statement.command.startswith("no storm-control"):
            _fail("Deletion commands are not persistent storm-control candidates")
        if not statement.command.startswith("storm-control"):
            if (
                len(statement.parents) == 3
                and statement.parents[0] == "l2vpn"
                and re.fullmatch(r"bridge group \S+", statement.parents[1])
                and re.fullmatch(r"bridge-domain \S+", statement.parents[2])
                and (header := re.fullmatch(r"interface (\S+)", statement.command))
            ):
                self.pending_interface = (
                    statement.parents[1].removeprefix("bridge group "),
                    statement.parents[2].removeprefix("bridge-domain "),
                    header[1],
                    statement.parents + (statement.command,),
                )
                return True
            return False
        parents = statement.parents
        if (
            len(parents) != 4
            or parents[0] != "l2vpn"
            or not re.fullmatch(r"bridge group \S+", parents[1])
            or not re.fullmatch(r"bridge-domain \S+", parents[2])
            or not re.fullmatch(r"interface \S+", parents[3])
        ):
            _fail("Storm control must be scoped to an L2VPN bridge attachment circuit")
        group_name = parents[1].removeprefix("bridge group ")
        domain_name = parents[2].removeprefix("bridge-domain ")
        interface = parents[3].removeprefix("interface ")
        if pending is not None:
            pending_group, pending_domain, pending_interface, pending_parents = pending
            if (group_name, domain_name, interface) != (
                pending_group,
                pending_domain,
                pending_interface,
            ) or pending_parents != parents:
                _fail("Storm-control does not match its attachment-circuit header")
        match = re.fullmatch(
            r"storm-control (broadcast|multicast|unknown-unicast) (pps|kbps) ([0-9]+)",
            statement.command,
        )
        if not match:
            _fail()
        kind, unit, raw_rate = match.groups()
        value = _rate(unit, raw_rate)
        attachment = self._attachment(group_name, domain_name, interface)
        if any(row["kind"] == kind for row in attachment["threshold"]):
            _fail("Duplicate IOS XR storm-control traffic type")
        attachment["threshold"].append({"kind": kind, "unit": unit, "rate": value})
        return True

    def data(self) -> dict | None:
        if self.pending_interface is not None:
            _fail("Empty attachment circuit")
        if not self.config["bridge-group"]:
            return None
        validate(self.config)
        return self.config


def render(profile: str, data: dict) -> str:
    if profile != "iosxr":
        _fail("Unsupported IOS XR storm-control profile")
    validate(data)
    output = ["l2vpn"]
    for group in data["bridge-group"]:
        output.append(f" bridge group {group['name']}")
        for domain in group["bridge-domain"]:
            output.append(f"  bridge-domain {domain['name']}")
            for attachment in domain["attachment-circuit"]:
                output.append(f"   interface {attachment['interface']}")
                for threshold in attachment["threshold"]:
                    output.append(
                        f"    storm-control {threshold['kind']} {threshold['unit']} "
                        f"{threshold['rate']}"
                    )
    return "\n".join(output) + "\n"
