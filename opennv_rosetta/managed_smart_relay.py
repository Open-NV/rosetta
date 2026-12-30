"""Narrow IOS XE Catalyst SD-WAN DHCP smart-relay support.

Cisco defines smart relay as a global DHCPv4 relay setting. The enabled
setting walks secondary IPv4 interface addresses after unanswered requests.
Configure helper targets separately.
"""

from __future__ import annotations

from ipaddress import ip_interface

from .model import ConfigError

PROFILE = "iosxe_sdwan"
LEAF = "smart-relay"


def validate(device: dict) -> None:
    """Validate smart relay when its explicit leaf exists in a device model."""
    relay = device.get("dhcp-relay")
    if not isinstance(relay, dict):
        return
    global_cfg = relay.get("global", {})
    if not isinstance(global_cfg, dict) or LEAF not in global_cfg:
        return
    enabled = global_cfg[LEAF]
    if type(enabled) is not bool or global_cfg.get("profile") != PROFILE:
        raise ConfigError("DHCP smart relay needs the managed IOS XE profile and boolean state")
    helpers = relay.get("relay", [])
    if any(
        row.get("profile") != PROFILE
        or row.get("kind") != "udp-broadcast-helper"
        or row.get("family") != "ipv4"
        for row in helpers
    ):
        raise ConfigError("Managed DHCP smart relay cannot mix relay profiles")
    if not enabled:
        return
    if not helpers:
        raise ConfigError("Enabled DHCP smart relay requires an IPv4 helper")

    interfaces = {
        row.get("name"): row.get("config", {})
        for row in device.get("interfaces", {}).get("interface", [])
        if isinstance(row, dict)
    }
    for helper in helpers:
        config = interfaces.get(helper.get("interface"), {})
        if (
            not isinstance(config, dict)
            or not config.get("vrf")
            or config["vrf"] != helper.get("interface-vrf")
        ):
            raise ConfigError("Smart relay requires the helper interface in the same service VPN")
        addresses = config.get("address", [])
        ipv4 = []
        for value in addresses:
            try:
                parsed = ip_interface(value)
            except (TypeError, ValueError) as error:
                raise ConfigError("Invalid smart relay interface address") from error
            if parsed.version == 4:
                ipv4.append(parsed)
        # The existing interface projection stores addresses in CLI order but
        # does not carry an explicit primary/secondary bit. Native parsing
        # enforces that order, so two IPv4 addresses prove a secondary exists.
        if len({address.ip for address in ipv4}) != len(ipv4):
            raise ConfigError("Smart relay requires distinct interface addresses")
        if len(ipv4) < 2:
            raise ConfigError(
                "Enabled DHCP smart relay requires primary and secondary IPv4 addresses "
                "on every helper interface"
            )


def render(profile: str, enabled: bool | None) -> str:
    """Render explicit global state; None means no smart-relay command."""
    if enabled is None:
        return ""
    if profile != PROFILE or type(enabled) is not bool:
        raise ConfigError("Invalid managed DHCP smart-relay state")
    return ("ip dhcp smart-relay" if enabled else "no ip dhcp smart-relay") + "\n"
