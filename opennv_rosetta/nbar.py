"""Per-interface NBAR protocol discovery for classic IOS and autonomous XE."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"ios", "iosxe"}
KEY = "nbar-protocol-discovery"
_ETHERNET = re.compile(
    r"(?i)(?:Ethernet|FastEthernet|GigabitEthernet|TenGigabitEthernet|"
    r"TwentyFiveGigE|FortyGigabitEthernet|HundredGigE)[0-9]+(?:/[0-9]+){0,3}"
)
_ENABLE = "ip nbar protocol-discovery"
_DISABLE = "no ip nbar protocol-discovery"


def _fail(message="Unsupported or conflicting NBAR protocol-discovery configuration"):
    raise ConfigError(message)


def consume(platform: str, statement, interfaces: dict) -> bool:
    """Attach an explicit discovery state to an existing Ethernet interface row."""
    if platform not in PROFILES:
        return False
    parents = statement.parents
    command = statement.command
    if len(parents) != 1 or not parents[0].startswith("interface "):
        return False
    if command not in {_ENABLE, _DISABLE}:
        if command.startswith(("ip nbar protocol-discovery", "no ip nbar protocol-discovery")):
            _fail("Only unqualified NBAR protocol-discovery is modeled")
        return False
    name = parents[0][10:]
    if not _ETHERNET.fullmatch(name):
        _fail("NBAR protocol-discovery subset is limited to physical Ethernet interfaces")
    config = interfaces.get(name)
    if config is None:
        return False
    if KEY in config:
        _fail("Duplicate NBAR protocol-discovery state")
    config[KEY] = command == _ENABLE
    return True


def validate_shape(interface_name: str, config: dict) -> None:
    if KEY not in config:
        return
    if (
        not isinstance(interface_name, str)
        or not _ETHERNET.fullmatch(interface_name)
        or type(config[KEY]) is not bool
    ):
        _fail("NBAR protocol-discovery requires an IOS Ethernet interface and Boolean state")


def validate_interface(platform: str, interface_name: str, config: dict) -> None:
    validate_shape(interface_name, config)
    if KEY in config and platform not in PROFILES:
        _fail("NBAR discovery requires classic IOS or autonomous IOS XE")


def validate_device(platform: str, interfaces: list[dict]) -> None:
    for row in interfaces:
        config = row.get("config", {})
        validate_interface(platform, row.get("name"), config)


def lines(platform: str, interface_name: str, config: dict) -> list[str]:
    validate_interface(platform, interface_name, config)
    if KEY not in config:
        return []
    return [_ENABLE if config[KEY] else _DISABLE]
