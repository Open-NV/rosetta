"""Local protected ports and explicit unknown-destination flooding controls."""

import re

from .model import ConfigError

KEY = "port-isolation"
COMMANDS = {
    "protected": "switchport protected",
    "block-unknown-unicast": "switchport block unicast",
    "block-unknown-multicast": "switchport block multicast",
}
PORT = re.compile(
    r"(?:FastEthernet|GigabitEthernet|TenGigabitEthernet|TwentyFiveGigE|"
    r"FortyGigabitEthernet|HundredGigE)[0-9]+(?:/[0-9]+){1,3}",
    re.ASCII | re.I,
)
NEXUS = re.compile(r"Ethernet[0-9]+(?:/[0-9]+){1,2}", re.ASCII | re.I)
CHANNEL = re.compile(r"Port-channel[1-9][0-9]{0,3}", re.ASCII | re.I)
MODULE = re.compile(r"GigabitEthernet[0-9]+/[0-9]+/[0-9]+", re.ASCII | re.I)


def consume(profile, command, config):
    positive = not command.startswith("no ")
    line = command.removeprefix("no ")
    for field, spelling in COMMANDS.items():
        if line == spelling:
            entry = config.setdefault(KEY, {"profile": profile})
            if field in entry:
                raise ConfigError("Repeated switchport isolation control")
            entry[field] = positive
            return True
    return False


def validate(name, config):
    if KEY not in config:
        return
    entry = config[KEY]
    profile = entry["profile"]
    if not COMMANDS.keys() & entry.keys():
        raise ConfigError("An isolation setting must be explicit")
    if config.get("mode") == "dot1q-tunnel":
        raise ConfigError("Isolation on a tunnel port needs independent verification")
    if profile == "iosxe_sdwan":
        security = config.get("port-security", {})
        if (
            not MODULE.fullmatch(name)
            or entry != {"profile": profile, "protected": True}
            or security.get("profile") != profile
            or security.get("enabled") is not True
            or config.get("mode", "access") != "access"
            or {"trunk-allowed", "native-vlan", "channel-group"} & config.keys()
        ):
            raise ConfigError("Managed protected ports require a secure physical switchport")
        return
    if entry.get("protected") is True and "port-security" in config:
        raise ConfigError("This switch profile cannot combine a protected and secure port")
    if profile == "nxos" and "protected" in entry:
        raise ConfigError("Nexus flooding controls do not imply switchport protection")
    physical = NEXUS if profile == "nxos" else PORT
    if not (physical.fullmatch(name) or CHANNEL.fullmatch(name)):
        raise ConfigError("Isolation requires a physical Ethernet port or a port channel")
    if "port-security" in config and config["port-security"]["profile"] != profile:
        raise ConfigError("Port isolation and port security profiles differ")


def lines(profile, config):
    entry = config.get(KEY)
    if entry is None:
        return []
    if profile != entry["profile"]:
        raise ConfigError("Port isolation requires the original platform")
    return [
        ("" if entry[field] else "no ") + command
        for field, command in COMMANDS.items()
        if field in entry
    ]
