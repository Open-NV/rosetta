"""Lossless mappings for a subset of the OpenConfig models bundled by NTC."""

import re
from copy import deepcopy
from decimal import DecimalException
from ipaddress import ip_interface

from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from . import encapsulation, ethernet, sonic, xr_interfaces
from . import openconfig_switching as switched
from .model import PLATFORMS, ROOT, ConfigError, validate
from .openconfig_system import expand_default_ports, export_system, import_system

SYSTEM = "openconfig-system:system"
INTERFACES = "openconfig-interfaces:interfaces"
VLAN = "openconfig-vlan:vlan"
INSTANCES = "openconfig-network-instance:network-instances"
L3VRF = "openconfig-network-instance-types:L3VRF"
IPV4 = "openconfig-if-ip:ipv4"
IPV6 = "openconfig-if-ip:ipv6"
_IPV4_ROLES = frozenset({"ios", "iosxe", "iosxe_sdwan", "iosxr", "nxos", "eos"})
_ETHERNET = re.compile(
    r"(?:Ethernet|(?:Ten|TwentyFive|Forty|Hundred|FourHundred)?GigabitEthernet|FastEthernet|TenGigE|TwentyFiveGigE|"
    r"FortyGigE|HundredGigE|FourHundredGigE|eth|lan)[0-9]+(?:/[0-9]+)*"
)
_ERROR = "Outside the supported OpenConfig subset"


def _check_schema(data):
    # Keep the larger OpenConfig library off the default CLI path.
    from ntc_rosetta.yang import get_data_model

    if not isinstance(data, dict) or not data or data.keys() - {SYSTEM, INTERFACES, INSTANCES}:
        raise ConfigError(_ERROR)
    try:
        tree = get_data_model().from_raw(deepcopy(data))
        tree.validate(ctype=ContentType.config)
        if tree.raw_value() != data:
            raise ConfigError(_ERROR)
    except (
        YangsonException,
        DecimalException,
        KeyError,
        TypeError,
        ValueError,
        AttributeError,
        IndexError,
        RecursionError,
    ):
        raise ConfigError("Invalid OpenConfig configuration data") from None


def _interface_type(name):
    if re.fullmatch(r"(?:Loopback[0-9]+|lo[0-9]*)", name):
        return "iana-if-type:softwareLoopback"
    if _ETHERNET.fullmatch(name):
        return switched.ETH
    if switched.PORT_CHANNEL.fullmatch(name):
        return switched.LAG
    raise ConfigError("OpenConfig requires a recognized loopback or Ethernet interface")


def _settings(config):
    return {k: config[k] for k in ("description", "enabled") if k in config}


def _wire_match(cfg, index, platform):
    tags = cfg.get("dot1q")
    if platform == "sonic":
        # CONFIG_DB encodes the tag in the VLAN_SUB_INTERFACE key, unlike EOS.
        if sonic.interface_table(cfg["name"]) != "VLAN_SUB_INTERFACE" or tags is not None:
            raise ConfigError(_ERROR)
        tags = {"outer-id": index}
    if not tags or type(tags["outer-id"]) is not int:
        raise ConfigError("A routed subinterface needs an exact VLAN match")
    if tags.keys() == {"outer-id"}:
        return {"single-tagged": {"config": {"vlan-id": tags["outer-id"]}}}
    if platform == "iosxr":
        if tags.get("xr-outer-tag") != "dot1q":
            raise ConfigError("Only explicit IOS XR dot1q pairs are supported")
        tags = {k: v for k, v in tags.items() if k != "xr-outer-tag"}
    if tags.keys() != {"outer-id", "inner-id"} or type(tags["inner-id"]) is not int:
        raise ConfigError("Unsupported VLAN match or tag protocol")
    if platform not in (None, "iosxr", "iosxe"):
        raise ConfigError("No double tag mapping for this platform")
    pair = {"outer-vlan-id": tags["outer-id"], "inner-vlan-id": tags["inner-id"]}
    return {"double-tagged": {"config": pair}}


