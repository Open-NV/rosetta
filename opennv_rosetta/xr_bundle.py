"""IOS XR Bundle-Ether parent thresholds and member consistency checks."""

from __future__ import annotations

import re

from .model import ConfigError

_PARENT = re.compile(r"Bundle-Ether([1-9][0-9]{0,5})")
_MEMBER = re.compile(
    r"(?:GigabitEthernet|TenGigE|TenGigabitEthernet|TwentyFiveGigE|FortyGigE|"
    r"HundredGigE|HundredGigabitEthernet|FourHundredGigE|FourHundredGigabitEthernet)"
    r"[0-9]+(?:/[0-9]+){3}"
)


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


def parse_parent_setting(interface: str, line: str) -> dict | None:
    """Parse the bounded Bundle-Ether parent thresholds and non-revertive flag."""
    if not _PARENT.fullmatch(interface):
        return None
    if minimum := parse_minimum_active(interface, line):
        return {k: v for k, v in minimum.items() if k != "profile"}
    if match := re.fullmatch(r"bundle maximum-active links ([1-9][0-9]?)( hot-standby)?", line):
        value = int(match[1])
        if not 1 <= value <= 64:
            raise ConfigError("IOS XR maximum active bundle links must be in range 1 through 64")
        result = {"maximum-active-links": value}
        if match[2]:
            result["hot-standby"] = True
        return result
    if line == "lacp non-revertive":
        return {"lacp-non-revertive": True}
    if line == "no lacp non-revertive":
        return {"lacp-non-revertive": False}
    return None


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
            allowed = {
                "profile",
                "minimum-active-links",
                "maximum-active-links",
                "hot-standby",
                "lacp-non-revertive",
            }
            if set(bundle) - allowed or not set(bundle) - {"profile"}:
                raise ConfigError("Invalid IOS XR Bundle-Ether parent settings")
            minimum, maximum = (
                bundle.get("minimum-active-links"),
                bundle.get("maximum-active-links"),
            )
            if minimum is not None and (type(minimum) is not int or not 1 <= minimum <= 64):
                raise ConfigError("Invalid IOS XR minimum active bundle link count")
            if maximum is not None and (type(maximum) is not int or not 1 <= maximum <= 64):
                raise ConfigError("Invalid IOS XR maximum active bundle link count")
            if minimum is None and maximum is None and "lacp-non-revertive" not in bundle:
                raise ConfigError("IOS XR Bundle-Ether parent settings are empty")
            if "hot-standby" in bundle and (bundle["hot-standby"] is not True or maximum is None):
                raise ConfigError("IOS XR hot-standby requires a maximum active link setting")
            if "lacp-non-revertive" in bundle and type(bundle["lacp-non-revertive"]) is not bool:
                raise ConfigError("Invalid IOS XR LACP non-revertive setting")
            if minimum is not None and maximum is not None and minimum > maximum:
                raise ConfigError("IOS XR minimum active links cannot exceed maximum active links")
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
    lines = []
    if "minimum-active-links" in bundle:
        lines.append(f" bundle minimum-active links {bundle['minimum-active-links']}")
    if "maximum-active-links" in bundle:
        suffix = " hot-standby" if bundle.get("hot-standby") else ""
        lines.append(f" bundle maximum-active links {bundle['maximum-active-links']}{suffix}")
    if bundle.get("lacp-non-revertive") is True:
        lines.append(" lacp non-revertive")
    elif bundle.get("lacp-non-revertive") is False:
        lines.append(" no lacp non-revertive")
    return lines


def has_profile_bound_bundle(device: dict) -> bool:
    return any(
        "iosxr-bundle" in row.get("config", {})
        or row.get("config", {}).get("channel-group") is not None
        and _MEMBER.fullmatch(row.get("name", ""))
        for row in device.get("interfaces", {}).get("interface", [])
    )
