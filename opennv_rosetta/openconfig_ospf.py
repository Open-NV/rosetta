"""Explicit OSPFv2 area membership on numbered Ethernet links in the default table."""

import re
from dataclasses import dataclass, field
from ipaddress import IPv4Address

from . import ospf, sonic_frr
from .model import ConfigError

IDENTIFIER = "openconfig-policy-types:OSPF"
_POINT = "openconfig-ospf-types:POINT_TO_POINT_NETWORK"
_IMPLICIT = {"sonic", "vyos"}
_SWITCH = {"nxos", "eos"}


def _need(condition):
    if not condition:
        raise ConfigError("Outside the supported OpenConfig OSPFv2 subset")


def _instance(value, platform=None):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}", value):
        raise ConfigError("Expected an OSPF process name")
    if platform in _IMPLICIT and value != "default":
        raise ConfigError("Specify --ospf-instance default for this target")
    return ospf.process_name(platform, value)


def _area(value):
    return ospf.area(str(value))


def _port(ports, name, ethernet):
    cfg = ports.get(name, {})
    if (
        not ethernet.fullmatch(name.partition(".")[0])
        or "vrf" in cfg
        or "address-client" in cfg
        or "mode" in cfg
        or cfg.get("routed") is False
        or not any(":" not in address for address in cfg.get("address", []))
    ):
        raise ConfigError("OSPFv2 requires a declared Ethernet link with IPv4 in the default table")
    return cfg


@dataclass
class Process:
    name: str
    router_id: str
    links: dict = field(default_factory=dict)

    def __post_init__(self):
        _instance(self.name)
        try:
            router_id = IPv4Address(self.router_id)
        except ValueError:
            raise ConfigError("OSPFv2 requires an explicit IPv4 router ID") from None
        _need(not router_id.is_unspecified and not router_id.is_multicast)

    def add(self, name, settings):
        _need(settings.keys() <= {"area", "cost", "point-to-point"} and "area" in settings)
        _need(name not in self.links and settings.get("point-to-point", True) is True)
        cost = settings.get("cost", 1)
        _need(type(cost) is int and 1 <= cost <= 65535)
        self.links[name] = settings

    def protocol(self):
        _need(self.links)
        groups = {}
        for name, settings in self.links.items():
            parent, _, index = name.partition(".")
            ref = {"interface": parent, "subinterface": int(index or 0)}
            cfg = {"id": name}
            if "cost" in settings:
                cfg["metric"] = settings["cost"]
            if settings.get("point-to-point"):
                cfg["network-type"] = _POINT
            groups.setdefault(settings["area"], []).append(
                {"id": name, "config": cfg, "interface-ref": {"config": ref}}
            )
        areas = []
        for number, links in sorted(groups.items()):
            key = {"identifier": str(IPv4Address(number))}
            areas.append({**key, "config": key, "interfaces": {"interface": links}})
        key = {"identifier": IDENTIFIER, "name": self.name}
        return {
            **key,
            "config": key,
            "ospfv2": {
                "global": {"config": {"router-id": self.router_id}},
                "areas": {"area": areas},
            },
        }


def _sonic_native(frr):
    _need(not sonic_frr.ospf_template_issues(frr))
    routers = frr.pop("sonic-ospf-router", [])
    _need(len(routers) == 1 and routers[0]["vrf"] == "default")
    cfg = routers[0]["config"]
    _need(cfg.keys() == {"router-id"})
    process = Process("default", cfg["router-id"])
    for row in frr.pop("sonic-ospf-link", []):
        cfg = row["config"]
        _need(row["address"] == "0.0.0.0" and "area-id" in cfg)
        _need(cfg.keys() <= {"area-id", "metric", "network-type"})
        settings = {"area": _area(cfg["area-id"])}
        if "metric" in cfg:
            settings["cost"] = cfg["metric"]
        if "network-type" in cfg:
            _need(cfg["network-type"] == "POINT_TO_POINT_NETWORK")
            settings["point-to-point"] = True
        process.add(row["interface"], settings)
    return process


def _native(proc, platform, ports):
    _need("router-id" in proc)
    process = Process(_instance(proc.pop("id"), platform), proc.pop("router-id"))
    if platform == "iosxr":
        for area in proc.pop("area", []):
            _need(area.keys() == {"id", "area-interface"} and area["area-interface"])
            for row in area["area-interface"]:
                process.add(row.pop("name"), {"area": area["id"], **row})
    elif platform == "vyos":
        for row in proc.pop("vyos-ospf-interface", []):
            process.add(row.pop("name"), row)
    else:
        _need(platform in ospf.IOS | _SWITCH)
        for name, cfg in ports.items():
            if "ospfv2" not in cfg:
                continue
            attachment = cfg.pop("ospfv2")
            expected = None if platform == "eos" else process.name
            _need(attachment.pop("process", None) == expected)
            process.add(name, {**attachment, **cfg.pop("ospfv2-controls", {})})
    _need(not proc)
    return process


