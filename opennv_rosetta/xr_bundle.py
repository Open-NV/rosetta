"""IOS XR Bundle-Ether parent thresholds and member consistency checks."""

from __future__ import annotations

import re

from .model import ConfigError

_PARENT = re.compile(r"Bundle-Ether([1-9][0-9]{0,5})")
_MEMBER = re.compile(r"(?:GigabitEthernet|TenGigE|HundredGigE)[0-9]+(?:/[0-9]+){3}")


def parse_minimum_active(interface: str, line: str) -> dict | None:
    if not _PARENT.fullmatch(interface):
        return None
    match = re.fullmatch(r"bundle minimum-active links ([1-9][0-9]?)", line)
    if not match:
        return None
    value = int(match[1])
    if not 1 <= value <= 64:
        raise ConfigError("IOS XR minimum active bundle links must be in range 1 through 64")
    return {"profile": "iosxr", "minimum-active-links": value}


def validate_interfaces(interfaces: list[dict]) -> None:
    parents = set()
    members = set()
    explicit = False
    for row in interfaces:
        name, config = row["name"], row["config"]
        match = _PARENT.fullmatch(name)
        if match:
            identifier = int(match[1])
            if identifier > 65535:
                raise ConfigError("IOS XR Bundle-Ether identifier is out of range")
            parents.add(identifier)
        if "iosxr-bundle" in config:
            explicit = True
            bundle = config["iosxr-bundle"]
            if bundle.get("profile") != "iosxr" or not match:
                raise ConfigError("IOS XR bundle threshold belongs on a Bundle-Ether parent")
            minimum = bundle.get("minimum-active-links")
            if type(minimum) is not int or not 1 <= minimum <= 64:
                raise ConfigError("Invalid IOS XR minimum active bundle link count")
        if group := config.get("channel-group"):
            if name.startswith("Bundle-Ether"):
                raise ConfigError("A Bundle-Ether parent cannot be a bundle member")
            if _MEMBER.fullmatch(name):
                members.add(group["id"])
    # A second parent can keep the platform's default threshold.
    if explicit and members - parents:
        raise ConfigError("IOS XR bundle member has no matching Bundle-Ether parent")


def interface_lines(platform: str, name: str, config: dict) -> list[str]:
    bundle = config.get("iosxr-bundle")
    if not bundle:
        return []
    if platform != "iosxr" or bundle.get("profile") != "iosxr" or not _PARENT.fullmatch(name):
        raise ConfigError("IOS XR Bundle-Ether settings require their source profile")
    validate_interfaces([{"name": name, "config": config}])
    return [f" bundle minimum-active links {bundle['minimum-active-links']}"]


def has_profile_bound_bundle(device: dict) -> bool:
    return any(
        "iosxr-bundle" in row.get("config", {})
        or row.get("config", {}).get("channel-group") is not None
        and _MEMBER.fullmatch(row.get("name", ""))
        for row in device.get("interfaces", {}).get("interface", [])
    )