def _export_unit(cfg, index, platform):
    unit = {"index": index, "config": {"index": index}}
    if index:
        unit["config"].update(_settings(cfg))
        unit[VLAN] = {"match": _wire_match(cfg, index, platform)}
    for address in cfg.get("address", []):
        iface = ip_interface(address)
        family = IPV4 if iface.version == 4 else IPV6
        if family == IPV4 and IPV6 in unit:
            # Rosetta preserves address order. JSON object key order cannot represent it.
            raise ConfigError("Rosetta requires IPv4 before IPv6 on the same OpenConfig unit")
        ip = str(iface.ip)
        entry = {"ip": ip, "config": {"ip": ip, "prefix-length": iface.network.prefixlen}}
        entries = unit.setdefault(family, {"addresses": {"address": []}})["addresses"]["address"]
        if family == IPV4 and entries:
            entries[0]["config"]["type"] = "PRIMARY"
            entry["config"]["type"] = "SECONDARY"
        entries.append(entry)
    return unit


def _export_vrfs(instances):
    if instances.keys() != {"network-instance"} or not instances["network-instance"]:
        raise ConfigError(_ERROR)
    result = {}
    for row in instances["network-instance"]:
        name = row["name"]
        if row != {"name": name, "config": {"name": name}} or name == "default":
            raise ConfigError("Only named Layer 3 VRFs without extra settings are supported")
        result[name] = {"name": name, "config": {"name": name, "type": L3VRF}}
    return result


def _export_ports(interfaces, vrfs, platform):
    if interfaces.keys() != {"interface"} or not interfaces["interface"]:
        raise ConfigError(_ERROR)
    ports = {}
    bare = set()
    for item in interfaces["interface"]:
        cfg = item["config"]
        if (
            item.keys() != {"name", "config"}
            or cfg.keys()
            - {"name", "description", "enabled", "address", "dot1q", "vrf"}
            - switched.FIELDS
            or cfg.get("address") == []
        ):
            raise ConfigError(_ERROR)
        name = item["name"]
        parent, dot, suffix = name.partition(".")
        if dot and (not _ETHERNET.fullmatch(parent) or not encapsulation.PHYSICAL.fullmatch(name)):
            raise ConfigError("Expected a numbered Ethernet subinterface")
        index = int(suffix) if dot else 0
        config = {"name": parent, "type": _interface_type(parent)}
        port = ports.setdefault(parent, {"name": parent, "config": config})
        if switched.FIELDS.intersection(cfg):
            if dot:
                raise ConfigError("Switched VLANs require a parent interface")
            port.update(switched.export_port(cfg, config["type"]))
        elif config["type"] == switched.LAG:
            raise ConfigError("Only switched port channels have an OpenConfig mapping")
        if not index:
            port["config"].update(_settings(cfg))
            if cfg.keys() == {"name"}:
                bare.add(parent)
        if index or "address" in cfg or "vrf" in cfg:
            units = port.setdefault("subinterfaces", {"subinterface": []})["subinterface"]
            units.append(_export_unit(cfg, index, platform))
        if "vrf" in cfg:
            if cfg["vrf"] not in vrfs:
                raise ConfigError("Include the VRF declaration for this interface")
            vrf = vrfs[cfg["vrf"]]
            binding = {"id": name, "interface": parent, "subinterface": index}
            vrf.setdefault("interfaces", {"interface": []})["interface"].append(
                {"id": name, "config": binding}
            )
    if any(
        "subinterfaces" in p and (switched.ETHERNET in p or switched.AGGREGATION in p)
        for p in ports.values()
    ):
        raise ConfigError("A switched port cannot also have routed units")
    if any("subinterfaces" in ports[name] for name in bare):
        raise ConfigError("Cannot distinguish an empty parent from an implied Ethernet port")
    return list(ports.values())


def _export(candidate, platform=None):
    device = deepcopy(candidate[ROOT])
    switched.prepare_source(device, platform)
    if not device or device.keys() - {"system", "interfaces", "network-instances", "vlans"}:
        raise ConfigError(_ERROR)
    result = {}
    if "system" in device:
        result[SYSTEM] = export_system(device["system"])
    vrfs = {}
    if "network-instances" in device:
        vrfs = _export_vrfs(device["network-instances"])
    instances = list(vrfs.values())
    if "vlans" in device:
        instances.append(switched.export_vlans(device["vlans"]))
    if instances:
        result[INSTANCES] = {"network-instance": instances}
    if "interfaces" in device:
        result[INTERFACES] = {"interface": _export_ports(device["interfaces"], vrfs, platform)}
    return result


