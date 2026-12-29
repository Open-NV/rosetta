"""Network-instance declarations and explicitly scoped static route syntax."""

from __future__ import annotations

import re
from ipaddress import ip_network

from . import vpn
from .management import ROUTING_FLAGS
from .model import ConfigError, ip

HEADERS = {
    "ios": "ip vrf",
    "iosxe": "vrf definition",
    "iosxe_sdwan": "vrf definition",
    "nxos": "vrf context",
    "iosxr": "vrf",
    "eos": "vrf instance",
}


def declaration(platform, command):
    head = HEADERS[platform] + " "
    if command.startswith(head) and re.fullmatch(r"\S+", command[len(head) :]):
        return command[len(head) :]
    return None


def validate_rd(rd):
    # RFC 4364 section 4.2 allows a two-byte AS with a four-byte assigned
    # number, or an IPv4 address/four-byte AS with a two-byte assigned number.
    owner, sep, local = rd.partition(":")
    if not sep or not re.fullmatch(r"0|[1-9][0-9]{0,9}", local):
        raise ConfigError("Invalid route distinguisher")
    if "." in owner:
        ip(owner, family=4)
        limit = 65535
    elif re.fullmatch(r"[1-9][0-9]{0,9}", owner) and int(owner) <= 4294967295:
        limit = 4294967295 if int(owner) <= 65535 else 65535
    else:
        raise ConfigError("Invalid route distinguisher administrator")
    if int(local) > limit:
        raise ConfigError("Route distinguisher value exceeds encoding width")


def instances(platform, rows):
    lines = []
    for row in rows:
        cfg = row["config"]
        name = row["name"]
        if cfg.get("iosxe-sdwan-vrf"):
            if platform != "iosxe_sdwan":
                raise ConfigError("Managed IOS XE SD-WAN VRF cannot render in another profile")
        elif platform == "iosxe_sdwan" and "route-distinguisher" in cfg:
            raise ConfigError("IOS XE SD-WAN VRF requires managed profile identity")
        if platform == "vyos":
            if set(cfg) != {"name", "table"}:
                raise ConfigError("VyOS requires a unique routing table ID for the VRF")
            lines.append(f"set vrf name {name} table {cfg['table']}")
        elif platform in HEADERS:
            lines.append(f"{HEADERS[platform]} {name}")
            if "route-distinguisher" in cfg:
                if platform not in {"ios", "iosxe", "iosxe_sdwan", "nxos"}:
                    raise ConfigError("No route distinguisher mapping in this context")
                lines.append(" rd " + cfg["route-distinguisher"])
            if "ios-mdt-default" in cfg:
                if platform != "ios":
                    raise ConfigError("Default MDT requires classic IOS VRF syntax")
                lines.append(" mdt default " + cfg["ios-mdt-default"])
            if "vpn-targets" in cfg:
                vpn.require(cfg["vpn-targets"]["profile"] == platform)
            if platform == "ios":
                lines.extend(vpn.lines(platform, cfg, "vrf"))
            for af in cfg.get("address-family", []):
                if platform in {"nxos", "iosxr"} and "vpn-targets" in cfg:
                    lines.append(f" address-family {af} unicast")
                    lines.extend(vpn.lines(platform, cfg, af))
                elif platform in {"iosxe", "iosxe_sdwan"}:
                    lines.append(" address-family " + af)
                    lines.extend(vpn.lines(platform, cfg, af))
                    lines.append(" exit-address-family")
                else:
                    raise ConfigError("Explicit VRF address family requires a supported target")
            lines.append("!")
            for command, field in ROUTING_FLAGS.items():
                if field in cfg:
                    lines.append(("" if cfg[field] else "no ") + f"{command} vrf {name}")
        else:
            raise ConfigError("No VRF declaration mapping for this target")
    return lines


def render_vrf_routes(platform, rows):
    if rows and platform not in {"ios", "iosxe", "iosxe_sdwan", "nxos"}:
        raise ConfigError("No VRF route mapping in this profile")
    lines = []
    if platform == "nxos" and rows:
        if any(
            row.get("profile") != "nxos"
            or row["vrf"] != "management"
            or ip_network(row["prefix"]).version != 4
            for row in rows
        ):
            raise ConfigError("NX-OS scoped routes are limited to IPv4 management VRF")
        lines.append("vrf context management")
        lines.extend(f" ip route {row['prefix']} {row['next-hop']}" for row in rows)
        return lines
    for row in rows:
        if row.get("profile") == "nxos":
            raise ConfigError("NX-OS management VRF routes require an NX-OS target")
        vrf = row["vrf"]
        network = ip_network(row["prefix"])
        hop = row["next-hop"]
        if "track" in row or row.get("profile") in {"ios", "iosxe"}:
            if platform != row.get("profile") or network.version != 4 or "tracker" in row:
                raise ConfigError("Numeric VRF route options require the original profile")
            command = f"ip route vrf {vrf} {network.network_address} {network.netmask} {hop}"
            if "distance" in row:
                command += f" {row['distance']}"
            if "track" in row:
                command += f" track {row['track']}"
            lines.append(command)
        elif "tracker" in row:
            if platform != "iosxe_sdwan" or row.get("profile") != "iosxe_sdwan":
                raise ConfigError("Tracked static routes require the managed IOS XE SD-WAN profile")
            if network.version != 4 or hop == "Null0":
                raise ConfigError("Managed tracked static routes require IPv4 next hops")
            lines.append(
                f"ip route vrf {vrf} {network.network_address} {network.netmask} {hop} "
                f"{row['distance']} track name {row['tracker']}"
            )
        elif platform == "iosxe_sdwan" and row.get("profile") == "iosxe_sdwan":
            raise ConfigError("Managed IOS XE SD-WAN route profile requires a tracker")
        elif network.version == 4:
            lines.append(f"ip route vrf {vrf} {network.network_address} {network.netmask} {hop}")
        else:
            lines.append(f"ipv6 route vrf {vrf} {network} {hop}")
    return lines
