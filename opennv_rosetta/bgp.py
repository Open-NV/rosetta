"""Unicast BGP address-family syntax for default and selected VRF routing contexts."""

import re
from ipaddress import ip_network

from .model import ConfigError, ip

IOS = {"ios", "iosxe", "iosxe_sdwan"}
PEER_ACTIVATION = IOS | {"eos"}
VRF_AFI_PROFILES = {"ios", "iosxe", "iosxe_sdwan"}


def family_header(platform, command):
    match = re.fullmatch(r"address-family ipv([46])( unicast)?", command)
    if not match or (platform in {"nxos", "iosxr"} and not match[2]):
        return None
    if platform == "eos" and match[2]:
        return None
    return f"ipv{match[1]}-unicast"


def vrf_family_header(platform, command):
    if platform not in VRF_AFI_PROFILES:
        return None
    match = re.fullmatch(r"address-family ipv([46])( unicast)? vrf (\S+)", command)
    if not match:
        return None
    return f"ipv{match[1]}-unicast", match[3]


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
        if af.get("profile") and af["profile"] != platform:
            raise ConfigError("BGP address family is bound to another native profile")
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
        if af.get("redistribute-omp"):
            command = "  redistribute omp"
            if route_map := af.get("redistribute-omp-route-map"):
                command += " route-map " + route_map
            lines.append(command)
        if platform in IOS:
            lines.append(" exit-address-family")
    return lines


def render_vrf_families(platform, bgp):
    lines = []
    for row in bgp.get("vrf-afi-safi", []):
        if row["profile"] != platform:
            raise ConfigError("VRF BGP address family is bound to another native profile")
        family = row["name"].split("-")[0]
        suffix = " unicast" if platform == "iosxe_sdwan" else ""
        lines.append(f" address-family {family}{suffix} vrf {row['vrf']}")
        for prefix in row.get("network", []):
            lines.append("  " + network_line(platform, prefix))
        for peer in row.get("neighbor", []):
            lead = f"  neighbor {peer['address']} "
            cfg = peer["config"]
            lines.append(lead + f"remote-as {cfg['remote-as']}")
            for switch in ("activate", "next-hop-self"):
                if cfg.get(switch):
                    lines.append(lead + switch)
            if cfg.get("send-community"):
                lines.append(lead + "send-community " + cfg["send-community"])
            for direction in ("in", "out"):
                if route_map := cfg.get("route-map-" + direction):
                    lines.append(lead + f"route-map {route_map} {direction}")
        if row.get("redistribute-omp"):
            command = "  redistribute omp"
            if route_map := row.get("redistribute-omp-route-map"):
                command += " route-map " + route_map
            lines.append(command)
        if platform in IOS:
            lines.append(" exit-address-family")
    return lines


def validate_bgp(bgp):
    neighbors = {r["address"] for r in bgp.get("neighbor", [])}
    for prefix in bgp.get("config", {}).get("network", []):
        if ip(prefix, "network", 4) != prefix:
            raise ConfigError("Implicit BGP networks must be canonical IPv4 prefixes")
    for family in bgp.get("afi-safi", []):
        if family.get("redistribute-omp") or family.get("redistribute-omp-route-map"):
            if family.get("profile") != "iosxe_sdwan" or family["name"] != "ipv4-unicast":
                raise ConfigError("OMP redistribution is supported only in cEdge IPv4 BGP")
            if family.get("redistribute-omp-route-map") and not family.get("redistribute-omp"):
                raise ConfigError("OMP route-map requires OMP redistribution")
        version = 4 if family["name"] == "ipv4-unicast" else 6
        for prefix in family.get("network", []):
            if ip(prefix, "network", version) != prefix:
                raise ConfigError("Invalid BGP address-family prefix")
        for peer in family.get("peer", []):
            if peer["address"] not in neighbors or not peer.get("config"):
                raise ConfigError("Address-family peer has no matching neighbor or settings")
    for family in bgp.get("vrf-afi-safi", []):
        if family["profile"] not in VRF_AFI_PROFILES:
            raise ConfigError("VRF BGP address family requires an IOS XE or IOS profile")
        if family["profile"] == "iosxe_sdwan":
            from .sdwan import is_service_vpn

            if not is_service_vpn(family["vrf"]):
                raise ConfigError("cEdge BGP VRF must identify a service VPN")
        if family.get("redistribute-omp") or family.get("redistribute-omp-route-map"):
            if family["profile"] != "iosxe_sdwan" or family["name"] != "ipv4-unicast":
                raise ConfigError("OMP redistribution is supported only in cEdge IPv4 VRF BGP")
            if family.get("redistribute-omp-route-map") and not family.get("redistribute-omp"):
                raise ConfigError("OMP route-map requires OMP redistribution")
        version = 4 if family["name"] == "ipv4-unicast" else 6
        for prefix in family.get("network", []):
            if ip(prefix, "network", version) != prefix:
                raise ConfigError("Invalid VRF BGP address-family prefix")
        for peer in family.get("neighbor", []):
            cfg = peer.get("config", {})
            if not cfg.get("remote-as") or any(
                cfg.get(k) is False for k in ("activate", "next-hop-self")
            ):
                raise ConfigError(
                    "A VRF neighbor requires its own remote AS and supported switches"
                )
            if ip(peer["address"]) != peer["address"]:
                raise ConfigError("Invalid VRF BGP neighbor address")
