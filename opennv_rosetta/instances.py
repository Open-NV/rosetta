"""Network-instance declarations and explicitly scoped static route syntax."""

from __future__ import annotations

import re
from ipaddress import ip_network

from . import nexus_mgmt_vrf, vpn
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
    heads = ("ip vrf", "vrf definition") if platform == "ios" else (HEADERS[platform],)
    for header in heads:
        head = header + " "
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


def _plain_route(row):
    if row.keys() != {"vrf", "prefix", "next-hop"} or row["next-hop"] in {
        "Null0",
        "blackhole",
        "reject",
    }:
        raise ConfigError("Expected a named VRF route with only an IP next hop")
    command = "ip" if ip_network(row["prefix"]).version == 4 else "ipv6"
    return command, f"{row['prefix']} {row['next-hop']}"


def instances(platform, rows, scoped_routes=()):
    lines = []
    by_name = {}
    if platform == "nxos":
        declared = {row["name"] for row in rows}
        for route in scoped_routes:
            name = route["vrf"]
            if route.get("profile") == "nxos":
                if (
                    name != "management"
                    or ip_network(route["prefix"]).version != 4
                    or route.keys() != {"profile", "vrf", "prefix", "next-hop"}
                ):
                    raise ConfigError("Expected an NX-OS IPv4 management route")
                command, path = "ip", f"{route['prefix']} {route['next-hop']}"
            else:
                if name not in declared or name in {"management", "default"}:
                    raise ConfigError("NX-OS requires an explicit non-management VRF declaration")
                command, path = _plain_route(route)
            by_name.setdefault(name, []).append(f" {command} route {path}")
    for row in rows:
        cfg = row["config"]
        name = row["name"]
        if cfg.get("ios-vrf-definition") and platform != "ios":
            raise ConfigError("Modern classic IOS VRF syntax cannot render in another profile")
        if "nxos-dns" in cfg and platform != "nxos":
            raise ConfigError("Per-VRF resolver settings require NX-OS")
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
            header = HEADERS[platform]
            if platform == "ios" and cfg.get("ios-vrf-definition"):
                header = "vrf definition"
            lines.append(f"{header} {name}")
            lines.extend(by_name.pop(name, ()))
            if "nxos-dns" in cfg:
                lines.extend(" " + cmd for cmd in nexus_mgmt_vrf.client_lines(cfg["nxos-dns"]))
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
                elif platform in {"iosxe", "iosxe_sdwan"} or cfg.get("ios-vrf-definition"):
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
    if "management" in by_name:
        # NX-OS has a built-in management VRF even without a declaration.
        lines.extend(["vrf context management", *by_name["management"]])
    return lines


def xr_static_routes(global_routes, rows):
    """Keep one router block and one address family per table."""
    if not rows and not global_routes:
        return []
    tables = {None: global_routes}
    for row in rows:
        _plain_route(row)
        tables.setdefault(row["vrf"], []).append(row)
    lines = ["router static"]
    for name, paths in tables.items():
        indent = " "
        if name is not None:
            lines.append(f" vrf {name}")
            indent += " "
        for family in (4, 6):
            subset = [r for r in paths if ip_network(r["prefix"]).version == family]
            if subset:
                lines.append(f"{indent}address-family ipv{family} unicast")
                lines.extend(f"{indent} {r['prefix']} {r['next-hop']}" for r in subset)
    return [*lines, "!"]


_IPV4 = r"[0-9]+(?:\.[0-9]+){3}"
_IOS_ROUTE = re.compile(
    rf"ip route (?:vrf (?P<vrf>\S+) )?(?P<network>{_IPV4}) (?P<mask>{_IPV4}) "
    rf"(?:(?P<port>[A-Za-z-]+ ?[0-9./]+) )?(?P<gateway>{_IPV4})"
    r"(?P<shared> global)?(?: (?P<distance>[0-9]{1,10}))?(?: name (?P<name>\S+))?"
    r"(?: track (?P<track>[0-9]{1,10}))?(?: tag (?P<tag>[0-9]{1,10}))?"
)


def ios_ipv4_route(platform, line):
    """Parse global and VRF IPv4 paths with the same option order."""
    if not (m := _IOS_ROUTE.fullmatch(line)):
        return None
    row = {}
    if m["shared"]:
        if not m["vrf"]:
            raise ConfigError("Global lookup requires a VRF route")
        row["global"] = True
    if m["port"]:
        row["exit-interface"] = m["port"].replace(" ", "")
    if m["name"]:
        row["route-name"] = m["name"]
    for key in ("distance", "track", "tag"):
        if m[key] is not None:
            row[key] = int(m[key])
    if row:
        row["profile"] = platform
    if m["vrf"]:
        row["vrf"] = m["vrf"]
    row["prefix"] = ip(f"{m['network']}/{m['mask']}", "network", 4)
    row["next-hop"] = ip(m["gateway"], family=4)
    return row


def ipv4_route_command(row):
    network = ip_network(row["prefix"])
    prefix = "ip route"
    if "vrf" in row:
        prefix += " vrf " + row["vrf"]
    path = f"{prefix} {network.network_address} {network.netmask}"
    if "exit-interface" in row:
        path += " " + row["exit-interface"]
    path += " " + row["next-hop"]
    if row.get("global"):
        path += " global"
    for key, keyword in (
        ("distance", ""),
        ("route-name", "name "),
        ("track", "track "),
        ("tag", "tag "),
    ):
        if key in row:
            path += f" {keyword}{row[key]}"
    return path


def render_vrf_routes(platform, rows):
    if platform == "nxos":
        return []  # These commands appear inside their VRF declarations.
    if rows and platform not in {"ios", "iosxe", "iosxe_sdwan", "eos"}:
        raise ConfigError("No VRF route mapping in this profile")
    lines = []
    if platform == "eos":
        for row in rows:
            command, path = _plain_route(row)
            lines.append(f"{command} route vrf {row['vrf']} {path}")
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
            lines.append(ipv4_route_command(row))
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
