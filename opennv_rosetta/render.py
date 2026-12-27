"""Offline candidate renderers. No device connections or implicit configuration resets."""

from __future__ import annotations

import json
import re
from ipaddress import ip_interface, ip_network

from .macsec import lines as macsec_lines
from .model import KEYS, PLATFORMS, ROOT, ConfigError, validate
from .parsers import parse
from .switching import SWITCHES, trunk_commands


def _cli(os, system, interfaces, vlans, routing, wan):
    lines = []
    xr = os == "iosxr"
    legacy = os in {"ios", "iosxe", "iosxe_sdwan"}
    if os == "iosxe_sdwan":
        if wan or "hostname" in system:
            lines.append("system")
            if "hostname" in system:
                lines.append(f" host-name {system['hostname']}")
            for key in ("system-ip", "site-id", "organization-name"):
                if key in wan:
                    lines.append(f" {key} {wan[key]}")
            lines.append("!")
    elif "hostname" in system:
        lines.append(f"hostname {system['hostname']}")
    if features := system.get("nxos-feature"):
        if os != "nxos":
            raise ConfigError("Explicit feature activation requires NX-OS")
        lines.extend(f"feature {name}" for name in features)
    if servers := system.get("ntp-server"):
        if xr:
            lines.append("ntp")
        lines.extend((" server " if xr else "ntp server ") + n for n in servers)
        if xr:
            lines.append("!")
    for row in vlans:
        if os not in {"ios", "iosxe", "nxos", "eos"}:
            raise ConfigError("VLAN database unavailable on this target profile")
        lines.append(f"vlan {row['vlan-id']}")
        if "name" in row["config"]:
            lines.append(" name " + row["config"]["name"])
        lines.append("!")
    for row in interfaces:
        cfg = row["config"]
        lines.append("interface " + row["name"])
        if "description" in cfg:
            lines.append(" description " + cfg["description"])
        if "macsec" in cfg:
            lines.extend(macsec_lines(os, cfg["macsec"]))
        if "routed" in cfg:
            lines.append(" no switchport" if cfg["routed"] else " switchport")
        if "mode" in cfg:
            lines.append(" switchport mode " + cfg["mode"])
        if "access-vlan" in cfg:
            lines.append(f" switchport access vlan {cfg['access-vlan']}")
        if {"trunk-allowed", "native-vlan", "channel-group", "edge-port"}.intersection(
            cfg
        ) and os not in SWITCHES:
            raise ConfigError("No switchport mapping for this target")
        if "native-vlan" in cfg:
            lines.append(f" switchport trunk native vlan {cfg['native-vlan']}")
        if "trunk-allowed" in cfg:
            lines.extend(trunk_commands(cfg["trunk-allowed"]))
        if "edge-port" in cfg:
            if os == "eos" or not cfg["edge-port"]:
                raise ConfigError("Unsupported spanning tree edge setting")
            lines.append(
                " spanning-tree port type edge" if os == "nxos" else " spanning-tree portfast"
            )
        if group := cfg.get("channel-group"):
            lines.append(f" channel-group {group['id']} mode {group['mode']}")
        if "vrf" in cfg:
            vrf = {
                "ios": "ip vrf forwarding",
                "iosxe": "vrf forwarding",
                "iosxe_sdwan": "vrf forwarding",
                "nxos": "vrf member",
            }.get(os, "vrf")
            lines.append(f" {vrf} {cfg['vrf']}")
        if "mtu" in cfg:
            lines.append(f" mtu {cfg['mtu']}")
        seen = False
        for addr in cfg.get("address", []):
            iface = ip_interface(addr)
            if iface.version == 6:
                lines.append(f" ipv6 address {addr}")
            else:
                pair = f"{iface.ip} {iface.netmask}" if legacy or xr else addr
                command = "ipv4" if xr else "ip"
                lines.append(f" {command} address {pair}" + (" secondary" if seen else ""))
                seen = True
        if "enabled" in cfg:
            lines.append(" no shutdown" if cfg["enabled"] else " shutdown")
        lines.append("!")
    routes = routing.get("static-route", [])
    if xr and routes:
        lines.append("router static")
    for version in (4, 6):
        subset = [r for r in routes if ip_network(r["prefix"]).version == version]
        if xr and subset:
            lines.append(f" address-family ipv{version} unicast")
        for route in subset:
            prefix, hop = route["prefix"], route["next-hop"]
            if xr:
                lines.append(f"  {prefix} {hop}")
            elif version == 6:
                lines.append(f"ipv6 route {prefix} {hop}")
            elif legacy:
                net = ip_network(prefix)
                lines.append(f"ip route {net.network_address} {net.netmask} {hop}")
            else:
                lines.append(f"ip route {prefix} {hop}")
    if xr and routes:
        lines.append("!")
    if bgp := routing.get("bgp"):
        cfg = bgp["config"]
        lines.append(f"router bgp {cfg['local-as']}")
        if "router-id" in cfg:
            command = "bgp router-id" if legacy or xr else "router-id"
            lines.append(f" {command} {cfg['router-id']}")
        for peer in bgp.get("neighbor", []):
            name, asn = peer["address"], peer["config"]["remote-as"]
            if xr or os == "nxos":
                lines.extend([f" neighbor {name}", f"  remote-as {asn}"])
            else:
                lines.append(f" neighbor {name} remote-as {asn}")
        lines.append("!")
    return "".join(line + "\n" for line in lines)


