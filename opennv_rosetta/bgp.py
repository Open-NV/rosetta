"""Unicast BGP address-family syntax for selected default routing contexts."""

import re
from ipaddress import ip_network

from .model import ConfigError, ip

IOS = {"ios", "iosxe", "iosxe_sdwan"}
PEER_ACTIVATION = IOS | {"eos"}


def family_header(platform, command):
    match = re.fullmatch(r"address-family ipv([46])( unicast)?", command)
    if not match or (platform in {"nxos", "iosxr"} and not match[2]):
        return None
    if platform == "eos" and match[2]:
        return None
    return f"ipv{match[1]}-unicast"


def network_prefix(platform, command, version):
    if version == 4 and platform in IOS:
        match = re.fullmatch(r"network (\S+) mask (\d+\.\d+\.\d+\.\d+)", command)
        if match:
            return ip(f"{match[1]}/{match[2]}", "network", 4)
    elif match := re.fullmatch(r"network (\S+/[0-9]+)", command):
        return ip(match[1], "network", version)
    return None


def network_line(platform, prefix):
    address = ip_network(prefix)
    if platform in IOS and address.version == 4:
        return f"network {address.network_address} mask {address.netmask}"
    return f"network {prefix}"


def render_families(platform, bgp):
    lines = []
    for af in bgp.get("afi-safi", []):
        name = af["name"]
        if platform == "vyos":
            for prefix in af.get("network", []):
                lines.append(f"set protocols bgp address-family {name} network {prefix}")
            continue
        family = name.split("-")[0]
        suffix = " unicast" if platform in {"nxos", "iosxr"} else ""
        lines.append(f" address-family {family}{suffix}")
        for prefix in af.get("network", []):
            lines.append("  " + network_line(platform, prefix))
        for peer in af.get("peer", []):
            if platform not in PEER_ACTIVATION:
                raise ConfigError("No peer activation mapping in this address family")
            neighbor = f"  neighbor {peer['address']}"
            cfg = peer["config"]
            if cfg.get("activate"):
                lines.append(neighbor + " activate")
            for direction in ("in", "out"):
                if route_map := cfg.get("route-map-" + direction):
                    lines.append(f"{neighbor} route-map {route_map} {direction}")
        if platform in IOS:
            lines.append(" exit-address-family")
    return lines


def validate_bgp(bgp):
    neighbors = {r["address"] for r in bgp.get("neighbor", [])}
    for prefix in bgp.get("config", {}).get("network", []):
        if ip(prefix, "network", 4) != prefix:
            raise ConfigError("Implicit BGP networks must be canonical IPv4 prefixes")
    for family in bgp.get("afi-safi", []):
        version = 4 if family["name"] == "ipv4-unicast" else 6
        for prefix in family.get("network", []):
            if ip(prefix, "network", version) != prefix:
                raise ConfigError("Invalid BGP address-family prefix")
        for peer in family.get("peer", []):
            if peer["address"] not in neighbors or not peer.get("config"):
                raise ConfigError("Address-family peer has no matching neighbor or settings")
