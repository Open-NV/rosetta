"""Explicit Ethernet aggregation controls for Catalyst, Nexus and EOS.

The member selection and port-channel configuration are independent inputs.
Managed XE and XR have different commands and separate projections.
"""

from __future__ import annotations

import re
from collections import Counter

from .model import ConfigError

PROFILES = {"ios", "iosxe", "nxos", "eos"}
_SYSTEM_ID = re.compile(r"[0-9a-fA-F][02468aAcCeE][0-9a-fA-F]{2}(?:\.[0-9a-fA-F]{4}){2}")
_CHANNEL = re.compile(r"(?ai)port-channel *([1-9][0-9]{0,4})")
_CATALYST = re.compile(
    r"(?ai)(?:Ethernet|FastEthernet|GigabitEthernet|TenGigabitEthernet|"
    r"TwentyFiveGigE|FortyGigabitEthernet|HundredGigE|Fa|Gi|Te|Twe|Fo|Hu)"
    r"[0-9]+(?:/[0-9]+){1,4}"
)
_PORT = {
    "ios": _CATALYST,
    "iosxe": _CATALYST,
    "eos": re.compile(r"(?ai)Ethernet[0-9]+(?:/[0-9]+){0,2}"),
    "nxos": re.compile(r"(?ai)Ethernet[0-9]+/[0-9]+(?:/[0-9]+)?"),
}
_SYSTEM = {
    "system-priority": "lacp system-priority",
    "min-links-review-interval": "port-channel min-links review interval",
}
_MEMBER = {"port-priority": "lacp port-priority", "rate": "lacp rate"}
_GROUP = {
    "min-links": "port-channel min-links",
    "max-bundle": "lacp max-bundle",
    "suspend-individual": "lacp suspend-individual",
    "fallback-mode": "port-channel lacp fallback",
    "fallback-timeout": "port-channel lacp fallback timeout",
}


def aggregate_id(name):
    match = _CHANNEL.fullmatch(name) if isinstance(name, str) else None
    if match and int(match[1]) <= 65535:
        return int(match[1])
    return None


def _commands(profile, scope, name=None):
    """Single source of truth for both native spelling and value domain."""
    if not isinstance(profile, str) or profile not in PROFILES:
        raise ConfigError("Unknown LACP control profile")
    low = 0 if profile == "eos" else 1
    if scope == "system":
        yield "system-priority", _SYSTEM["system-priority"], (low, 65535)
        if profile == "eos":
            yield "min-links-review-interval", _SYSTEM["min-links-review-interval"], (0, 600)
        return
    group = aggregate_id(name)
    if group is None:
        if not isinstance(name, str) or not _PORT[profile].fullmatch(name):
            raise ConfigError("LACP member controls require physical Ethernet")
        yield "port-priority", _MEMBER["port-priority"], (low, 65535)
        yield (
            "rate",
            "lacp timer" if profile == "eos" else _MEMBER["rate"],
            ("fast",) if profile == "nxos" else ("fast", "normal"),
        )
        return
    if profile == "nxos":
        yield "min-links", "lacp min-links", (1, 32)
        yield "max-bundle", _GROUP["max-bundle"], (1, 32)
        yield "suspend-individual", _GROUP["suspend-individual"], bool
    elif profile == "eos":
        # EOS documents platform-dependent minimum-link limits. This is the
        # model storage bound. A review flag requires checking the actual SKU.
        yield "min-links", _GROUP["min-links"], (0, 65535)
        yield "system-id", "lacp system-id", _SYSTEM_ID
        yield "fallback-mode", _GROUP["fallback-mode"], ("individual", "static")
        yield "fallback-timeout", _GROUP["fallback-timeout"], (1, 300)
    else:
        upper = 4 if profile == "iosxe" and group > 128 else 8
        yield "min-links", _GROUP["min-links"], (2, upper)
        if profile == "iosxe":
            yield "max-bundle", _GROUP["max-bundle"], (1, 8)


def _check(field, value, domain):
    if domain is bool:
        valid = type(value) is bool
    elif domain is _SYSTEM_ID:
        valid = isinstance(value, str) and domain.fullmatch(value) and value != "0000.0000.0000"
    elif isinstance(domain[0], int):
        valid = type(value) is int and domain[0] <= value <= domain[1]
    else:
        valid = isinstance(value, str) and value in domain
    if not valid:
        raise ConfigError(f"Invalid LACP {field}")


