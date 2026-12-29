"""Strict SONiC proxy and gratuitous ARP CONFIG_DB field validation."""

import re

from .model import ConfigError


def _mode(value, label):
    if type(value) is not str or value not in {"enabled", "disabled"}:
        raise ConfigError(f"Invalid SONiC {label} mode")


def validate(name, config):
    """Validate explicitly supplied SONiC ARP flags; omission stays omission."""
    if not isinstance(config, dict):
        raise ConfigError("Invalid SONiC ARP configuration")
    if "proxy_arp" in config:
        _mode(config["proxy_arp"], "proxy ARP")
        if not (
            re.fullmatch(r"Ethernet[0-9]+", name)
            or re.fullmatch(r"Vlan[1-9][0-9]{0,3}", name)
            and int(name[4:]) <= 4094
        ):
            raise ConfigError("SONiC proxy ARP requires a physical or VLAN interface")
    if "grat_arp" in config:
        _mode(config["grat_arp"], "gratuitous ARP")
        if not re.fullmatch(r"Vlan[1-9][0-9]{0,3}", name) or int(name[4:]) > 4094:
            raise ConfigError("SONiC gratuitous ARP requires a VLAN interface")
