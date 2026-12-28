"""IOS XR Bundle-Ether parent thresholds and member consistency checks."""

from __future__ import annotations

import re

from .model import ConfigError
from .xr_interfaces import ETHERNET, normalize_name

_PARENT = re.compile(r"Bundle-Ether([1-9][0-9]{0,5})")
_MEMBER = re.compile(ETHERNET)


def canonical_mac(value: str) -> str:
    if (
        not isinstance(value, str)
        or not re.fullmatch(r"[0-9a-fA-F]{4}(?:\.[0-9a-fA-F]{4}){2}", value)
        or int(value[:2], 16) & 1
        or value == "0000.0000.0000"
    ):
        raise ConfigError("Expected a nonzero unicast IOS XR dotted MAC")
    return value.lower()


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
    if match := re.fullmatch(r"bundle minimum-active bandwidth ([1-9][0-9]{0,7})", line):
        value = int(match[1])
        if value > 80000000:
            raise ConfigError("IOS XR minimum active bandwidth exceeds the modeled command range")
        return {"minimum-active-bandwidth": value}
    if match := re.fullmatch(r"bundle wait-while (0|[1-9][0-9]{0,3})", line):
        value = int(match[1])
        if value > 2000:
            raise ConfigError("IOS XR bundle wait-while timer must be 0 through 2000 ms")
        return {"wait-while": value}
    if match := re.fullmatch(r"lacp switchover suppress-flaps (0|[1-9][0-9]{0,3})", line):
        value = int(match[1])
        if value > 2000:
            raise ConfigError("IOS XR flap suppression timer exceeds the modeled 2000 ms cap")
        return {"lacp-switchover-suppress-flaps": value}
    if match := re.fullmatch(r"mlacp iccp-group ([1-9][0-9]{0,9})", line):
        value = int(match[1])
        if value > 4294967295:
            raise ConfigError("IOS XR mLACP ICCP group identifier is out of range")
        return {"mlacp-iccp-group": value}
    if match := re.fullmatch(r"mlacp port-priority ([1-9][0-9]{0,4})", line):
        value = int(match[1])
        if value > 65535:
            raise ConfigError("IOS XR mLACP port priority must be 1 through 65535")
        return {"mlacp-port-priority": value}
    if match := re.fullmatch(r"mac-address (\S+)", line):
        return {"mac-address": canonical_mac(match[1])}
    if line == "lacp non-revertive":
        return {"lacp-non-revertive": True}
    if line == "no lacp non-revertive":
        return {"lacp-non-revertive": False}
    return None


def is_member(name: str) -> bool:
    return bool(_MEMBER.fullmatch(name))


def membership(interface: str, identifier: str, mode: str | None) -> dict:
    if not _MEMBER.fullmatch(interface) or not re.fullmatch(r"[1-9][0-9]{0,4}", identifier):
        raise ConfigError("Expected a physical IOS XR Ethernet bundle member")
    number = int(identifier)
    if number > 65535:
        raise ConfigError("IOS XR Ethernet bundle identifier is out of range")
    return {"id": number, "mode": mode or "on"}


def parse_member_setting(interface: str, line: str) -> dict | None:
    if not _MEMBER.fullmatch(interface):
        return None
    if match := re.fullmatch(r"bundle port-priority ([1-9][0-9]{0,4})", line):
        number = int(match[1])
        if number > 65535:
            raise ConfigError("IOS XR bundle port priority must be 1 through 65535")
        return {"port-priority": number}
    if line == "lacp period short":
        return {"lacp-period-short": True}
    return None


def _validate_member_setting(name, config):
    member = config.get("iosxr-bundle-member")
    if member is None:
        return
    if (
        not _MEMBER.fullmatch(name)
        or member.get("profile") != "iosxr"
        or set(member) - {"profile", "port-priority", "lacp-period-short"}
        or len(member) == 1
    ):
        raise ConfigError("IOS XR LACP member settings require a physical Ethernet port")
    if "port-priority" in member and (
        type(member["port-priority"]) is not int or not 1 <= member["port-priority"] <= 65535
    ):
        raise ConfigError("Invalid IOS XR bundle member port priority")
    if "lacp-period-short" in member and member["lacp-period-short"] is not True:
        raise ConfigError("Invalid IOS XR short LACP period setting")
    if config.get("channel-group", {}).get("mode") == "on":
        raise ConfigError("Explicit LACP member controls require an active or passive bundle")


