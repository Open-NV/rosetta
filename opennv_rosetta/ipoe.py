"""Strict Ethernet DHCP ISG IP subscriber subset for IOS and autonomous XE."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"ios", "iosxe"}
KEY = "ip-subscriber"
ETHERNET_SUBINTERFACE = re.compile(
    r"(?:FastEthernet|GigabitEthernet|TenGigabitEthernet|TwoGigabitEthernet|"
    r"FiveGigabitEthernet|TwentyFiveGigE|FortyGigabitEthernet|HundredGigE|"
    r"Ethernet|GigE)[0-9]+(?:/[0-9]+){0,3}\.[1-9][0-9]{0,9}"
)


def consume(platform: str, statement, interfaces: dict) -> bool:
    """Recognize only interface-scoped L2-connected DHCP subscriber commands."""
    if platform not in PROFILES:
        return False
    parents = statement.parents
    line = statement.command
    if len(parents) == 1 and parents[0].startswith("interface "):
        if line != "ip subscriber l2-connected":
            return False
        name = parents[0][10:]
        config = interfaces.get(name)
        if config is None:
            return False
        if KEY in config:
            raise ConfigError("Duplicate ISG IP subscriber configuration")
        config[KEY] = {"profile": platform, "access-type": "l2-connected"}
        return True
    if len(parents) == 2 and parents[0].startswith("interface "):
        name = parents[0][10:]
        config = interfaces.get(name)
        if config is None or config.get(KEY, {}).get("access-type") != "l2-connected":
            return False
        if parents[1] != "ip subscriber l2-connected":
            return False
        if line != "initiator dhcp":
            if line.startswith(("initiator ", "arp ")):
                raise ConfigError("Unsupported ISG IP subscriber option")
            return False
        if "initiator" in config[KEY]:
            raise ConfigError("Duplicate ISG IP subscriber initiator")
        config[KEY]["initiator"] = "dhcp"
        return True
    return False


def validate_profile(platform: str, interface_name: str, config: dict) -> None:
    """Validate profile ownership, a tagged Ethernet unit and the access mode."""
    if KEY not in config:
        return
    setting = config[KEY]
    if (
        platform not in PROFILES
        or setting.get("profile") != platform
        or set(setting) != {"profile", "access-type", "initiator"}
        or setting["access-type"] != "l2-connected"
        or setting["initiator"] != "dhcp"
        or ETHERNET_SUBINTERFACE.fullmatch(interface_name) is None
        or config.get("dot1q", {}).keys() != {"outer-id"}
        or config.get("routed") is False
        or config.keys()
        & {
            "mode",
            "access-vlan",
            "native-vlan",
            "trunk-allowed",
            "channel-group",
            "aggregate-id",
            "ip-tunnel",
            "vlan-mapping",
            "vyos-qinq",
        }
    ):
        raise ConfigError("ISG IPoE requires an IOS-family DHCP VLAN subinterface")


def lines(platform: str, interface_name: str, config: dict) -> list[str]:
    validate_profile(platform, interface_name, config)
    if KEY not in config:
        return []
    return [" ip subscriber l2-connected", "  initiator dhcp"]


def validate_device(interfaces: list[dict]) -> None:
    for row in interfaces:
        config = row["config"]
        setting = config.get(KEY)
        if setting:
            validate_profile(setting.get("profile"), row["name"], config)
