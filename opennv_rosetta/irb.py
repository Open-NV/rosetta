"""Explicit bridge gateway MAC and BDI tag. No inference of distributed behavior."""

import re

from .model import ConfigError
from .xr_interfaces import bvi_name

NAMES = {"iosxr": r"BVI[1-9][0-9]{0,9}", "iosxe": r"BDI[1-9][0-9]{0,4}"}


def _mac(value, profile):
    pattern = r"[0-9A-Fa-f]{1,4}" if profile == "iosxr" else r"[0-9A-Fa-f]{4}"
    parts = value.split(".")
    if len(parts) != 3 or any(not re.fullmatch(pattern, p) for p in parts):
        raise ConfigError("Expected dotted bridge gateway MAC")
    address = ".".join(p.zfill(4).lower() for p in parts)
    if int(address[:2], 16) & 1 or address == "0000.0000.0000":
        raise ConfigError("Expected nonzero individual gateway MAC")
    return address


def consume(profile, name, line, cfg):
    if profile not in NAMES or not re.fullmatch(NAMES[profile], name):
        return False
    if match := re.fullmatch(r"mac-address (\S+)", line):
        key, value = "mac-address", _mac(match[1], profile)
    elif profile == "iosxe" and (
        match := re.fullmatch(r"encapsulation dot1[qQ] ([1-9][0-9]{0,3})", line)
    ):
        key, value = "vlan", int(match[1])
    else:
        return False
    row = cfg.setdefault("irb-gateway", {"profile": profile})
    if key in row:
        raise ConfigError("Duplicate bridge gateway setting")
    row[key] = value
    return True


def validate(name, cfg):
    if name.upper().startswith("BVI"):
        bvi_name(name)
        if (
            cfg.keys()
            & {
                "channel-group",
                "mode",
                "access-vlan",
                "trunk-allowed",
                "dot1q",
                "ip-tunnel",
                "xr-efp",
                "xr-l2transport",
            }
            or cfg.get("routed") is False
        ):
            raise ConfigError("Expected a routed BVI interface")
    row = cfg.get("irb-gateway")
    if row is None:
        return
    profile = row["profile"]
    if (
        not re.fullmatch(NAMES[profile], name)
        or len(row) < 2
        or cfg.keys()
        & {
            "channel-group",
            "mode",
            "access-vlan",
            "trunk-allowed",
            "dot1q",
            "ip-tunnel",
            "xr-efp",
            "xr-l2transport",
        }
    ):
        raise ConfigError("Expected a routed bridge gateway interface")
    if "vlan" in row and profile != "iosxe":
        raise ConfigError("Only an IOS XE BDI carries the modeled encapsulation")
    if "mac-address" in row and row["mac-address"] != _mac(row["mac-address"], profile):
        raise ConfigError("Use canonical dotted MAC octets")


def lines(profile, cfg):
    row = cfg["irb-gateway"]
    if profile != row["profile"]:
        raise ConfigError("Bridge gateway configuration requires its source platform")
    if "mac-address" in row:
        yield " mac-address " + row["mac-address"]
    if "vlan" in row:
        yield f" encapsulation dot1Q {row['vlan']}"