def validate_interfaces(interfaces: list[dict]) -> None:
    parents = set()
    members = set()
    member_ports = set()
    explicit = False
    for row in interfaces:
        name, config = row["name"], row["config"]
        if name.casefold().startswith("bundle-ether") and normalize_name(name) != name:
            raise ConfigError("Use a canonical IOS XR Bundle-Ether interface name")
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
                "minimum-active-bandwidth",
                "wait-while",
                "lacp-switchover-suppress-flaps",
                "mlacp-iccp-group",
                "mlacp-port-priority",
                "mac-address",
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
            if not (set(bundle) - {"profile"}):
                raise ConfigError("IOS XR Bundle-Ether parent settings are empty")
            for key, low, high in (
                ("minimum-active-bandwidth", 1, 80000000),
                ("wait-while", 0, 2000),
                ("lacp-switchover-suppress-flaps", 0, 2000),
                ("mlacp-iccp-group", 1, 4294967295),
                ("mlacp-port-priority", 1, 65535),
            ):
                if key in bundle and (
                    type(bundle[key]) is not int or not low <= bundle[key] <= high
                ):
                    raise ConfigError(f"Invalid IOS XR Bundle-Ether {key}")
            if "hot-standby" in bundle and (bundle["hot-standby"] is not True or maximum is None):
                raise ConfigError("IOS XR hot-standby requires a maximum active link setting")
            if "lacp-non-revertive" in bundle and type(bundle["lacp-non-revertive"]) is not bool:
                raise ConfigError("Invalid IOS XR LACP non-revertive setting")
            if (
                "mac-address" in bundle
                and canonical_mac(bundle["mac-address"]) != bundle["mac-address"]
            ):
                raise ConfigError("Use a canonical IOS XR Bundle-Ether MAC")
            if minimum is not None and maximum is not None and minimum > maximum:
                raise ConfigError("IOS XR minimum active links cannot exceed maximum active links")
        _validate_member_setting(name, config)
        if group := config.get("channel-group"):
            if name.startswith("Bundle-Ether"):
                raise ConfigError("A Bundle-Ether parent cannot be a bundle member")
            if _MEMBER.fullmatch(name):
                if config.keys() & {
                    "address",
                    "vrf",
                    "xr-l2transport",
                    "xr-efp",
                    "dot1q",
                    "mode",
                    "access-vlan",
                    "native-vlan",
                    "trunk-allowed",
                }:
                    raise ConfigError(
                        "IOS XR Ethernet bundle member cannot own a routed or switched service"
                    )
                members.add(group["id"])
                member_ports.add(name)
    if any(
        row["name"].rsplit(".", 1)[0] in member_ports for row in interfaces if "." in row["name"]
    ):
        raise ConfigError("IOS XR Ethernet bundle member cannot own a subinterface")
    # A second parent can keep the platform's default threshold.
    if explicit and members - parents:
        raise ConfigError("IOS XR bundle member has no matching Bundle-Ether parent")


def interface_lines(platform: str, name: str, config: dict) -> list[str]:
    bundle = config.get("iosxr-bundle")
    member = config.get("iosxr-bundle-member")
    if platform == "iosxr" and "channel-group" in config and not _MEMBER.fullmatch(name):
        raise ConfigError("Expected a physical IOS XR Ethernet bundle member")
    if member:
        if platform != "iosxr":
            raise ConfigError("IOS XR bundle member settings require their source profile")
        _validate_member_setting(name, config)
        lines = []
        if "port-priority" in member:
            lines.append(f" bundle port-priority {member['port-priority']}")
        if member.get("lacp-period-short"):
            lines.append(" lacp period short")
        return lines
    if not bundle:
        return []
    if platform != "iosxr" or bundle.get("profile") != "iosxr" or not _PARENT.fullmatch(name):
        raise ConfigError("IOS XR Bundle-Ether settings require their source profile")
    validate_interfaces([{"name": name, "config": config}])
    lines = []
    if "minimum-active-links" in bundle:
        lines.append(f" bundle minimum-active links {bundle['minimum-active-links']}")
    if "minimum-active-bandwidth" in bundle:
        lines.append(f" bundle minimum-active bandwidth {bundle['minimum-active-bandwidth']}")
    if "mac-address" in bundle:
        lines.append(f" mac-address {bundle['mac-address']}")
    if "mlacp-iccp-group" in bundle:
        lines.append(f" mlacp iccp-group {bundle['mlacp-iccp-group']}")
    if "mlacp-port-priority" in bundle:
        lines.append(f" mlacp port-priority {bundle['mlacp-port-priority']}")
    if "wait-while" in bundle:
        lines.append(f" bundle wait-while {bundle['wait-while']}")
    if "lacp-switchover-suppress-flaps" in bundle:
        lines.append(f" lacp switchover suppress-flaps {bundle['lacp-switchover-suppress-flaps']}")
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
        row.get("name", "").startswith("Bundle-Ether")
        or bool({"iosxr-bundle", "iosxr-bundle-member"} & row.get("config", {}).keys())
        or row.get("config", {}).get("channel-group") is not None
        and _MEMBER.fullmatch(row.get("name", ""))
        for row in device.get("interfaces", {}).get("interface", [])
    )
