"""Explicit DHCP gateway address selection on Cisco and Arista Ethernet networks."""

from __future__ import annotations

import re
from ipaddress import ip_address, ip_interface

from .model import ConfigError

_GLOBALS = {
    "ios": {"smart-relay": "ip dhcp smart-relay"},
    "iosxe": {"smart-relay": "ip dhcp smart-relay"},
    "iosxe_sdwan": {"smart-relay": "ip dhcp smart-relay"},
    "nxos": {
        "smart-relay": "ip dhcp smart-relay global",
        "ipv6-smart-relay": "ipv6 dhcp smart-relay global",
    },
    "eos": {"smart-relay": "ip dhcp relay all-subnets default"},
}
_PORTS = {
    "nxos": {"ipv4": "ip dhcp smart-relay", "ipv6": "ipv6 dhcp smart-relay"},
    "eos": {"ipv4": "ip dhcp relay all-subnets"},
}
_SUBNET = "ip dhcp relay subnet-selection "
FAMILIES = {"ipv4": "smart-relay", "ipv6": "ipv6-smart-relay"}


def _state(line, names):
    for key, command in names.items():
        if line in (command, "no " + command):
            return key, line == command
    return None


def global_command(profile, line):
    return _state(line, _GLOBALS.get(profile, {}))


def port_command(profile, interface, line):
    row = {"interface": interface, "profile": profile}
    if profile == "nxos" and line.startswith(_SUBNET):
        return {**row, "family": "ipv4", "subnet-selection": line[len(_SUBNET) :]}
    setting = _state(line, _PORTS.get(profile, {}))
    if setting is None:
        return None
    family, enabled = setting
    return {**row, "family": family, "smart-relay": enabled}


def _check_port(row):
    if not isinstance(row, dict):
        raise ConfigError("Expected a DHCP selection binding")
    profile, name, family = (row.get(k) for k in ("profile", "interface", "family"))
    if (
        profile not in ("eos", "nxos")
        or not isinstance(family, str)
        or family not in _PORTS[profile]
    ):
        raise ConfigError("Unsupported interface smart relay profile or family")
    physical = (
        r"Ethernet[1-9]\d*/[1-9]\d*(?:/[1-9]\d*)?|port-channel[1-9]\d*"
        if profile == "nxos"
        else r"Ethernet[1-9]\d*(?:/[1-9]\d*){0,2}|Port-Channel[1-9]\d*"
    )
    if not isinstance(name, str) or not re.fullmatch(
        rf"(?:{physical})(?:\.[1-9]\d*)?|Vlan[1-9]\d{{0,3}}", name, re.ASCII
    ):
        raise ConfigError("Expected Ethernet, port channel or VLAN for DHCP address selection")
    if name.startswith("Vlan") and int(name[4:]) > 4094:
        raise ConfigError("Invalid relay VLAN interface")
    fields = set(row) - {"profile", "family", "interface"}
    if fields == {"smart-relay"} and type(row["smart-relay"]) is bool:
        return
    if profile == "nxos" and family == "ipv4" and fields == {"subnet-selection"}:
        try:
            address = ip_address(row["subnet-selection"])
        except (TypeError, ValueError):
            raise ConfigError("Invalid DHCP subnet selection address") from None
        if (
            address.version == 4
            and str(address) == row["subnet-selection"]
            and not (
                address.is_loopback
                or address.is_multicast
                or address.is_unspecified
                or address.is_reserved
                or address.is_link_local
                or address.packed[0] == 0
            )
        ):
            return
    raise ConfigError("Expected one valid DHCP address selection method per interface and family")


def validate(model):
    global_cfg = model.get("global", {})
    bindings = model.get("address-selection", [])
    if not isinstance(bindings, list) or ("address-selection" in model and not bindings):
        raise ConfigError("Expected DHCP address selection bindings")
    profiles = set()
    if global_cfg:
        profile = global_cfg.get("profile")
        if not isinstance(profile, str) or profile not in _GLOBALS:
            raise ConfigError("Unsupported global DHCP profile")
        for field in FAMILIES.values():
            if field in global_cfg and (
                field not in _GLOBALS[profile] or type(global_cfg[field]) is not bool
            ):
                raise ConfigError("Unsupported global smart relay state")
        profiles.add(profile)
    seen = set()
    for row in bindings:
        _check_port(row)
        key = row["interface"], row["family"]
        if key in seen:
            raise ConfigError("Conflicting DHCP address selection on an interface")
        seen.add(key)
        profiles.add(row["profile"])
    if bindings or any(key in global_cfg for key in FAMILIES.values()):
        profiles.update(row["profile"] for row in model.get("relay", []))
        if len(profiles) != 1:
            raise ConfigError("DHCP address selection cannot mix profiles")


def global_lines(profile, config):
    for key, command in _GLOBALS.get(profile, {}).items():
        if key in config:
            yield ("" if config[key] else "no ") + command


def port_line(row):
    if "subnet-selection" in row:
        return _SUBNET + row["subnet-selection"]
    return ("" if row["smart-relay"] else "no ") + _PORTS[row["profile"]][row["family"]]


def issues(device):
    """Check whether the supplied config contains helpers and usable source subnets."""
    relay = device.get("dhcp-relay", {})
    settings = relay.get("global", {})
    overrides = {
        (row["interface"], row["family"]): row for row in relay.get("address-selection", [])
    }
    if not overrides and not any(settings.get(key) for key in FAMILIES.values()):
        return set()
    addresses = {
        item["name"]: [ip_interface(a) for a in item["config"].get("address", [])]
        for item in device.get("interfaces", {}).get("interface", [])
    }
    targets = {
        "ipv4": {row["interface"] for row in relay.get("relay", [])},
        "ipv6": {row["interface"] for row in device.get("dhcpv6", {}).get("relay", [])},
    }
    findings = set()
    for family, field in FAMILIES.items():
        helpers = targets[family]
        enabled = bool(settings.get(field))
        if enabled and not helpers:
            findings.add(f"dhcp-{family}-smart-relay-helper-missing")
        ports = helpers | {port for port, af in overrides if af == family}
        for port in ports:
            row = overrides.get((port, family), {})
            fixed = row.get("subnet-selection")
            if not fixed and not row.get("smart-relay", enabled):
                continue
            if port not in helpers:
                findings.add(f"dhcp-{family}-smart-relay-helper-missing")
            ips = [
                a
                for a in addresses.get(port, [])
                if a.version == (4 if family == "ipv4" else 6)
                and not (
                    a.ip.is_link_local
                    or a.ip.is_multicast
                    or a.ip.is_unspecified
                    or a.ip.is_loopback
                )
            ]
            if fixed:
                if fixed not in {str(a.ip) for a in ips}:
                    findings.add("nxos-dhcp-subnet-selection-address-missing")
            elif not ips or not any(not ips[0].network.overlaps(a.network) for a in ips[1:]):
                findings.add(f"dhcp-{family}-smart-relay-additional-subnet-missing")
    return findings
