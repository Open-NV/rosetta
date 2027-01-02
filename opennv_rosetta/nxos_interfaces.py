"""Canonical NX-OS interface identifiers shared by routing and relay commands."""

import re

from .model import ConfigError


def source_interface(value):
    """Keep the source distinct from the next hop or outgoing interface."""
    if not isinstance(value, str):
        raise ConfigError("Invalid NX-OS source interface")
    match = re.fullmatch(
        r"(loopback|ethernet|port-channel|vlan) ?(0|[1-9][0-9]{0,3}(?:/[1-9][0-9]{0,2}){0,2})",
        value,
        re.IGNORECASE | re.ASCII,
    )
    if match:
        kind, number = match[1].lower(), match[2]
        if kind == "ethernet" and "/" in number:
            return "Ethernet" + number
        if "/" not in number:
            if kind == "loopback" and int(number) <= 1023:
                return "Loopback" + number
            if kind == "vlan" and 1 <= int(number) <= 4094:
                return "Vlan" + number
            if kind == "port-channel" and 1 <= int(number) <= 4096:
                return "port-channel" + number
    raise ConfigError("Unsupported NX-OS source interface")
