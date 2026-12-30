"""Offline, explicitly unqualified C-NIM DHCP snooping candidate.

This extension preserves a small documented IOS XE CLI subset for review. It
does not claim that Cisco SD-WAN Manager qualifies or accepts these commands.
"""

from __future__ import annotations

import re


class CandidateError(ValueError):
    """Malformed or out-of-scope C-NIM DHCP snooping candidate."""


PLATFORM = "C8300"
MODULE = "C-NIM-8T"
IOSXE_MINIMUM = "17.11.1a"
MANAGER_MINIMUM = "20.11.1"
TEMPLATE_STATUS = "unqualified"
ROOT = "opennv-managed-cnim-snooping:candidate"
MAX_INPUT = 131072
_PORT = re.compile(r"GigabitEthernet0/1/[0-7]")
_VLAN = re.compile(r"[1-9][0-9]{0,3}")


def _fail() -> None:
    raise CandidateError("Invalid or out-of-scope C-NIM DHCP snooping candidate")


def _vlan(value: object) -> str:
    if not isinstance(value, str) or not _VLAN.fullmatch(value) or int(value) > 4094:
        _fail()
    return value


def validate(data: object) -> dict:
    """Validate a fixed C8300/C-NIM-8T controller-mode review candidate."""
    required = {
        "platform",
        "module",
        "iosxe-minimum",
        "manager-minimum",
        "template-status",
        "enabled",
        "vlans",
        "ports",
    }
    if not isinstance(data, dict) or set(data) != required:
        _fail()
    if (
        data["platform"] != PLATFORM
        or data["module"] != MODULE
        or data["iosxe-minimum"] != IOSXE_MINIMUM
        or data["manager-minimum"] != MANAGER_MINIMUM
        or data["template-status"] != TEMPLATE_STATUS
        or data["enabled"] != "enabled"
    ):
        _fail()
    vlans = data["vlans"]
    ports = data["ports"]
    if not isinstance(vlans, list) or not isinstance(ports, list):
        _fail()
    if not vlans and not ports:
        _fail()
    normalized_vlans = []
    seen_vlans = set()
    for vlan in vlans:
        value = _vlan(vlan)
        if value in seen_vlans:
            _fail()
        seen_vlans.add(value)
        normalized_vlans.append(value)
    normalized_ports = []
    seen_ports: set[str] = set()
    for row in ports:
        if not isinstance(row, dict) or set(row) != {"port", "trust"}:
            _fail()
        port = row["port"]
        trust = row["trust"]
        if (
            not isinstance(port, str)
            or not _PORT.fullmatch(port)
            or port in seen_ports
            or not isinstance(trust, str)
            or trust not in {"trusted", "untrusted"}
        ):
            _fail()
        seen_ports.add(port)
        normalized_ports.append({"port": port, "trust": trust})
    return {**data, "vlans": normalized_vlans, "ports": normalized_ports}


def parse(native: str) -> dict:
    """Parse the bounded global, VLAN, and physical-port CLI candidate."""
    if not isinstance(native, str) or len(native) > MAX_INPUT:
        _fail()
    if re.search(r"[\x00\v\f\x1c-\x1e\x85\u2028\u2029]", native):
        _fail()
    text = native.replace("\r\n", "\n")
    if "\r" in text:
        _fail()
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    if not lines:
        _fail()
    enabled = False
    vlans: list[str] = []
    seen_vlans = set()
    ports: list[dict] = []
    active_port: str | None = None
    for line in lines:
        if line == "ip dhcp snooping" and not enabled and active_port is None:
            enabled = True
            continue
        match = re.fullmatch(r"ip dhcp snooping vlan ([1-9][0-9]{0,3})", line)
        if match and enabled and active_port is None:
            vlan = _vlan(match[1])
            if vlan in seen_vlans:
                _fail()
            seen_vlans.add(vlan)
            vlans.append(vlan)
            continue
        match = re.fullmatch(r"interface (GigabitEthernet0/1/[0-7])", line)
        if match and enabled and active_port is None:
            active_port = match[1]
            continue
        match = re.fullmatch(r" +(?:(no) )?ip dhcp snooping trust", line)
        if match and active_port is not None:
            if any(row["port"] == active_port for row in ports):
                _fail()
            ports.append({"port": active_port, "trust": "untrusted" if match[1] else "trusted"})
            active_port = None
            continue
        _fail()
    if active_port is not None or not enabled:
        _fail()
    return validate(
        {
            "platform": PLATFORM,
            "module": MODULE,
            "iosxe-minimum": IOSXE_MINIMUM,
            "manager-minimum": MANAGER_MINIMUM,
            "template-status": TEMPLATE_STATUS,
            "enabled": "enabled",
            "vlans": vlans,
            "ports": ports,
        }
    )


def render_candidate(data: object) -> str:
    """Render candidate CLI for Manager preview and device-side review only."""
    candidate = validate(data)
    lines = ["ip dhcp snooping"]
    lines.extend("ip dhcp snooping vlan " + vlan for vlan in candidate["vlans"])
    for row in candidate["ports"]:
        lines.append("interface " + row["port"])
        if row["trust"] == "trusted":
            lines.append(" ip dhcp snooping trust")
        else:
            lines.append(" no ip dhcp snooping trust")
    return "\n".join(lines) + "\n"
