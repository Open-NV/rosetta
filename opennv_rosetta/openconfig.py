"""Lossless mappings for a subset of the OpenConfig models bundled by NTC."""

import re
from copy import deepcopy
from decimal import DecimalException
from ipaddress import ip_interface

from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from . import encapsulation, ethernet, openconfig_bgp, openconfig_static, sonic, xr_interfaces
from . import openconfig_acl as access
from . import openconfig_ethernet as media
from . import openconfig_fdb as fdb
from . import openconfig_isis as isis
from . import openconfig_lag as lag
from . import openconfig_lldp as lldp
from . import openconfig_macsec as macsec
from . import openconfig_ospf as ospf
from . import openconfig_policy as policy
from . import openconfig_sonic_policy as sonic_policy
from . import openconfig_stp as stp
from . import openconfig_switching as switched
from . import openconfig_vrrp as vrrp
from .model import PLATFORMS, ROOT, ConfigError, validate
from .openconfig_system import (
    check_system_profile,
    expand_default_ports,
    export_system,
    import_system,
)

SYSTEM = "openconfig-system:system"
INTERFACES = "openconfig-interfaces:interfaces"
VLAN = "openconfig-vlan:vlan"
INSTANCES = "openconfig-network-instance:network-instances"
L3VRF = "openconfig-network-instance-types:L3VRF"
IPV4 = "openconfig-if-ip:ipv4"
IPV6 = "openconfig-if-ip:ipv6"
_ROUTED_VLAN = "openconfig-vlan:routed-vlan"
_L3VLAN = "iana-if-type:l3ipvlan"
_SVI = re.compile(r"Vlan([1-9][0-9]{0,3})")
_MANAGEMENT = re.compile(r"mgmt0|MgmtEth[0-9]+/(?:RP|RSP)?[0-9]+/CPU[0-9]+/[0-9]+")
_FAMILIES = {IPV4: "ipv4", IPV6: "ipv6"}
_IPV4_ROLES = frozenset({"ios", "iosxe", "iosxe_sdwan", "iosxr", "nxos", "eos"})
_ETHERNET = re.compile(
    r"(?:Ethernet|(?:Ten|TwentyFive|Forty|Hundred|FourHundred)?GigabitEthernet|FastEthernet|TenGigE|TwentyFiveGigE|"
    r"FortyGigE|HundredGigE|FourHundredGigE|eth|lan)[0-9]+(?:/[0-9]+)*"
)
_ERROR = "Outside the supported OpenConfig subset"


def _check_schema(data):
    # Keep the larger OpenConfig library off the default CLI path.
    from ntc_rosetta.yang import get_data_model

    if (
        not isinstance(data, dict)
        or not data
        or data.keys()
        - {
            SYSTEM,
            INTERFACES,
            INSTANCES,
            lag.LACP,
            policy.ROOT,
            lldp.LLDP,
            stp.ROOT,
            macsec.ROOT,
            access.ROOT,
        }
    ):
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
    if _ETHERNET.fullmatch(name) or _MANAGEMENT.fullmatch(name):
        return switched.ETH
    if _SVI.fullmatch(name):
        return _L3VLAN
    if lag.logical(name):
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
    client = cfg.get("address-client", {})
    for family, key in _FAMILIES.items():
        if key in client:
            unit.setdefault(family, {})["config"] = {"dhcp-client": client[key]}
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


