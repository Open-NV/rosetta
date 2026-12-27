"""SONiC CONFIG_DB interface namespaces, membership rows and explicit properties."""

import re

from .model import ConfigError

L3_TABLES = {
    "INTERFACE": r"Ethernet[0-9]+",
    "LOOPBACK_INTERFACE": r"Loopback[0-9]+",
    "PORTCHANNEL_INTERFACE": r"PortChannel[0-9]{1,4}",
    "VLAN_INTERFACE": r"Vlan[1-9][0-9]{0,3}",
    "VLAN_SUB_INTERFACE": r"(?:Ethernet[0-9]+|PortChannel[0-9]{1,4})\.[1-9][0-9]{0,3}",
}
PORT_FIELDS = {
    "description": "description",
    "mtu": "mtu",
    "admin_status": "enabled",
    "macsec": "macsec",
    "speed": "speed-mbps",
    "fec": "fec",
    "index": "port-index",
    "lanes": "lanes",
    "alias": "alias",
}
LAG_FIELDS = {
    "description": "description",
    "mtu": "mtu",
    "admin_status": "enabled",
    "min_links": "min-links",
}


def interface_table(name):
    for table, pattern in L3_TABLES.items():
        if re.fullmatch(pattern, name):
            if table in {"VLAN_INTERFACE", "VLAN_SUB_INTERFACE"}:
                tag = name[4:] if table == "VLAN_INTERFACE" else name.split(".")[1]
                if int(tag) > 4094:
                    raise ConfigError("Invalid SONiC VLAN or subinterface number")
            return table
    raise ConfigError("Unmapped SONiC interface")


def vrf_name(name):
    if not re.fullmatch(r"Vrf[a-zA-Z0-9_-]+|default", name):
        raise ConfigError("Invalid SONiC VRF name")
    return name


def enabled(value):
    if value not in ("up", "down"):
        raise ConfigError("Invalid SONiC administrative state")
    return value == "up"


def port_config(table, key, fields):
    expected = "INTERFACE" if table == "PORT" else "PORTCHANNEL_INTERFACE"
    if interface_table(key) != expected:
        raise ConfigError("SONiC port is in the wrong table")
    aliases = PORT_FIELDS if table == "PORT" else LAG_FIELDS
    cfg = {}
    for field, value in fields.items():
        if field not in aliases or not isinstance(value, str):
            raise ConfigError("Unsupported SONiC port field or type")
        if field in {"mtu", "min_links", "speed", "index"}:
            if not re.fullmatch(r"0|[1-9][0-9]{0,9}", value):
                raise ConfigError("Invalid SONiC port number")
            value = int(value)
            if field == "mtu" and value > 9216:
                raise ConfigError("MTU exceeds pinned SONiC port range")
        elif field == "macsec":
            value = {"policy": value}
        elif field == "admin_status":
            value = enabled(value)
        cfg[aliases[field]] = value
    return cfg


def aggregate_member(key):
    channel, sep, port = key.partition("|")
    if (
        not sep
        or interface_table(channel) != "PORTCHANNEL_INTERFACE"
        or interface_table(port) != "INTERFACE"
    ):
        raise ConfigError("Invalid SONiC channel membership")
    return channel, port


def vlan_member(key, fields):
    vlan, sep, port = key.partition("|")
    if (
        not sep
        or interface_table(vlan) != "VLAN_INTERFACE"
        or interface_table(port) not in {"INTERFACE", "PORTCHANNEL_INTERFACE"}
    ):
        raise ConfigError("Invalid SONiC VLAN membership")
    if set(fields) != {"tagging_mode"}:
        raise ConfigError("Expected explicit VLAN tagging mode")
    return {"vlan-id": int(vlan[4:]), "interface": port, "tagging-mode": fields["tagging_mode"]}


def write_interface(result, row):
    name, cfg = row["name"], row["config"]
    table = interface_table(name)
    is_lag = table == "PORTCHANNEL_INTERFACE"
    fields = {}
    for db, field in (LAG_FIELDS if is_lag else PORT_FIELDS).items():
        if field not in cfg:
            continue
        value = cfg[field]
        if db == "macsec":
            value = value["policy"]
        elif db == "admin_status":
            value = "up" if value else "down"
        fields[db] = str(value)
    if fields and table not in {"INTERFACE", "PORTCHANNEL_INTERFACE"}:
        raise ConfigError("SONiC port attributes need a physical or aggregate port")
    if fields or (len(cfg) == 1 and table in {"INTERFACE", "PORTCHANNEL_INTERFACE"}):
        result.setdefault("PORTCHANNEL" if is_lag else "PORT", {})[name] = fields
    if "aggregate-id" in cfg:
        result.setdefault("PORTCHANNEL_MEMBER", {})[cfg["aggregate-id"] + "|" + name] = {}
    if "address" in cfg or "vrf" in cfg or table not in {"INTERFACE", "PORTCHANNEL_INTERFACE"}:
        entries = result.setdefault(table, {})
        entries[name] = {"vrf_name": cfg["vrf"]} if "vrf" in cfg else {}
        for addr in cfg.get("address", []):
            entries[f"{name}|{addr}"] = {}