def _vyos(system, interfaces, vlans, routing):
    if vlans:
        raise ConfigError("VyOS VLANs require explicit parent interface mapping")
    lines = []
    if "hostname" in system:
        lines.append(f"set system host-name {system['hostname']}")
    for server in system.get("ntp-server", []):
        lines.append(f"set service ntp server {server}")
    for row in interfaces:
        name = row["name"]
        if name != "lo" and not re.fullmatch("(eth|lan)[0-9]+", name):
            raise ConfigError("Unmapped VyOS interface name")
        kind = "loopback" if name == "lo" else "ethernet"
        base = f"set interfaces {kind} {name}"
        cfg = row["config"]
        if "description" in cfg:
            lines.append(f"{base} description '{cfg['description']}'")
        for key in ("vrf", "mtu"):
            if key in cfg:
                lines.append(f"{base} {key} {cfg[key]}")
        for addr in cfg.get("address", []):
            lines.append(f"{base} address {addr}")
        if cfg.get("enabled") is False:
            lines.append(base + " disable")
        if cfg.get("enabled") is True:
            raise ConfigError("Explicit VyOS enable requires a delete operation")
    for route in routing.get("static-route", []):
        kind = "route6" if ":" in route["prefix"] else "route"
        lines.append(f"set protocols static {kind} {route['prefix']} next-hop {route['next-hop']}")
    if bgp := routing.get("bgp"):
        cfg = bgp["config"]
        lines.append(f"set protocols bgp system-as {cfg['local-as']}")
        if "router-id" in cfg:
            lines.append("set protocols bgp parameters router-id " + cfg["router-id"])
        for peer in bgp.get("neighbor", []):
            lines.append(
                f"set protocols bgp neighbor {peer['address']} remote-as {peer['config']['remote-as']}"
            )
    return "".join(line + "\n" for line in lines)


def _sonic(system, interfaces, vlans, routing):
    result = {}
    if "hostname" in system:
        result["DEVICE_METADATA"] = {"localhost": {"hostname": system["hostname"]}}
    if "ntp-server" in system:
        result["NTP_SERVER"] = {n: {} for n in system["ntp-server"]}
    for row in interfaces:
        cfg = row["config"]
        name = row["name"]
        if not re.fullmatch("(Ethernet|Loopback)[0-9]+", name):
            raise ConfigError("Unmapped SONiC port")
        table = "LOOPBACK_INTERFACE" if name.startswith("Loopback") else "INTERFACE"
        port = {}
        if "macsec" in cfg:
            port["macsec"] = cfg["macsec"]["policy"]
        if "enabled" in cfg:
            port["admin_status"] = "up" if cfg["enabled"] else "down"
        for key in ("description", "mtu"):
            if key in cfg:
                port[key] = str(cfg[key])
        if port or (len(cfg) == 1 and table == "INTERFACE"):
            result.setdefault("PORT", {})[name] = port
        if "address" in cfg or "vrf" in cfg or table == "LOOPBACK_INTERFACE":
            entries = result.setdefault(table, {})
            entries[name] = {"vrf_name": cfg["vrf"]} if "vrf" in cfg else {}
            for addr in cfg.get("address", []):
                entries[f"{name}|{addr}"] = {}
    for row in vlans:
        vid = str(row["vlan-id"])
        vlan = {"vlanid": vid}
        if "name" in row["config"]:
            vlan["alias"] = row["config"]["name"]
        result.setdefault("VLAN", {})["Vlan" + vid] = vlan
    for route in routing.get("static-route", []):
        routes = result.setdefault("STATIC_ROUTE", {})
        if route["prefix"] in routes:
            raise ConfigError("Multipath SONiC routes are outside this profile")
        routes[route["prefix"]] = {"nexthop": route["next-hop"]}
    if bgp := routing.get("bgp"):
        cfg = bgp["config"]
        fields = {"local_asn": str(cfg["local-as"])}
        if "router-id" in cfg:
            fields["router_id"] = cfg["router-id"]
        result["BGP_GLOBALS"] = {"default": fields}
        for peer in bgp.get("neighbor", []):
            result.setdefault("BGP_NEIGHBOR", {})["default|" + peer["address"]] = {
                "asn": str(peer["config"]["remote-as"])
            }
    return json.dumps(result, indent=2, ensure_ascii=False) + "\n"


def normalized(data, field=None):
    if isinstance(data, dict):
        return {k: normalized(v, k) for k, v in data.items()}
    if field in KEYS:
        return {tuple(row[k] for k in KEYS[field]): normalized(row) for row in data}
    return data


def translate(platform, candidate):
    if platform not in PLATFORMS:
        raise ConfigError("Unknown platform")
    device = validate(candidate)[ROOT]
    args = (
        device.get("system", {}).get("config", {}),
        device.get("interfaces", {}).get("interface", []),
        device.get("vlans", {}).get("vlan", []),
        device.get("routing", {}),
    )
    if "sd-wan" in device and platform != "iosxe_sdwan":
        raise ConfigError("SD-WAN data requires the managed IOS XE target")
    if platform == "sonic":
        result = _sonic(*args)
    elif platform == "vyos":
        result = _vyos(*args)
    else:
        result = _cli(platform, *args, device.get("sd-wan", {}).get("config", {}))
    if normalized(parse(platform, result)) != normalized(candidate):
        raise ConfigError("Target cannot represent this candidate without information loss")
    return result
