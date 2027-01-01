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
    "adv_speeds": "sonic-advertised-speeds",
    "learn_mode": "sonic-learn-mode",
    "fast_linkup": "sonic-fast-linkup",
    "autoneg": "sonic-autonegotiation",
    "link_training": "sonic-link-training",
    "fec": "fec",
    "index": "port-index",
    "lanes": "lanes",
    "alias": "alias",
}
PORT_SWITCHES = {
    "autoneg": ("off", "on"),
    "link_training": ("off", "on"),
    "fast_linkup": ("false", "true"),
}
PORT_LEARN_MODES = {"drop", "disable", "hardware", "cpu_trap", "cpu_log", "notification"}
LAG_FIELDS = {
    "description": "description",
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


def vlan_sub_interface_config(key, fields):
    """Decode supported VLAN_SUB_INTERFACE base-row attributes."""
    if interface_table(key) != "VLAN_SUB_INTERFACE" or not isinstance(fields, dict):
        raise ConfigError("Invalid SONiC VLAN subinterface row")
    cfg = {}
    for field, value in fields.items():
        if field == "admin_status":
            cfg["enabled"] = enabled(value)
        elif field == "vrf_name" and isinstance(value, str):
            cfg["vrf"] = vrf_name(value)
        elif field == "nd_mtu":
            cfg.setdefault("sonic-ra", {"profile": "sonic"})["nd-mtu"] = ra_mtu(value)
        else:
            raise ConfigError("Unsupported SONiC VLAN subinterface field")
    return cfg


def ra_mtu(value):
    """Decode CONFIG_DB's decimal string for the IPv6 RA MTU option."""
    if not isinstance(value, str) or not re.fullmatch(r"[1-9][0-9]{0,4}", value):
        raise ConfigError("Invalid SONiC RA MTU")
    number = int(value)
    if number > 65535:
        raise ConfigError("Invalid SONiC RA MTU")
    return number


def link_mtu(table, value):
    """Read the explicit MTU, keeping the database table's own lower bound."""
    minimum = 68 if table == "PORT" else 1
    if (
        not isinstance(value, str)
        or not re.fullmatch(r"[1-9][0-9]{0,3}", value)
        or not minimum <= int(value) <= 9216
    ):
        raise ConfigError("Invalid SONiC link MTU")
    return int(value)


def advertised_speeds(value):
    """Decode SONiC PORT.adv_speeds as `all` or canonical ordered integers."""
    if not isinstance(value, str):
        raise ConfigError("Invalid SONiC advertised speeds")
    if value == "all":
        return ["all"]
    parts = value.split(",")
    if any(not re.fullmatch(r"[1-9][0-9]{0,6}", part) for part in parts):
        raise ConfigError("Invalid SONiC advertised speeds")
    speeds = [int(part) for part in parts]
    if any(speed > 1_600_000 for speed in speeds) or len(set(speeds)) != len(speeds):
        raise ConfigError("Invalid SONiC advertised speeds")
    return speeds


def advertised_speeds_config(value):
    """Validate typed model representation and render SONiC's comma string."""
    if value == ["all"]:
        return "all"
    if (
        not isinstance(value, list)
        or not value
        or any(type(speed) is not int or not 1 <= speed <= 1_600_000 for speed in value)
        or len(set(value)) != len(value)
    ):
        raise ConfigError("Invalid SONiC advertised speeds")
    return ",".join(str(speed) for speed in value)


def validate_portchannel_settings(settings):
    """Validate the explicit SONiC LAG fields shared by parsing and writing."""
    allowed = {"profile", "mode", "lacp-key", "mtu", "lag-type", "fast-rate"}
    if (
        not isinstance(settings, dict)
        or settings.get("profile") != "sonic"
        or set(settings) - allowed
        or len(settings) < 2
    ):
        raise ConfigError("Invalid SONiC PortChannel settings")
    if "mode" in settings and (
        not isinstance(settings["mode"], str)
        or settings["mode"] not in {"routed", "access", "trunk"}
    ):
        raise ConfigError("Invalid SONiC PortChannel mode")
    if "lag-type" in settings and (
        not isinstance(settings["lag-type"], str) or settings["lag-type"] not in {"LACP", "STATIC"}
    ):
        raise ConfigError("Invalid SONiC PortChannel LAG type")
    if "mtu" in settings and (type(settings["mtu"]) is not int or not 1 <= settings["mtu"] <= 9216):
        raise ConfigError("Invalid SONiC PortChannel MTU")
    if "fast-rate" in settings and type(settings["fast-rate"]) is not bool:
        raise ConfigError("Invalid SONiC PortChannel fast rate")
    if "lacp-key" in settings:
        value = settings["lacp-key"]
        if value != "auto" and (type(value) is not int or not 1 <= value <= 65535):
            raise ConfigError("Invalid SONiC PortChannel LACP key")
    if settings.get("lag-type") == "STATIC" and {"fast-rate", "lacp-key"} & settings.keys():
        raise ConfigError("Static SONiC PortChannels cannot configure LACP fields")


def first_hop_reviews(table):
    """Flag the limits of static guard rules on a SONiC IPv6 ingress table."""
    if table["family"] != "ipv6" or table["stage"] != "INGRESS":
        return set()

    issues = set()
    earlier_allows = []
    for rule in sorted(table["rule"], key=lambda item: -item["priority"]):
        match = {m["kind"]: m["value"] for m in rule["match"]}
        if "next-header" in match:
            number = match.pop("next-header")
            match["protocol"] = {"17": "udp", "58": "icmpv6"}.get(number, number)
        if match.get("ip-type") in {"IP", "IPV6ANY"}:
            del match["ip-type"]
        for field in ("source-prefix", "destination-prefix"):
            if match.get(field) == "::/0":
                del match[field]
        if rule["action"] != "drop":
            earlier_allows.append(match)
            continue
        if match.get("icmpv6-type") == "134":
            issues.add("sonic-router-advertisement-port-trust-review-required")
        elif match.get("protocol") == "udp" and (
            match.get("destination-port") == "546"
            or (match.get("source-port") == "547" and match.get("destination-port") == "547")
        ):
            issues.add("sonic-dhcpv6-server-and-relay-path-review-required")
            if {"source-port", "source-port-range"} & match.keys():
                issues.add("sonic-dhcpv6-alternate-source-ports-unverified")
        else:
            continue
        issues.add("sonic-first-hop-extension-headers-and-fragments-unverified")
        if "outer-vlan-id" in match:
            issues.add("sonic-first-hop-outer-vlan-scope-review-required")
        if {"source-prefix", "destination-prefix", "icmpv6-code"} & match.keys():
            issues.add("sonic-first-hop-limited-match-review-required")
        if any(allow.items() <= match.items() for allow in earlier_allows):
            issues.add("sonic-first-hop-higher-priority-forward-or-redirect")
    return issues


def mtu_reviews(device):
    """Compare only limits explicitly configured on the same logical path."""
    ports = [row["config"] for row in device.get("interfaces", {}).get("interface", ())]
    vlans = device.get("vlans", {})
    limits = {
        f"Vlan{row['vlan-id']}": row["config"]["sonic-mtu"]
        for row in vlans.get("vlan", ())
        if "sonic-mtu" in row["config"]
    }
    for cfg in ports:
        mtu = cfg.get("sonic-portchannel", {}).get("mtu", cfg.get("mtu"))
        if mtu is not None:
            limits[cfg["name"]] = mtu

    issues = set()
    if any(value < 68 for value in limits.values()):
        issues.add("sonic-link-mtu-below-ipv4-minimum")
    for cfg in ports:
        local = limits.get(cfg["name"])
        bundle = limits.get(cfg.get("aggregate-id"))
        if local is not None and bundle is not None and local != bundle:
            issues.add("sonic-portchannel-member-mtu-differs")
        advertised = cfg.get("sonic-ra", {}).get("nd-mtu")
        if advertised is not None:
            if advertised < 1280:
                issues.add("sonic-ra-mtu-below-ipv6-minimum")
            if local is not None and advertised > local:
                issues.add("sonic-ra-mtu-exceeds-configured-link-mtu")
    for member in vlans.get("member", ()):
        vlan = limits.get(f"Vlan{member['vlan-id']}")
        link = limits.get(member["interface"])
        if vlan is not None and link is not None and vlan > link:
            issues.add("sonic-vlan-mtu-exceeds-configured-member-mtu")
    return issues


def port_config(table, key, fields):
    expected = "INTERFACE" if table == "PORT" else "PORTCHANNEL_INTERFACE"
    if interface_table(key) != expected:
        raise ConfigError("SONiC port is in the wrong table")
    aliases = PORT_FIELDS if table == "PORT" else LAG_FIELDS
    cfg = {}
    for field, value in fields.items():
        if table == "PORT" and field == "adv_speeds":
            cfg[PORT_FIELDS[field]] = advertised_speeds(value)
            continue
        if not isinstance(value, str):
            raise ConfigError("Unsupported SONiC port field or type")
        if field == "mtu":
            target = (
                cfg
                if table == "PORT"
                else cfg.setdefault("sonic-portchannel", {"profile": "sonic"})
            )
            target["mtu"] = link_mtu(table, value)
            continue
        if table == "PORTCHANNEL" and field in {"mode", "lacp_key", "lag_type", "fast_rate"}:
            if field == "mode" and value not in {"routed", "access", "trunk"}:
                raise ConfigError("Invalid SONiC PortChannel mode")
            if field == "lag_type":
                if value not in {"LACP", "STATIC"}:
                    raise ConfigError("Invalid SONiC PortChannel LAG type")
                setting = value
            elif field == "fast_rate":
                if value not in {"true", "false"}:
                    raise ConfigError("Invalid SONiC PortChannel fast rate")
                setting = value == "true"
            elif field == "lacp_key":
                if value == "auto":
                    setting = "auto"
                elif re.fullmatch(r"[1-9][0-9]{0,4}", value) and int(value) <= 65535:
                    setting = int(value)
                else:
                    raise ConfigError("Invalid SONiC PortChannel LACP key")
            else:
                setting = value
            cfg.setdefault("sonic-portchannel", {"profile": "sonic"})[
                {
                    "lacp_key": "lacp-key",
                    "lag_type": "lag-type",
                    "fast_rate": "fast-rate",
                }.get(field, field)
            ] = setting
            continue
        if field not in aliases:
            raise ConfigError("Unsupported SONiC port field or type")
        if field in {"min_links", "speed", "index"}:
            if not re.fullmatch(r"0|[1-9][0-9]{0,9}", value):
                raise ConfigError("Invalid SONiC port number")
            value = int(value)
        elif field in PORT_SWITCHES:
            if value not in PORT_SWITCHES[field]:
                raise ConfigError("Invalid SONiC port switch")
            value = value == PORT_SWITCHES[field][1]
        elif field == "learn_mode" and value not in PORT_LEARN_MODES:
            raise ConfigError("Invalid SONiC port learn mode")
        elif field == "macsec":
            value = {"policy": value}
        elif field == "admin_status":
            value = enabled(value)
        cfg[aliases[field]] = value
    if "sonic-portchannel" in cfg:
        validate_portchannel_settings(cfg["sonic-portchannel"])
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


def validate_ra(name, ra):
    table = interface_table(name)
    if table == "LOOPBACK_INTERFACE":
        raise ConfigError("SONiC router advertisements do not support loopbacks")
    if (
        not isinstance(ra, dict)
        or ra.get("profile") != "sonic"
        or set(ra) - {"profile", "interval-s", "other-configuration", "nd-mtu"}
        or len(ra) == 1
    ):
        raise ConfigError("Invalid SONiC RA configuration")
    if table != "VLAN_INTERFACE" and set(ra) & {"interval-s", "other-configuration"}:
        raise ConfigError("SONiC RA interval and O flag require a VLAN interface")
    if "interval-s" in ra and (
        type(ra["interval-s"]) is not int or not 1 <= ra["interval-s"] <= 1800
    ):
        raise ConfigError("Invalid SONiC RA interval")
    if "other-configuration" in ra and type(ra["other-configuration"]) is not bool:
        raise ConfigError("Invalid SONiC RA O flag")
    if "nd-mtu" in ra and (type(ra["nd-mtu"]) is not int or not 1 <= ra["nd-mtu"] <= 65535):
        raise ConfigError("Invalid SONiC RA MTU")


def write_interface(result, row):
    name, cfg = row["name"], row["config"]
    table = interface_table(name)
    if table == "VLAN_SUB_INTERFACE" and set(cfg) - {
        "name",
        "address",
        "enabled",
        "vrf",
        "sonic-ra",
    }:
        raise ConfigError("Unsupported SONiC VLAN subinterface attribute")
    if "sonic-learn-mode" in cfg and (
        table != "INTERFACE" or cfg["sonic-learn-mode"] not in PORT_LEARN_MODES
    ):
        raise ConfigError("Invalid SONiC port learn mode")
    if "sonic-ra" in cfg:
        validate_ra(name, cfg["sonic-ra"])
    from . import sonic_proxy_arp

    arp_config = {}
    if "sonic-proxy-arp" in cfg:
        arp_config["proxy_arp"] = cfg["sonic-proxy-arp"]
    if "sonic-grat-arp" in cfg:
        arp_config["grat_arp"] = cfg["sonic-grat-arp"]
    if arp_config:
        sonic_proxy_arp.validate(name, arp_config)
    is_lag = table == "PORTCHANNEL_INTERFACE"
    if "mtu" in cfg and (table != "INTERFACE" or cfg["mtu"] > 9216):
        raise ConfigError("Expected a physical SONiC port MTU within the port range")
    fields = {}
    aliases = LAG_FIELDS if is_lag else PORT_FIELDS
    if table == "VLAN_SUB_INTERFACE":
        aliases = {"admin_status": "enabled", "vrf_name": "vrf"}
    for db, field in aliases.items():
        if field not in cfg:
            continue
        value = cfg[field]
        if db == "adv_speeds":
            value = advertised_speeds_config(value)
        elif db in PORT_SWITCHES:
            value = PORT_SWITCHES[db][value]
        elif db == "macsec":
            value = value["policy"]
        elif db == "admin_status":
            value = "up" if value else "down"
        elif db == "vrf_name":
            value = vrf_name(value)
        fields[db] = str(value)
    portchannel = cfg.get("sonic-portchannel")
    if portchannel is not None:
        if not is_lag:
            raise ConfigError("SONiC PortChannel settings require a PortChannel interface")
        validate_portchannel_settings(portchannel)
        if "mtu" in portchannel:
            fields["mtu"] = str(portchannel["mtu"])
        if "mode" in portchannel:
            fields["mode"] = portchannel["mode"]
        if "lacp-key" in portchannel:
            value = portchannel["lacp-key"]
            fields["lacp_key"] = str(value)
        if "lag-type" in portchannel:
            fields["lag_type"] = portchannel["lag-type"]
        if "fast-rate" in portchannel:
            fields["fast_rate"] = "true" if portchannel["fast-rate"] else "false"
    if fields and table not in {"INTERFACE", "PORTCHANNEL_INTERFACE", "VLAN_SUB_INTERFACE"}:
        raise ConfigError("SONiC port attributes need a physical or aggregate port")
    if table in {"INTERFACE", "PORTCHANNEL_INTERFACE"} and (fields or len(cfg) == 1):
        result.setdefault("PORTCHANNEL" if is_lag else "PORT", {})[name] = fields
    if "aggregate-id" in cfg:
        result.setdefault("PORTCHANNEL_MEMBER", {})[cfg["aggregate-id"] + "|" + name] = {}
    if {
        "address",
        "vrf",
        "sonic-mpls-enabled",
        "sonic-proxy-arp",
        "sonic-grat-arp",
        "sonic-ra",
    } & cfg.keys() or table not in {
        "INTERFACE",
        "PORTCHANNEL_INTERFACE",
    }:
        entries = result.setdefault(table, {})
        entries[name] = (
            fields
            if table == "VLAN_SUB_INTERFACE"
            else ({"vrf_name": cfg["vrf"]} if "vrf" in cfg else {})
        )
        if "sonic-mpls-enabled" in cfg:
            entries[name]["mpls"] = "enable" if cfg["sonic-mpls-enabled"] else "disable"
        if "sonic-proxy-arp" in cfg:
            entries[name]["proxy_arp"] = cfg["sonic-proxy-arp"]
        if "sonic-grat-arp" in cfg:
            entries[name]["grat_arp"] = cfg["sonic-grat-arp"]
        if ra := cfg.get("sonic-ra"):
            if "interval-s" in ra:
                entries[name]["nd_ra_interval"] = str(ra["interval-s"])
            if "other-configuration" in ra:
                entries[name]["nd_other_config_flag"] = str(ra["other-configuration"]).lower()
            if "nd-mtu" in ra:
                entries[name]["nd_mtu"] = str(ra["nd-mtu"])
        for addr in cfg.get("address", []):
            entries[f"{name}|{addr}"] = {}