def _require_ipv4_roles(device, platform):
    # CONFIG_DB keys and VyOS address entries don't explicitly select the
    # source IPv4 address. Do not silently choose one from their display order.
    if platform not in _IPV4_ROLES:
        for row in device.get("interfaces", {}).get("interface", []):
            if sum(":" not in addr for addr in row["config"].get("address", [])) > 1:
                raise ConfigError("Multiple IPv4 addresses require a profile with explicit roles")


def to_openconfig(candidate, *, platform=None, eos_switchports=None):
    """Export a native candidate. Supply the source OS for implicit or OS-specific tags."""
    if platform is not None and platform not in PLATFORMS:
        raise ConfigError("Unknown platform")
    model = validate(candidate)
    _require_ipv4_roles(model[ROOT], platform)
    if eos_switchports is not None:
        if platform != "eos":
            raise ConfigError("Switchport observations require an EOS source")
        model = deepcopy(model)
        switched.confirm_eos_ports(model[ROOT], eos_switchports)
        model = validate(model)
    result = _export(model, platform)
    _check_schema(result)
    return result


def _integer(value):
    if type(value) is not int:
        raise ConfigError("Expected an OpenConfig integer")
    return value


def _import_tags(unit):
    match = unit[VLAN]["match"]
    if match.keys() == {"single-tagged"}:
        return {"outer-id": _integer(match["single-tagged"]["config"]["vlan-id"])}
    if match.keys() == {"double-tagged"}:
        cfg = match["double-tagged"]["config"]
        return {
            "outer-id": _integer(cfg["outer-vlan-id"]),
            "inner-id": _integer(cfg["inner-vlan-id"]),
        }
    raise ConfigError("Expected one exact OpenConfig VLAN match")


def _import_vrfs(instances, bindings, device):
    rows = []
    for vrf in instances["network-instance"]:
        if vrf["name"] == "default":
            device["vlans"] = switched.import_vlans(vrf)
            continue
        name = vrf["name"]
        rows.append({"name": name, "config": {"name": name}})
        for member in vrf.get("interfaces", {}).get("interface", []):
            cfg = member["config"]
            key = (cfg["interface"], _integer(cfg["subinterface"]))
            if key in bindings:
                raise ConfigError("An interface cannot belong to multiple VRFs")
            bindings[key] = name
    if rows:
        device["network-instances"] = {"network-instance": rows}


def _ipv4_primary_first(rows):
    """OpenConfig defaults an omitted type to PRIMARY, independently of list order."""

    def secondary(row):
        return row["config"].get("type", "PRIMARY") == "SECONDARY"

    if sum(not secondary(row) for row in rows) != 1:
        raise ConfigError("An IPv4 address list requires exactly one primary address")
    return sorted(rows, key=secondary)


def _import_port(item, bindings):
    parent = item["name"]
    base = {"name": parent, **_settings(item["config"])}
    if switched.ETHERNET in item or switched.AGGREGATION in item:
        if "subinterfaces" in item:
            raise ConfigError("A switched port cannot also have routed units")
        base.update(switched.import_port(item))
    units = item.get("subinterfaces", {}).get("subinterface", [])
    rows = []
    for unit in units:
        index = _integer(unit["index"])
        if _integer(unit["config"]["index"]) != index:
            raise ConfigError(_ERROR)
        cfg = base
        if index:
            cfg = {
                "name": f"{parent}.{index}",
                "dot1q": _import_tags(unit),
                **_settings(unit["config"]),
            }
        if (parent, index) in bindings:
            cfg["vrf"] = bindings.pop((parent, index))
        for family in (IPV4, IPV6):
            if family not in unit:
                continue
            addresses = unit[family]["addresses"]["address"]
            if family == IPV4:
                addresses = _ipv4_primary_first(addresses)
            for address in addresses:
                prefix = _integer(address["config"]["prefix-length"])
                cfg.setdefault("address", []).append(f"{address['ip']}/{prefix}")
        if index:
            rows.append({"name": cfg["name"], "config": cfg})
    if not units or base.keys() != {"name"}:
        rows.insert(0, {"name": parent, "config": base})
    return rows


