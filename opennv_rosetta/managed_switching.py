"""Qualified managed XE LAN switching fragments with explicit ownership."""

import re

from .model import ConfigError

PROFILE = "iosxe_sdwan"
KEY = "managed-switching"
MEMBER = re.compile(
    r"(?:GigabitEthernet|TenGigabitEthernet|TwentyFiveGigE|FortyGigabitEthernet|HundredGigE)[0-9]+(?:/[0-9]+){1,3}"
)
AGGREGATE = re.compile(r"Port-channel([1-9][0-9]{0,2})")
SWITCH_FIELDS = {"trunk-allowed", "native-vlan", "edge-port", "channel-group"}
ROUTED_ATTACHMENTS = {
    "address",
    "vrf",
    "dot1q",
    "ospfv2",
    "ospfv3",
    "nxos-ospf-passive",
    "nxos-ospf-timers",
    "ios-ospf-lfa",
}
GLOBAL_COMMANDS = {
    "spanning-tree mode rapid-pvst": ("spanning-tree-mode", "rapid-pvst"),
}
PORT_COMMANDS = {
    "no ip address": ("ipv4-unassigned", True),
    "spanning-tree bpduguard enable": ("bpdu-guard", True),
    "spanning-tree guard root": ("root-guard", True),
}


def put(mapping, key, value):
    settings = mapping.setdefault(KEY, {"profile": PROFILE})
    if key in settings:
        raise ConfigError("Repeated managed switching setting")
    settings[key] = value


def global_command(profile, line, system):
    if profile != PROFILE:
        return False
    if line in GLOBAL_COMMANDS:
        put(system, *GLOBAL_COMMANDS[line])
    elif match := re.fullmatch(r"lacp system-priority ([0-9]{1,5})", line):
        put(system, "lacp-system-priority", int(match[1]))
    elif match := re.fullmatch(r"mac address-table aging-time ([0-9]{1,7})", line):
        put(system, "mac-aging-time", int(match[1]))
    else:
        return False
    return True


def port_command(profile, line, cfg):
    if profile != PROFILE:
        return False
    if line in PORT_COMMANDS:
        put(cfg, *PORT_COMMANDS[line])
    elif match := re.fullmatch(r"lacp port-priority ([0-9]{1,5})", line):
        put(cfg, "lacp-port-priority", int(match[1]))
    else:
        return False
    return True


def bind(mapping):
    mapping.setdefault(KEY, {"profile": PROFILE})


def validate(system, interfaces, vlans):
    if KEY in system and set(system[KEY]) == {"profile"} and not vlans:
        raise ConfigError("Managed switching global profile requires a VLAN or setting")
    for row in interfaces:
        cfg = row["config"]
        if KEY not in cfg:
            continue
        settings = cfg[KEY]
        name = row["name"]
        aggregate = AGGREGATE.fullmatch(name)
        if not MEMBER.fullmatch(name) and not (aggregate and int(aggregate[1]) <= 128):
            raise ConfigError("Managed switching requires a qualified Ethernet or aggregate port")
        if set(settings) == {"profile"} and not SWITCH_FIELDS.intersection(cfg):
            raise ConfigError("Managed switching interface profile requires a setting")
        group = cfg.get("channel-group")
        if group and (
            not MEMBER.fullmatch(name)
            or not 1 <= group["id"] <= 128
            or group["mode"] not in {"active", "passive"}
            or ROUTED_ATTACHMENTS.intersection(cfg)
        ):
            raise ConfigError("Managed channel group requires a physical LACP member")
        if ("ipv4-unassigned" in settings or "lacp-port-priority" in settings) and not group:
            raise ConfigError("Managed LACP member setting requires explicit channel group")
        if {"root-guard", "bpdu-guard"} & settings.keys() and (
            cfg.get("routed") is True or ROUTED_ATTACHMENTS.intersection(cfg)
        ):
            raise ConfigError("STP guard requires a switched port")


def require_profile(platform, system, interfaces, vlans):
    if platform != PROFILE and (KEY in system or any(KEY in row["config"] for row in interfaces)):
        raise ConfigError("Managed LAN switching requires its original profile")
    if platform == PROFILE and (
        (vlans and KEY not in system)
        or any(
            SWITCH_FIELDS.intersection(row["config"]) and KEY not in row["config"]
            for row in interfaces
        )
    ):
        raise ConfigError("Managed LAN switching requires an explicit profile binding")


def global_lines(system):
    settings = system.get(KEY, {})
    if "spanning-tree-mode" in settings:
        yield "spanning-tree mode rapid-pvst"
    if "lacp-system-priority" in settings:
        yield f"lacp system-priority {settings['lacp-system-priority']}"
    if "mac-aging-time" in settings:
        yield f"mac address-table aging-time {settings['mac-aging-time']}"


def interface_lines(cfg):
    settings = cfg.get(KEY, {})
    for command, (key, _) in PORT_COMMANDS.items():
        if key in settings:
            yield " " + command
    if "lacp-port-priority" in settings:
        yield f" lacp port-priority {settings['lacp-port-priority']}"