def _export_ports(interfaces, vrfs, platform, groups, controls):
    if interfaces.keys() != {"interface"} or not interfaces["interface"]:
        raise ConfigError(_ERROR)
    ports = {}
    bare = set()
    for item in interfaces["interface"]:
        cfg = item["config"]
        if (
            item.keys() != {"name", "config"}
            or cfg.keys()
            - {"name", "description", "enabled", "address", "dot1q", "vrf", "address-client"}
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
        if _MANAGEMENT.fullmatch(parent) and "address-client" not in cfg:
            raise ConfigError("Only management ports with DHCP clients are mapped")
        if config["type"] == _L3VLAN:
            if "address-client" not in cfg or "vrf" in cfg or switched.FIELDS.intersection(cfg):
                raise ConfigError("Expected a DHCP client on a standalone routed VLAN")
            port["config"].update(_settings(cfg))
            ip = _export_unit(cfg, 0, platform)
            port[_ROUTED_VLAN] = {
                "config": {"vlan": int(parent[4:])},
                **{family: ip[family] for family in _FAMILIES if family in ip},
            }
            continue
        if switched.FIELDS.intersection(cfg):
            if dot:
                raise ConfigError("Switched VLANs require a parent interface")
            if config["type"] == switched.LAG and not switched.PORT_CHANNEL.fullmatch(parent):
                raise ConfigError("No switched VLAN mapping on this aggregate")
            port.update(switched.export_port(cfg, config["type"]))
        elif config["type"] == switched.LAG and parent not in groups:
            raise ConfigError("Include the member interfaces of this aggregate")
        if not index:
            port["config"].update(_settings(cfg))
            if cfg.keys() == {"name"} and parent not in controls:
                bare.add(parent)
        if index or "address" in cfg or "vrf" in cfg or "address-client" in cfg:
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


def _export(
    candidate,
    platform=None,
    *,
    imported_clients=None,
    imported_egresses=None,
    imported_groups=None,
    imported_controls=None,
    imported_macsec=None,
    imported_fdb=None,
    imported_ospf=None,
    imported_vrrp=None,
    vrrp_version=None,
    imported_acl_platform=None,
):
    device = deepcopy(candidate[ROOT])
    gateways = (
        vrrp.take_native(device, platform, _ETHERNET, vrrp_version)
        if imported_vrrp is None
        else imported_vrrp
    )
    access_lists = access.take_native(device, imported_acl_platform or platform, _ETHERNET)
    ospf_protocol = (
        imported_ospf.protocol() if imported_ospf else ospf.take_native(device, platform, _ETHERNET)
    )
    isis_protocol = isis.take_native(device, platform, _ETHERNET)
    entries = fdb.take_native(device, platform) if imported_fdb is None else imported_fdb
    lldp_controls = lldp.take_native(device, platform)
    spanning_tree = stp.take_native(device, platform, _ETHERNET)
    for row in device.get("interfaces", {}).get("interface", []):
        cfg = row["config"]
        if imported_clients is not None:
            # Compare the original OpenConfig names before binding clients to target ports.
            if row["name"] in imported_clients:
                cfg["address-client"] = imported_clients[row["name"]]
        elif client := cfg.get("address-client"):
            if not platform or client["profile"] != platform:
                raise ConfigError("Supply the matching DHCP client source profile")
            options = client.keys() - {"profile", "ipv4", "ipv6"}
            if options and not (platform == "nxos" and options == {"link-local-only"}):
                raise ConfigError("OpenConfig DHCP cannot preserve extra client options")
            if platform in {"nxos", "eos"} and _ETHERNET.fullmatch(row["name"]):
                # A routed DHCP unit on these switch ports has a mandatory native prerequisite.
                if cfg.pop("routed", None) is not True:
                    raise ConfigError("Include no switchport for this DHCP client")
    controls = (
        media.take_native(device, platform) if imported_controls is None else imported_controls
    )
    switched.prepare_source(device, platform)
    openconfig_bgp.attach_vyos_maps(device, platform)
    sonic_policy.prepare_source(device, platform)
    groups = lag.take_native(device, platform) if imported_groups is None else imported_groups
    macsec_ports = (
        macsec.take_ports(device, platform) if imported_macsec is None else imported_macsec
    )
    if (
        not device and not any(lldp_controls.values()) and not access_lists and not spanning_tree
    ) or device.keys() - {
        "macsec",
        "mac-aging",
        "system",
        "interfaces",
        "network-instances",
        "vlans",
        "routing",
        "routing-policy",
    }:
        raise ConfigError(_ERROR)
    result = {}
    if spanning_tree:
        result[stp.ROOT] = spanning_tree
    policies = {}
    if access_lists:
        result[access.ROOT] = access_lists
    if "macsec" in device or macsec_ports:
        result[macsec.ROOT] = macsec.export(device.get("macsec", {}), macsec_ports, platform)
    if "routing-policy" in device:
        result[policy.ROOT], policies = policy.export_policy(device["routing-policy"], platform)
    if "system" in device:
        result[SYSTEM] = export_system(device["system"])
    vrfs = {}
    if "network-instances" in device:
        vrfs = _export_vrfs(device["network-instances"])
    instances = dict(vrfs)
    if "vlans" in device:
        instances["default"] = switched.export_vlans(device["vlans"])
    if entries or "mac-aging" in device:
        if entries and "vlans" not in device:
            raise ConfigError("Include the VLANs referenced by static MAC entries")
        default = instances.setdefault(
            "default", {"name": "default", "config": dict(switched.DEFAULT)}
        )
        default["fdb"] = fdb.export(entries, device.get("mac-aging"))
    if "routing" in device:
        ports = {
            item["name"]: item["config"]
            for item in device.get("interfaces", {}).get("interface", [])
        }
        routing = dict(device["routing"])
        if "bgp" in routing:
            for name, protocol in openconfig_bgp.export_instances(
                routing.pop("bgp"), platform, policies
            ):
                if name == "default":
                    instances.setdefault(name, {"name": name, "config": dict(switched.DEFAULT)})
                elif name not in vrfs:
                    raise ConfigError("A BGP VRF needs its network instance declaration")
                instances[name].setdefault("protocols", {"protocol": []})["protocol"].append(
                    protocol
                )
        if routing or not device["routing"]:
            openconfig_static.export_routes(routing, instances, ports, platform, imported_egresses)
    for protocol in (isis_protocol, ospf_protocol):
        if protocol is None:
            continue
        default = instances.setdefault(
            "default", {"name": "default", "config": dict(switched.DEFAULT)}
        )
        default.setdefault("protocols", {"protocol": []})["protocol"].append(protocol)
    if instances:
        result[INSTANCES] = {"network-instance": list(instances.values())}
    if "interfaces" in device:
        ports = _export_ports(device["interfaces"], vrfs, platform, groups, controls)
        result[INTERFACES] = {"interface": ports}
        lag.emit(groups, ports, result)
        media.emit(controls, ports)
        vrrp.emit(gateways, ports)
    if any(not _ETHERNET.fullmatch(name) for name in lldp_controls["ports"]):
        raise ConfigError("Expected a physical LLDP interface")
    result.update(lldp.export(lldp_controls, result.get(INTERFACES, {})))
    return result


def _require_ipv4_roles(device, platform):
    # CONFIG_DB keys and VyOS address entries don't explicitly select the
    # source IPv4 address. Do not silently choose one from their display order.
    if platform not in _IPV4_ROLES:
        for row in device.get("interfaces", {}).get("interface", []):
            if sum(":" not in addr for addr in row["config"].get("address", [])) > 1:
                raise ConfigError("Multiple IPv4 addresses require a profile with explicit roles")


def _vrf_settings(device, platform, tables, *, exporting):
    """Bind local VyOS table numbers separately from the portable VRF name."""
    if platform == "iosxe_sdwan":
        from .sdwan import is_service_vpn

        for route in device.get("routing", {}).get("vrf-static-route", []):
            if not is_service_vpn(route["vrf"]):
                raise ConfigError("Managed static routes require a service VPN ID")
    if tables is None:
        if platform == "vyos" and device.get("routing", {}).get("vrf-static-route"):
            raise ConfigError("Specify --vrf-table NAME=ID for each named VyOS routing table")
        return
    if platform != "vyos" or not isinstance(tables, dict):
        raise ConfigError("Routing table IDs require a VyOS profile")
    rows = device.get("network-instances", {}).get("network-instance", [])
    if not rows or tables.keys() != {row["name"] for row in rows}:
        raise ConfigError("Specify exactly one routing table ID per declared VyOS VRF")
    for row in rows:
        cfg = row["config"]
        table = tables[row["name"]]
        if type(table) is not int or not 1 <= table <= 4294967295:
            raise ConfigError("Expected a positive VyOS routing table ID")
        if exporting:
            if cfg.pop("table", None) != table:
                raise ConfigError("Supplied table ID differs from the VyOS configuration")
        else:
            cfg["table"] = table


def to_openconfig(
    candidate, *, platform=None, eos_switchports=None, vrf_tables=None, vrrp_version=None
):
    """Export a native candidate. Supply the source OS for implicit or OS-specific tags."""
    if platform is not None and platform not in PLATFORMS:
        raise ConfigError("Unknown platform")
    model = validate(candidate)
    check_system_profile(model[ROOT].get("system", {}).get("config", {}), platform)
    _require_ipv4_roles(model[ROOT], platform)
    _vrf_settings(model[ROOT], platform, vrf_tables, exporting=True)
    if eos_switchports is not None:
        if platform != "eos":
            raise ConfigError("Switchport observations require an EOS source")
        model = deepcopy(model)
        switched.confirm_eos_ports(model[ROOT], eos_switchports)
        model = validate(model)
    result = _export(model, platform, vrrp_version=vrrp_version)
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


def _import_vrfs(instances, bindings, device, egresses, platform, entries):
    process = None
    rows = []
    for vrf in instances["network-instance"]:
        for protocol in vrf.pop("protocols", {}).get("protocol", []):
            if protocol["config"] == openconfig_static.PROTOCOL:
                openconfig_static.import_routes(protocol, vrf["name"], device, egresses)
            elif protocol["config"] == openconfig_bgp.PROTOCOL:
                openconfig_bgp.import_bgp(protocol["bgp"], platform, device, vrf["name"])
            elif (
                protocol["config"].get("identifier") == isis.IDENTIFIER and vrf["name"] == "default"
            ):
                isis.read(protocol, platform, device)
            elif (
                protocol["config"].get("identifier") == ospf.IDENTIFIER and vrf["name"] == "default"
            ):
                if platform is None or process is not None:
                    raise ConfigError("Specify a target platform and a single OSPFv2 process")
                process = ospf.read(protocol)
            else:
                raise ConfigError("Expected STATIC, BGP, default-instance IS-IS or OSPFv2")
        if vrf["name"] == "default":
            if "fdb" in vrf:
                entries.extend(fdb.read(vrf.pop("fdb"), platform, device))
            if "vlans" in vrf:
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
    return process


def _ipv4_primary_first(rows):
    """OpenConfig defaults an omitted type to PRIMARY, independently of list order."""

    def secondary(row):
        return row["config"].get("type", "PRIMARY") == "SECONDARY"

    if sum(not secondary(row) for row in rows) != 1:
        raise ConfigError("An IPv4 address list requires exactly one primary address")
    return sorted(rows, key=secondary)


def _import_ip(unit, cfg, clients):
    for family, key in _FAMILIES.items():
        if family not in unit:
            continue
        group = unit[family]
        if "dhcp-client" in group.get("config", {}):
            value = group["config"]["dhcp-client"]
            if type(value) is not bool:
                raise ConfigError("Expected an explicit DHCP client boolean")
            clients.setdefault(cfg["name"], {})[key] = value
        if "addresses" in group:
            addresses = group["addresses"]["address"]
            if family == IPV4:
                addresses = _ipv4_primary_first(addresses)
            for address in addresses:
                prefix = _integer(address["config"]["prefix-length"])
                cfg.setdefault("address", []).append(f"{address['ip']}/{prefix}")


def _import_port(item, bindings, clients, controls):
    parent = item["name"]
    media.read(item, controls)
    if parent in controls and not _ETHERNET.fullmatch(parent):
        raise ConfigError("Ethernet controls require a physical port")
    base = {"name": parent, **_settings(item["config"])}
    if any(
        switched.SWITCHED in item.get(key, {}) for key in (switched.ETHERNET, switched.AGGREGATION)
    ):
        if "subinterfaces" in item:
            raise ConfigError("A switched port cannot also have routed units")
        base.update(switched.import_port(item))
    if _ROUTED_VLAN in item:
        svi = item[_ROUTED_VLAN]
        tag = _integer(svi["config"]["vlan"])
        if not 1 <= tag <= 4094 or parent != f"Vlan{tag}":
            raise ConfigError("The SVI name must match its VLAN ID")
        _import_ip(svi, base, clients)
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
        _import_ip(unit, cfg, clients)
        if index:
            rows.append({"name": cfg["name"], "config": cfg})
    if not units or base.keys() != {"name"} or parent in clients or parent in controls:
        rows.insert(0, {"name": parent, "config": base})
    return rows


def _ordered(data):
    """Compare keyed lists independently of order and expand default ports."""
    result = deepcopy(data)
    result.get(lldp.LLDP, {}).get("interfaces", {}).get("interface", []).sort(
        key=lambda row: row["name"]
    )
    suppressions = result.get(lldp.LLDP, {}).get("config", {}).get(lldp.SUPPRESS)
    if suppressions is not None:
        suppressions.sort()
    if policy.ROOT in result:
        # VyOS can reorder independent definitions. Preserve statement order
        # within each policy and the order of policies applied to a peer.
        rules = result[policy.ROOT]
        sets = rules.get("defined-sets", {}).get("prefix-sets", {}).get("prefix-set", [])
        definitions = rules.get("policy-definitions", {}).get("policy-definition", [])
        for rows in (sets, definitions):
            rows.sort(key=lambda row: row["name"])
    if SYSTEM in data:
        expand_default_ports(result[SYSTEM])
    result.get(INSTANCES, {}).get("network-instance", []).sort(key=lambda row: row["name"])
    result.get(lag.LACP, {}).get("interfaces", {}).get("interface", []).sort(
        key=lambda row: row["name"]
    )
    for port in result.get(INTERFACES, {}).get("interface", []):
        for key in (switched.ETHERNET, switched.AGGREGATION):
            if switched.SWITCHED in port.get(key, {}):
                cfg = port[key][switched.SWITCHED]["config"]
                if "trunk-vlans" in cfg:
                    cfg["trunk-vlans"] = switched.trunk_list(
                        switched.trunk_expression(cfg["trunk-vlans"])
                    )
        units = port.get("subinterfaces", {}).get("subinterface", [])
        units.sort(key=lambda row: row["index"])
        for unit in units:
            if "addresses" in unit.get(IPV4, {}):
                group = unit[IPV4]["addresses"]
                group["address"] = _ipv4_primary_first(group["address"])
                # The explicit primary and the schema default are equivalent.
                group["address"][0]["config"].pop("type", None)
    for vrf in result.get(INSTANCES, {}).get("network-instance", []):
        if "mac-table" in vrf.get("fdb", {}):
            for row in vrf["fdb"]["mac-table"]["entries"]["entry"]:
                row["mac-address"] = row["mac-address"].lower()
                row["config"]["mac-address"] = row["config"]["mac-address"].lower()
        protocols = vrf.get("protocols", {}).get("protocol", [])
        protocols.sort(key=lambda row: (row["identifier"], row["name"]))
        for protocol in protocols:
            if "isis" in protocol:
                isis.normalize(protocol["isis"])
            if "ospfv2" in protocol:
                ospf.normalize(protocol["ospfv2"])
            if "bgp" in protocol:
                openconfig_bgp.normalize_neighbors(protocol["bgp"])
            if "static-routes" in protocol:
                openconfig_static.normalize_paths(protocol)
        vrf.get("interfaces", {}).get("interface", []).sort(key=lambda row: row["id"])
    return result


def _target_ports(device, platform, interface_map, clients, groups):
    ports = device.get("interfaces", {}).get("interface", [])
    parents = {item["name"].partition(".")[0] for item in ports}
    if not isinstance(interface_map, dict) or interface_map.keys() - parents:
        raise ConfigError("Unknown source interface in port mapping")
    targets = set()
    for parent in parents:
        target = interface_map.get(parent, parent)
        if not isinstance(target, str) or _interface_type(parent) != _interface_type(target):
            raise ConfigError("The target interface must be the same type")
        if bool(_MANAGEMENT.fullmatch(parent)) != bool(_MANAGEMENT.fullmatch(target)):
            raise ConfigError("Management ports cannot be mapped to front-panel ports")
        if target in targets:
            raise ConfigError("Multiple source ports map to the same target")
        targets.add(target)
        if not platform:
            continue
        if _SVI.fullmatch(parent):
            if platform != "nxos" or target != parent:
                raise ConfigError("Keep the original Nexus DHCP VLAN ID")
            continue
        if _MANAGEMENT.fullmatch(parent):
            if platform not in {"nxos", "iosxr"}:
                raise ConfigError("Unsupported DHCP management target")
            # Final native validation checks the platform-specific management name.
            continue
        if parent in groups:
            continue  # Validate the renamed LAG and member IDs together in lag.bind.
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
        if item["name"] in clients:
            client = {"profile": platform, **clients[item["name"]]}
            if platform == "nxos" and client.get("ipv6"):
                client["link-local-only"] = True
            if platform in {"eos", "nxos"} and _ETHERNET.fullmatch(parent):
                cfg["routed"] = True
            cfg["address-client"] = client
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


def from_openconfig(
    data,
    *,
    platform=None,
    interface_map=None,
    vrf_tables=None,
    isis_instance=None,
    ospf_instance=None,
    vrrp_version=None,
    vrrp_group=None,
):
    """Check losslessness before adapting port names and tag syntax for a target."""
    if platform is not None and platform not in PLATFORMS:
        raise ConfigError("Unknown platform")
    _check_schema(data)
    data = isis.rename(data, INSTANCES, platform, isis_instance)
    # Port protections must be checked against the final, renamed switchports.
    spanning_tree = data.get(stp.ROOT)
    if spanning_tree is not None:
        if platform is None:
            raise ConfigError("Specify a target platform for spanning tree")
        data = {key: value for key, value in data.items() if key != stp.ROOT}
    device = {}
    bindings = {}
    clients = {}
    egresses = {}
    groups = {}
    controls = {}
    port_cfg = {}
    macsec_ports = {}
    entries = []
    ospf_process = None
    try:
        gateways = vrrp.read(
            data.get(INTERFACES, {}).get("interface", []), platform, vrrp_version, vrrp_group
        )
        if macsec.ROOT in data:
            device["macsec"], macsec_ports = macsec.read(data[macsec.ROOT], platform)
        if policy.ROOT in data:
            device["routing-policy"] = policy.import_policy(data[policy.ROOT], platform)
        if SYSTEM in data:
            device["system"] = import_system(data[SYSTEM], platform)
            check_system_profile(device["system"]["config"], platform)
        if lldp.LLDP in data:
            global_cfg, port_cfg = lldp.import_lldp(data[lldp.LLDP], platform)
            if global_cfg:
                device.setdefault("system", {"config": {}}).setdefault("config", {}).update(
                    global_cfg
                )
        if INSTANCES in data:
            ospf_process = _import_vrfs(
                deepcopy(data[INSTANCES]), bindings, device, egresses, platform, entries
            )
        if INTERFACES in data:
            groups = lag.read(data[INTERFACES]["interface"], data)
            device["interfaces"] = {
                "interface": [
                    row
                    for item in data[INTERFACES]["interface"]
                    for row in _import_port(item, bindings, clients, controls)
                ]
            }
        if access.ROOT in data:
            access.read(data[access.ROOT], device, platform, _ETHERNET)
        isis.prepare_ports(device, _ETHERNET)
        if port_cfg:
            present = {row["name"] for row in device.get("interfaces", {}).get("interface", [])}
            if not port_cfg.keys() <= present or not all(
                _ETHERNET.fullmatch(name) for name in port_cfg
            ):
                raise ConfigError("LLDP interfaces must reference declared base interfaces")
            for row in device["interfaces"]["interface"]:
                if row["name"] in port_cfg:
                    row["config"].update(
                        {
                            "lldp-transmit": port_cfg[row["name"]],
                            "lldp-receive": port_cfg[row["name"]],
                        }
                    )
        if platform == "sonic":
            sonic_policy.prepare_target(device)
        candidate = validate({ROOT: device})
        if controls and platform is None:
            raise ConfigError("Specify a target platform for Ethernet controls")
        if groups and platform is None:
            raise ConfigError("Specify a target platform for link aggregation")
        if clients and platform is None:
            raise ConfigError("Specify a target platform for DHCP clients")
        if egresses and platform is None:
            raise ConfigError("Specify a target platform for a route with an interface reference")
        if bindings or (
            data
            and _ordered(
                _export(
                    candidate,
                    imported_clients=clients,
                    imported_egresses=egresses,
                    imported_groups=groups,
                    imported_controls=controls,
                    imported_macsec=macsec_ports,
                    imported_fdb=entries,
                    imported_ospf=ospf_process,
                    imported_vrrp=gateways,
                    imported_acl_platform=platform if access.ROOT in data else None,
                )
            )
            != _ordered(data)
        ):
            raise ConfigError(_ERROR)
    except (KeyError, IndexError, TypeError, AttributeError):
        raise ConfigError(_ERROR) from None
    if ospf_instance is not None and ospf_process is None:
        raise ConfigError("--ospf-instance requires an OSPFv2 process")
    _vrf_settings(device, platform, vrf_tables, exporting=False)
    if interface_map is None and platform is None:
        return candidate
    if platform is not None:
        _require_ipv4_roles(device, platform)
    _target_ports(device, platform, {} if interface_map is None else interface_map, clients, groups)
    if access.ROOT in data and platform == "sonic":
        access.bind_sonic(device, interface_map or {})
    if ospf_process:
        ospf.bind(device, ospf_process, platform, interface_map or {}, _ETHERNET, ospf_instance)
    isis.bind(device, interface_map or {})
    macsec.bind(device, macsec_ports, platform, interface_map or {})
    lldp.bind(device, platform, _ETHERNET)
    lag.bind(device, groups, platform, interface_map or {})
    media.bind(device, controls, platform, interface_map or {})
    openconfig_static.bind_egresses(device, egresses, platform, interface_map or {})
    fdb.bind(device, entries, platform, interface_map or {})
    switched.prepare_target(device, platform)
    vrrp.bind(device, gateways, platform, interface_map or {}, _ETHERNET, vrrp_group)
    if spanning_tree is not None:
        stp.bind(spanning_tree, device, platform, interface_map or {}, _ETHERNET)
    return validate({ROOT: device})