def take_native(device, platform, ethernet):
    """Consume only mapped fields of the exporter's private copy."""
    routing = device.get("routing", {})
    frr = routing.get("sonic-frr", {})
    if "ospfv2-process" not in routing and "sonic-ospf-router" not in frr:
        return None
    ports = {
        row["name"]: row["config"] for row in device.get("interfaces", {}).get("interface", [])
    }
    if "sonic-ospf-router" in frr:
        _need(platform == "sonic")
        process = _sonic_native(frr)
        if not frr:
            del routing["sonic-frr"]
    else:
        procs = routing.pop("ospfv2-process")
        _need(len(procs) == 1)
        process = _native(procs[0], platform, ports)
    if not routing:
        del device["routing"]
    if platform == "nxos":
        cfg = device.get("system", {}).get("config", {})
        _need("ospf" in cfg.get("nxos-feature", []))
        cfg["nxos-feature"].remove("ospf")
        if not cfg["nxos-feature"]:
            del cfg["nxos-feature"]
        if not cfg and device["system"].keys() == {"config"}:
            del device["system"]
    for name in process.links:
        cfg = _port(ports, name, ethernet)
        if platform in _SWITCH and "." not in name:
            if cfg.pop("routed", None) is not True:
                raise ConfigError("Include no switchport on each OSPFv2 Ethernet link")
    return process.protocol()


def read(protocol):
    """Rebuild only supported fields. The caller compares the complete source document."""
    data = protocol["ospfv2"]
    process = Process(protocol["name"], data["global"]["config"]["router-id"])
    for area in data["areas"]["area"]:
        number = _area(area["identifier"])
        for link in area["interfaces"]["interface"]:
            cfg = link["config"]
            settings = {"area": number}
            if "metric" in cfg:
                settings["cost"] = cfg["metric"]
            if "network-type" in cfg:
                _need(cfg["network-type"] == _POINT)
                settings["point-to-point"] = True
            ref = link["interface-ref"]["config"]
            unit = ref["subinterface"]
            _need(type(unit) is int and unit >= 0 and "." not in ref["interface"])
            name = ref["interface"] + (f".{unit}" if unit else "")
            _need(name == link["id"])
            process.add(name, settings)
    return process


def normalize(data):
    areas = data["areas"]["area"]
    for area in areas:
        for row in (area, area["config"]):
            row["identifier"] = str(IPv4Address(_area(row["identifier"])))
        area["interfaces"]["interface"].sort(key=lambda item: item["id"])
    areas.sort(key=lambda item: item["identifier"])


def bind(device, process, platform, names, ethernet, instance):
    tag = _instance(process.name if instance is None else instance, platform)
    routing = device.setdefault("routing", {})
    proc = {"id": tag, "router-id": process.router_id}
    if platform == "sonic":
        frr = routing.setdefault("sonic-frr", {})
        frr["sonic-ospf-router"] = [{"vrf": "default", "config": {"router-id": process.router_id}}]
        frr["sonic-ospf-link"] = []
    else:
        routing["ospfv2-process"] = [proc]
    if platform == "nxos":
        system = device.setdefault("system", {}).setdefault("config", {})
        system.setdefault("nxos-feature", []).append("ospf")
    ports = {
        row["name"]: row["config"] for row in device.get("interfaces", {}).get("interface", [])
    }
    areas = {}
    for source, settings in process.links.items():
        parent, dot, unit = source.partition(".")
        name = names.get(parent, parent) + dot + unit
        cfg = _port(ports, name, ethernet)
        controls = dict(settings)
        number = controls.pop("area")
        if platform == "iosxr":
            areas.setdefault(number, []).append({"name": name, **controls})
        elif platform == "vyos":
            proc.setdefault("vyos-ospf-interface", []).append({"name": name, **settings})
        elif platform == "sonic":
            values = {"area-id": str(IPv4Address(number))}
            if "cost" in controls:
                values["metric"] = controls["cost"]
            if controls.get("point-to-point"):
                values["network-type"] = "POINT_TO_POINT_NETWORK"
            frr["sonic-ospf-link"].append(
                {"interface": name, "address": "0.0.0.0", "config": values}
            )
        else:
            if platform in _SWITCH and not dot:
                cfg["routed"] = True
            cfg["ospfv2"] = {"area": number}
            if platform != "eos":
                cfg["ospfv2"]["process"] = tag
            if controls:
                cfg["ospfv2-controls"] = controls
    if areas:
        proc["area"] = [{"id": number, "area-interface": links} for number, links in areas.items()]