def _consume(profile, line, config, scope, name=None):
    if not isinstance(profile, str) or profile not in PROFILES or not isinstance(line, str):
        return False
    if scope == "system":
        if not line.startswith(tuple(_SYSTEM.values())):
            return False
    elif not line.startswith(("lacp ", "no lacp ", "port-channel min-links", "port-channel lacp ")):
        return False
    # A timeout command starts with the shorter fallback mode prefix.
    commands = sorted(_commands(profile, scope, name), key=lambda spec: -len(spec[1]))
    for field, keyword, domain in commands:
        if domain is bool:
            if line not in (keyword, "no " + keyword):
                continue
            value = line == keyword
        else:
            if not line.startswith(keyword + " "):
                continue
            value = line[len(keyword) + 1 :]
            if domain is not _SYSTEM_ID and isinstance(domain[0], int):
                if not re.fullmatch(r"(?:0|[1-9][0-9]{0,4})", value):
                    raise ConfigError("Invalid LACP decimal value")
                value = int(value)
        _check(field, value, domain)
        row = config.setdefault("lacp", {"profile": profile})
        if not isinstance(row, dict) or row.get("profile") != profile or field in row:
            raise ConfigError("Duplicate or mixed-profile LACP setting")
        row[field] = value
        return True
    raise ConfigError("Unsupported LACP command for interface or profile")


def global_command(profile, line, system):
    return _consume(profile, line, system, "system")


def consume(profile, name, line, config):
    return _consume(profile, line, config, "interface", name)


def _checked(config, scope, name=None):
    if not isinstance(config, dict):
        raise ConfigError("Invalid LACP configuration")
    if "lacp" not in config:
        return []
    row = config["lacp"]
    if not isinstance(row, dict) or not set(row) - {"profile"}:
        raise ConfigError("Missing LACP controls")
    profile = row.get("profile")
    commands = list(_commands(profile, scope, name))
    fields = {field for field, _, _ in commands}
    if set(row) - {"profile"} - fields:
        raise ConfigError("Unsupported LACP control for interface or profile")
    for field, _, domain in commands:
        if field in row:
            _check(field, row[field], domain)
    if "min-links" in row and "max-bundle" in row:
        minimum, maximum = row["min-links"], row["max-bundle"]
        if minimum > maximum or (profile == "iosxe" and minimum == maximum):
            raise ConfigError("Invalid LACP minimum and maximum link counts")
    if scope == "interface" and "channel-group" in config:
        group = config["channel-group"]
        if (
            aggregate_id(name) is not None
            or not isinstance(group, dict)
            or group.get("mode") not in ("active", "passive")
        ):
            raise ConfigError("LACP member controls need a dynamic channel group")
    return commands


def validate_system(data):
    _checked(data, "system")


def validate_interface(name, config):
    _checked(config, "interface", name)


def validate_device(system, interfaces):
    validate_system(system)
    profiles = set()
    if "lacp" in system:
        profiles.add(system["lacp"]["profile"])
    for entry in interfaces:
        cfg = entry["config"]
        if "lacp" in cfg:
            validate_interface(entry["name"], cfg)
            profiles.add(cfg["lacp"]["profile"])
    if len(profiles) > 1:
        raise ConfigError("Mixed LACP profiles")


def _lines(profile, config, scope, name=None):
    commands = _checked(config, scope, name)
    if not commands:
        return []
    row = config["lacp"]
    if row["profile"] != profile:
        raise ConfigError("LACP profile mismatch")
    result = []
    for field, keyword, domain in commands:
        if field not in row:
            continue
        if domain is bool:
            result.append(keyword if row[field] else "no " + keyword)
        else:
            result.append(f"{keyword} {row[field]}")
    return result


def global_lines(profile, system):
    return _lines(profile, system, "system")


def lines(profile, name, config):
    return _lines(profile, config, "interface", name)


def dynamic_members(interfaces):
    return Counter(
        group["id"]
        for entry in interfaces
        if (group := entry["config"].get("channel-group"))
        and group["mode"] in ("active", "passive")
    )