def _ordered(data):
    """Compare keyed unit and VRF lists independently of order and expand default ports."""
    result = deepcopy(data)
    if SYSTEM in data:
        expand_default_ports(result[SYSTEM])
    result.get(INSTANCES, {}).get("network-instance", []).sort(key=lambda row: row["name"])
    for port in result.get(INTERFACES, {}).get("interface", []):
        for key in (switched.ETHERNET, switched.AGGREGATION):
            if key in port:
                cfg = port[key][switched.SWITCHED]["config"]
                if "trunk-vlans" in cfg:
                    cfg["trunk-vlans"] = switched.trunk_list(
                        switched.trunk_expression(cfg["trunk-vlans"])
                    )
        units = port.get("subinterfaces", {}).get("subinterface", [])
        units.sort(key=lambda row: row["index"])
        for unit in units:
            if IPV4 in unit:
                group = unit[IPV4]["addresses"]
                group["address"] = _ipv4_primary_first(group["address"])
                # The explicit primary and the schema default are equivalent.
                group["address"][0]["config"].pop("type", None)
    for vrf in result.get(INSTANCES, {}).get("network-instance", []):
        vrf.get("interfaces", {}).get("interface", []).sort(key=lambda row: row["id"])
    return result


def _target_ports(device, platform, interface_map):
    ports = device.get("interfaces", {}).get("interface", [])
    parents = {item["name"].partition(".")[0] for item in ports}
    if not isinstance(interface_map, dict) or interface_map.keys() - parents:
        raise ConfigError("Unknown source interface in port mapping")
    targets = set()
    for parent in parents:
        target = interface_map.get(parent, parent)
        if not isinstance(target, str) or _interface_type(parent) != _interface_type(target):
            raise ConfigError("The target interface must be the same type")
        if target in targets:
            raise ConfigError("Multiple source ports map to the same target")
        targets.add(target)
        if not platform:
            continue
        if switched.PORT_CHANNEL.fullmatch(parent):
            if platform not in switched.PROFILES:
                raise ConfigError("No switched port-channel mapping for this target")
            pattern = (
                sonic.L3_TABLES["PORTCHANNEL_INTERFACE"]
                if platform == "sonic"
                else r"[Pp]ort-[Cc]hannel[1-9][0-9]{0,4}"
            )
        elif _ETHERNET.fullmatch(parent):
            pattern = {
                "iosxr": xr_interfaces.ETHERNET,
                "sonic": sonic.L3_TABLES["INTERFACE"],
                "vyos": r"(?:eth|lan)[0-9]+",
            }.get(platform, ethernet.PORTS.get(platform, ethernet.CATALYST))
        else:
            pattern = "lo" if platform == "vyos" else r"Loopback[0-9]+"
        if not re.fullmatch(pattern, target):
            raise ConfigError("Specify a valid target interface name with --rename-interface")
    for item in ports:
        parent, dot, suffix = item["name"].partition(".")
        cfg = item["config"]
        item["name"] = cfg["name"] = interface_map.get(parent, parent) + dot + suffix
        if not dot:
            continue
        tags = cfg["dot1q"]
        if platform in {"sonic", "vyos"} and tags != {"outer-id": int(suffix)}:
            raise ConfigError("Target requires one VLAN tag equal to the subinterface index")
        if platform == "sonic":
            sonic.interface_table(item["name"])
            del cfg["dot1q"]
        elif "inner-id" in tags and platform == "iosxr":
            tags["xr-outer-tag"] = "dot1q"
        elif "inner-id" in tags and platform not in (None, "iosxe"):
            raise ConfigError("Target does not support this double tag mapping")


def from_openconfig(data, *, platform=None, interface_map=None):
    """Check losslessness before adapting port names and tag syntax for a target."""
    if platform is not None and platform not in PLATFORMS:
        raise ConfigError("Unknown platform")
    _check_schema(data)
    device = {}
    bindings = {}
    try:
        if SYSTEM in data:
            device["system"] = import_system(data[SYSTEM])
        if INSTANCES in data:
            _import_vrfs(deepcopy(data[INSTANCES]), bindings, device)
        if INTERFACES in data:
            device["interfaces"] = {
                "interface": [
                    row
                    for item in data[INTERFACES]["interface"]
                    for row in _import_port(item, bindings)
                ]
            }
        candidate = validate({ROOT: device})
        if bindings or _ordered(_export(candidate)) != _ordered(data):
            raise ConfigError(_ERROR)
    except (KeyError, IndexError, TypeError, AttributeError):
        raise ConfigError(_ERROR) from None
    if interface_map is None and platform is None:
        return candidate
    if platform is not None:
        _require_ipv4_roles(device, platform)
    _target_ports(device, platform, {} if interface_map is None else interface_map)
    switched.prepare_target(device, platform)
    return validate({ROOT: device})
