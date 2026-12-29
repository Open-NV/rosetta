"""Dynamic address requests on explicitly qualified Ethernet interfaces."""

from __future__ import annotations

import re
from ipaddress import ip_interface

from . import ethernet
from .model import ConfigError

_PORTS = {
    "ios": ethernet.CATALYST,
    "iosxe": ethernet.CATALYST,
    "iosxe_sdwan": ethernet.CATALYST,
    "nxos": rf"(?:{ethernet.PORTS['nxos']}|mgmt0|Vlan[1-9][0-9]{{0,3}})",
    "eos": ethernet.PORTS["eos"],
    "iosxr": r"(?:MgmtEth[0-9]+/(?:RP|RSP)?[0-9]+/CPU[0-9]+/[0-9]+|BVI[1-9][0-9]{0,8})",
    "vyos": r"eth[0-9]+(?:\.[1-9][0-9]{0,3})?",
}
_V6 = {"ios", "iosxe", "nxos", "iosxr", "vyos"}


def consume(profile: str, command: str, config: dict) -> bool:
    if profile not in _PORTS:
        return False
    v4 = "ipv4 address dhcp" if profile == "iosxr" else "ip address dhcp"
    if profile == "vyos":
        keys = {"address dhcp": ("ipv4",), "address dhcpv6": ("ipv6",)}
    else:
        keys = {v4: ("ipv4",)}
        if profile in _V6:
            keys["ipv6 address dhcp"] = ("ipv6",)
        if profile in {"ios", "iosxe"}:
            keys["ipv6 address dhcp rapid-commit"] = ("ipv6", "rapid-commit")
        if profile == "nxos":
            keys["ipv6 address use-link-local-only"] = ("link-local-only",)
    if command not in keys:
        return False
    client = config.setdefault("address-client", {"profile": profile})
    for key in keys[command]:
        if key in client:
            raise ConfigError("Repeated dynamic address request")
        client[key] = True
    return True


def validate(device: dict) -> None:
    for port in device.get("interfaces", {}).get("interface", ()):
        cfg = port.get("config", {})
        if "address-client" not in cfg:
            continue
        client = cfg["address-client"]
        profile = client.get("profile")
        name = port["name"]
        if profile not in _PORTS or not re.fullmatch(_PORTS[profile], name, re.I):
            raise ConfigError("Unqualified DHCP client interface")
        if name.lower().startswith("vlan") and int(name[4:]) > 4094:
            raise ConfigError("Invalid DHCP client SVI")
        if not {"ipv4", "ipv6"}.intersection(client) or any(
            v is not True for k, v in client.items() if k != "profile"
        ):
            raise ConfigError("Expected an explicit DHCP client request")
        if "ipv6" in client and profile not in _V6:
            raise ConfigError("Unqualified DHCPv6 client profile")
        if "rapid-commit" in client and (profile not in {"ios", "iosxe"} or "ipv6" not in client):
            raise ConfigError("Rapid Commit needs an IOS or IOS XE DHCPv6 client")
        if ("link-local-only" in client) != (profile == "nxos" and "ipv6" in client):
            raise ConfigError("NX-OS DHCPv6 client requires the link-local prerequisite")
        if profile == "nxos" and any(
            row.get("profile") == "nxos"
            for group in ("dhcp-relay", "dhcpv6")
            for row in device.get(group, {}).get("relay", ())
        ):
            raise ConfigError("NX-OS DHCP client and relay cannot share a switch")
        if profile != "vyos" and any(
            f"ipv{ip_interface(addr).version}" in client for addr in cfg.get("address", ())
        ):
            raise ConfigError("Unqualified mix of static and dynamic addresses for one family")
        if "aggregate-id" in cfg:
            raise ConfigError("DHCP client on a port-channel member")


def lines(target: str, config: dict) -> list[str]:
    if "address-client" not in config:
        return []
    client = config["address-client"]
    if target != client["profile"]:
        raise ConfigError("DHCP client requires its source profile")
    if target == "vyos":
        return [
            "address " + key
            for family, key in (("ipv4", "dhcp"), ("ipv6", "dhcpv6"))
            if client.get(family)
        ]
    result = []
    if client.get("ipv4"):
        result.append("ipv4 address dhcp" if target == "iosxr" else "ip address dhcp")
    if client.get("link-local-only"):
        result.append("ipv6 address use-link-local-only")
    if client.get("ipv6"):
        result.append("ipv6 address dhcp" + (" rapid-commit" if client.get("rapid-commit") else ""))
    return result
