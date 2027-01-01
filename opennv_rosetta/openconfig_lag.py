"""Map whole bundles. The pinned OpenConfig LACP model puts mode and rate on the LAG."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import ethernet, lacp, managed_switching, sonic, xr_bundle
from . import openconfig_switching as sw
from .model import ConfigError

LACP = "openconfig-lacp:lacp"
MEMBER = "openconfig-if-aggregate:aggregate-id"
XR = re.compile(r"Bundle-Ether([1-9][0-9]{0,4})")
BOND = re.compile(r"bond[0-9]+")
CLI = lacp.PROFILES | {"iosxe_sdwan", "iosxr"}


@dataclass
class Group:
    members: list[str] = field(default_factory=list)
    mode: str | None = None
    interval: str | None = None
    minimum: int | None = None


def _require(valid, message="Unsupported or incomplete OpenConfig aggregate"):
    if not valid:
        raise ConfigError(message)


def logical(name):
    return bool(sw.PORT_CHANNEL.fullmatch(name) or XR.fullmatch(name) or BOND.fullmatch(name))


def _number(name, platform):
    if platform == "iosxr":
        match = XR.fullmatch(name)
        _require(match and int(match[1]) <= 65535, "Expected a Bundle-Ether interface")
        return int(match[1])
    if platform == "iosxe_sdwan":
        match = managed_switching.AGGREGATE.fullmatch(name)
        _require(match and int(match[1]) <= 128, "Expected a managed Port-channel from 1 to 128")
        return int(match[1])
    if platform in lacp.PROFILES:
        number = lacp.aggregate_id(name)
        _require(number and "-" in name, "Expected a numbered Port-channel")
        return number
    if platform == "sonic":
        _require(
            sw.PORT_CHANNEL.fullmatch(name)
            and re.fullmatch(sonic.L3_TABLES["PORTCHANNEL_INTERFACE"], name)
        )
    else:
        _require(platform == "vyos" and BOND.fullmatch(name), "Expected a VyOS bond")
    return name


def _physical(name, platform):
    if platform == "iosxr":
        return xr_bundle.is_member(name)
    if platform == "iosxe_sdwan":
        return managed_switching.MEMBER.fullmatch(name)
    pattern = {
        "sonic": sonic.L3_TABLES["INTERFACE"],
        "vyos": r"(?:eth|lan)[0-9]+",
    }.get(platform, ethernet.PORTS.get(platform, ethernet.CATALYST))
    return re.fullmatch(pattern, name)


def _take(cfg, key, profile, option):
    if key not in cfg:
        return None
    settings = cfg.pop(key)
    _require(
        settings.keys() == {"profile", option} and settings["profile"] == profile,
        "Keep extra vendor LACP controls in the native model",
    )
    return settings[option]


def _cli_groups(ports, platform):
    by_id = {}
    for name in ports:
        if logical(name):
            number = _number(name, platform)
            _require(number not in by_id, "Duplicate aggregate number")
            by_id[number] = name
    groups = {}
    for name, cfg in ports.items():
        if "channel-group" not in cfg:
            continue
        member = cfg.pop("channel-group")
        parent = by_id.get(member["id"])
        _require(parent is not None, "Include the aggregate interface for every member")
        if platform == "iosxe_sdwan":
            _require(cfg.pop(managed_switching.KEY, None) == {"profile": platform})
        if platform == "iosxr":
            short = _take(cfg, "iosxr-bundle-member", platform, "lacp-period-short")
            interval = "FAST" if short else None
        else:
            rate = _take(cfg, "lacp", platform, "rate")
            interval = {"fast": "FAST", "normal": "SLOW", None: None}[rate]
        mode = {"active": "ACTIVE", "passive": "PASSIVE", "on": "STATIC"}[member["mode"]]
        group = groups.setdefault(parent, Group(mode=mode, interval=interval))
        _require(
            (mode, interval) == (group.mode, group.interval),
            "OpenConfig requires the same mode and LACP interval on every member",
        )
        group.members.append(name)
    for parent, group in groups.items():
        cfg = ports[parent]
        if platform == "iosxr":
            group.minimum = _take(cfg, "iosxr-bundle", platform, "minimum-active-links")
        else:
            group.minimum = _take(cfg, "lacp", platform, "min-links")
    return groups


def _sonic_groups(ports):
    groups = {}
    for name, cfg in ports.items():
        if "aggregate-id" in cfg:
            groups.setdefault(cfg.pop("aggregate-id"), Group()).members.append(name)
    for parent, group in groups.items():
        _require(parent in ports, "Include the PORTCHANNEL row for every member")
        cfg = ports[parent]
        group.minimum = cfg.pop("min-links", None)
        if "sonic-portchannel" in cfg:
            settings = cfg.pop("sonic-portchannel")
            _require(
                settings.keys() <= {"profile", "lag-type", "fast-rate"} and "lag-type" in settings,
                "Include lag_type and keep vendor-only PortChannel fields in the native model",
            )
            group.mode = "ACTIVE" if settings["lag-type"] == "LACP" else "STATIC"
            if "fast-rate" in settings:
                group.interval = "FAST" if settings["fast-rate"] else "SLOW"
    return groups


def _vyos_groups(device, ports):
    groups = {}
    for parent, cfg in list(ports.items()):
        if "vyos-bonding" not in cfg:
            continue
        bond = cfg.pop("vyos-bonding")
        _require(
            bond["mode"] == "802.3ad"
            and bond.keys() <= {"mode", "bond-member", "min-links", "lacp-rate"},
            "Only 802.3ad bonds without vendor-specific controls have a mapping",
        )
        members = [m["interface"] for m in bond["bond-member"]]
        groups[parent] = Group(
            members, "ACTIVE", bond.get("lacp-rate", "").upper() or None, bond.get("min-links")
        )
        for member in members:
            if member not in ports:
                ports[member] = {"name": member}
                device["interfaces"]["interface"].append({"name": member, "config": ports[member]})
    return groups


def _routed(group, name, ports, platform, *, exporting):
    """An addressed port channel on a switch must be routed on all participating ports."""
    parent = ports[name]
    _require("address-client" not in parent, "DHCP on an aggregate is outside this mapping")
    if not ({"address", "vrf"} & parent.keys()):
        return
    _require(platform != "iosxe_sdwan", "Managed routed bundles require separate qualification")
    if platform in lacp.PROFILES:
        for port in (name, *group.members):
            if exporting:
                _require(
                    ports[port].pop("routed", None) is True,
                    "Include no switchport on the routed aggregate and every member",
                )
            else:
                ports[port]["routed"] = True


def _check(group, name, ports, platform):
    _require(group.members and logical(name))
    _require(
        group.minimum is None
        or type(group.minimum) is int
        and 1 <= group.minimum <= len(group.members),
        "Minimum links must be positive and no greater than the supplied member count",
    )
    if group.mode in (None, "STATIC"):
        _require(group.interval is None)
    for member in group.members:
        _require(
            _physical(member, platform)
            and ports[member].keys() <= {"name", "description", "enabled"},
            "A bundle member must be a physical Ethernet port without independent forwarding settings",
        )
        _require(
            not any(key.startswith(member + ".") for key in ports),
            "A bundle member cannot own a routed subinterface",
        )


def take_native(device, platform):
    """Remove only settings that the OpenConfig projection will emit, from a private copy."""
    ports = {p["name"]: p["config"] for p in device.get("interfaces", {}).get("interface", [])}
    markers = {"channel-group", "aggregate-id", "vyos-bonding"}
    if not any(markers & c.keys() for c in ports.values()):
        return {}
    _require(platform is not None, "Specify the source platform for link aggregation")
    if platform == "sonic":
        groups = _sonic_groups(ports)
    elif platform == "vyos":
        groups = _vyos_groups(device, ports)
    else:
        groups = _cli_groups(ports, platform)
    for name, group in groups.items():
        _number(name, platform)
        _routed(group, name, ports, platform, exporting=True)
        _check(group, name, ports, platform)
    if platform == "nxos" and any(g.mode != "STATIC" for g in groups.values()):
        system = device.get("system", {}).get("config", {})
        _require(
            system.pop("nxos-feature", None) == ["lacp"],
            "Include feature lacp for a Nexus LACP bundle",
        )
        if not system:
            del device["system"]
    return groups


def emit(groups, interfaces, result):
    ports = {p["name"]: p for p in interfaces}
    protocols = []
    for name, group in groups.items():
        config = {}
        if group.mode is not None:
            config["lag-type"] = "STATIC" if group.mode == "STATIC" else "LACP"
        if group.minimum is not None:
            config["min-links"] = group.minimum
        if config:
            ports[name].setdefault(sw.AGGREGATION, {})["config"] = config
        if group.mode in ("ACTIVE", "PASSIVE"):
            settings = {"name": name, "lacp-mode": group.mode}
            if group.interval is not None:
                settings["interval"] = group.interval
            protocols.append({"name": name, "config": settings})
        for member in group.members:
            _require(
                sw.ETHERNET not in ports[member] and "subinterfaces" not in ports[member],
                "A member cannot also be an independent interface",
            )
            ports[member][sw.ETHERNET] = {"config": {MEMBER: name}}
    if protocols:
        result[LACP] = {"interfaces": {"interface": protocols}}


def read(interfaces, data):
    """Collect references by name before applying any target renames."""
    ports = {p["name"]: p for p in interfaces}
    protocols = {
        row["name"]: row["config"]
        for row in data.get(LACP, {}).get("interfaces", {}).get("interface", [])
    }
    groups = {}
    for member, row in ports.items():
        cfg = row.get(sw.ETHERNET, {}).get("config", {})
        if MEMBER not in cfg:
            continue
        parent = cfg[MEMBER]
        _require(
            parent in ports and logical(parent) and row["config"]["type"] == sw.ETH,
            "Each member must reference a supplied aggregate interface",
        )
        groups.setdefault(parent, Group()).members.append(member)
    for parent, group in groups.items():
        cfg = ports[parent].get(sw.AGGREGATION, {}).get("config", {})
        group.minimum = cfg.get("min-links")
        if cfg.get("lag-type") == "STATIC":
            group.mode = "STATIC"
        elif cfg.get("lag-type") == "LACP":
            protocol = protocols.get(parent, {})
            group.mode = protocol.get("lacp-mode")
            _require(
                group.mode in ("ACTIVE", "PASSIVE"),
                "Supply an explicit LACP mode for this aggregate",
            )
            group.interval = protocol.get("interval")
    return groups


def _bind_cli(group, platform, number, cfg, ports):
    _require(group.mode is not None, "The target requires explicit static or LACP membership")
    dynamic = group.mode != "STATIC"
    if platform == "iosxe_sdwan":
        _require(
            dynamic and group.interval is None and group.minimum is None,
            "Managed XE supports only the qualified active and passive member commands here",
        )
    if group.minimum is not None:
        if platform == "iosxr":
            cfg["iosxr-bundle"] = {"profile": platform, "minimum-active-links": group.minimum}
        else:
            _require(dynamic, "A static bundle cannot take LACP minimum links")
            cfg["lacp"] = {"profile": platform, "min-links": group.minimum}
    for member in group.members:
        port = ports[member]
        port["channel-group"] = {"id": number, "mode": group.mode.lower() if dynamic else "on"}
        if platform == "iosxe_sdwan":
            managed_switching.bind(port)
        if group.interval is not None:
            if platform == "iosxr":
                _require(
                    group.interval == "FAST", "IOS XR supports only explicit short period here"
                )
                port["iosxr-bundle-member"] = {"profile": platform, "lacp-period-short": True}
            else:
                rate = "fast" if group.interval == "FAST" else "normal"
                port["lacp"] = {"profile": platform, "rate": rate}


def bind(device, groups, platform, names):
    """Bind each relationship once. A rename can swap two groups or change their IDs."""
    if not groups:
        return
    _require(platform is not None, "Specify the target platform for link aggregation")
    interfaces = device["interfaces"]
    ports = {p["name"]: p["config"] for p in interfaces["interface"]}
    numbers = [_number(name, platform) for name in ports if logical(name)]
    _require(len(numbers) == len(set(numbers)), "Duplicate target aggregate number")
    implicit = set()
    for source, group in groups.items():
        name = names.get(source, source)
        number = _number(name, platform)
        cfg = ports[name]
        group.members = [names.get(member, member) for member in group.members]
        _check(group, name, ports, platform)
        _routed(group, name, ports, platform, exporting=False)
        if platform in CLI:
            _bind_cli(group, platform, number, cfg, ports)
            if platform == "nxos" and group.mode != "STATIC":
                system = device.setdefault("system", {}).setdefault("config", {})
                features = system.setdefault("nxos-feature", [])
                if "lacp" not in features:
                    features.append("lacp")
        elif platform == "sonic":
            _require(group.mode != "PASSIVE", "SONiC CONFIG_DB has no passive LACP control here")
            _require(
                group.mode != "STATIC",
                "The pinned SONiC team manager selects active LACP even with lag_type STATIC",
            )
            if group.minimum is not None:
                cfg["min-links"] = group.minimum
            if group.mode is not None:
                cfg["sonic-portchannel"] = {
                    "profile": platform,
                    "lag-type": "LACP",
                }
                if group.interval is not None:
                    cfg["sonic-portchannel"]["fast-rate"] = group.interval == "FAST"
            for member in group.members:
                ports[member]["aggregate-id"] = name
        else:
            _require(
                platform == "vyos" and group.mode == "ACTIVE",
                "VyOS requires an active 802.3ad bond in this mapping",
            )
            bond = {"mode": "802.3ad", "bond-member": [{"interface": m} for m in group.members]}
            if group.interval is not None:
                bond["lacp-rate"] = group.interval.lower()
            if group.minimum is not None:
                bond["min-links"] = group.minimum
            cfg["vyos-bonding"] = bond
            implicit.update(m for m in group.members if ports[m].keys() == {"name"})
    if implicit:
        interfaces["interface"] = [p for p in interfaces["interface"] if p["name"] not in implicit]
