"""Qualified, profile-bound NAT64 service pools and NAT66 prefix translation."""

import ipaddress
import re

from .model import ConfigError, ip
from .sdwan import is_service_vpn

PROFILE = "iosxe_sdwan"
KEY = "iosxe-sdwan-nat"
IFKEY = "iosxe-sdwan-nat-interface"


# Manager accepts pool numbers 1 through 32. CLI examples also show `pool10`
# and a synthetic `1-4` spelling. In this subset, `n-vpn` names a pool number
# for one service VPN and is not expanded as a pool-number range.
POOL_NUMBER = r"(?:[1-9]|[12][0-9]|3[0-2])"
POOL = rf"(?:{POOL_NUMBER}|pool{POOL_NUMBER}|{POOL_NUMBER}-[1-9][0-9]{{0,4}})"
ACL = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}"
PORT = r"(?:GigabitEthernet|TenGigabitEthernet|TwentyFiveGigE|FortyGigabitEthernet|HundredGigE)[0-9]+(?:/[0-9]+){0,3}"


def _add(state, kind, row):
    state.setdefault("profile", PROFILE)
    state.setdefault(kind, []).append(row)


def _validate_pool_id(value, vrf=None):
    if not isinstance(value, str) or not re.fullmatch(POOL, value):
        raise ConfigError("Invalid NAT64 pool identifier")
    if "-" not in value:
        return
    _, pool_vrf = value.split("-", 1)
    if not is_service_vpn(pool_vrf) or (vrf is not None and pool_vrf != vrf):
        raise ConfigError("Qualified NAT64 pool identifier must match a service VPN")


def global_command(profile, line, state):
    if profile != PROFILE:
        return False
    m = re.fullmatch(rf"nat64 v4 pool ({POOL}) ([0-9.]+) ([0-9.]+)", line)
    if m:
        first, last = ip(m[2], family=4), ip(m[3], family=4)
        if int(ipaddress.IPv4Address(first)) > int(ipaddress.IPv4Address(last)):
            raise ConfigError("NAT64 pool range is reversed")
        _add(state, "nat64-pool", {"number": m[1], "first": first, "last": last})
        return True
    m = re.fullmatch(rf"nat64 v6v4 list ({ACL}) pool ({POOL}) vrf ([0-9]+) overload", line)
    if m:
        _add(state, "nat64-mapping", {"list": m[1], "pool": m[2], "vrf": m[3], "overload": True})
        return True
    m = re.fullmatch(
        r"nat66 prefix inside ([0-9A-Fa-f:]+/[0-9]+) outside ([0-9A-Fa-f:]+/[0-9]+) vrf ([A-Za-z0-9_.+-]{1,64})",
        line,
    )
    if m:
        inside, outside = ip(m[1], "network", 6), ip(m[2], "network", 6)
        if ipaddress.ip_network(inside).prefixlen != ipaddress.ip_network(outside).prefixlen:
            raise ConfigError("NAT66 prefix lengths must match")
        _add(state, "nat66-prefix", {"inside": inside, "outside": outside, "vrf": m[3]})
        return True
    m = re.fullmatch(r"nat66 route vrf ([A-Za-z0-9_.+-]{1,64}) ([0-9A-Fa-f:]+/[0-9]+) global", line)
    if m:
        _add(state, "nat66-route", {"vrf": m[1], "prefix": ip(m[2], "network", 6)})
        return True
    return False


def interface_command(profile, line, cfg):
    if profile != PROFILE or line not in {"nat64 enable", "nat66 outside"}:
        return False
    field = "enabled" if line == "nat64 enable" else "outside"
    if IFKEY in cfg and cfg[IFKEY].get(field):
        raise ConfigError("Repeated managed NAT interface setting")
    cfg.setdefault(IFKEY, {"profile": PROFILE})[field] = True
    return True


def validate(state):
    """Validate native invariants after YANG checks shape, keys and leafrefs."""
    pools = state.get("nat64-pool", [])
    if len(pools) > 31:
        raise ConfigError("Too many managed NAT64 pools")
    numbers = set()
    for row in pools:
        _validate_pool_id(row["number"])
        number = row["number"].removeprefix("pool").partition("-")[0]
        if number in numbers:
            raise ConfigError("Ambiguous or repeated Manager pool number")
        numbers.add(number)
        first, last = (ipaddress.IPv4Address(ip(row[key], family=4)) for key in ("first", "last"))
        if first > last:
            raise ConfigError("NAT64 pool range is reversed")
    for kind in ("nat64-mapping", "nat66-prefix", "nat66-route"):
        for row in state.get(kind, []):
            if not is_service_vpn(row["vrf"]):
                raise ConfigError("Managed NAT requires a service VPN")
    assigned_vpns = {}
    for row in state.get("nat64-mapping", []):
        if assigned_vpns.setdefault(row["pool"], row["vrf"]) != row["vrf"]:
            raise ConfigError("Manager NAT64 pool names must be unique across service VPNs")
        if not re.fullmatch(ACL, row["list"]) or row.get("overload") is not True:
            raise ConfigError("Invalid NAT64 list or overload setting")
        _validate_pool_id(row["pool"], row["vrf"])
    for row in state.get("nat66-prefix", []):
        inside, outside = (
            ipaddress.ip_network(ip(row[key], "network", 6)) for key in ("inside", "outside")
        )
        if inside.prefixlen != outside.prefixlen or inside == outside:
            raise ConfigError("NAT66 requires distinct IPv6 networks of the same prefix length")
        if str(inside) != row["inside"] or str(outside) != row["outside"]:
            raise ConfigError("Noncanonical NAT66 mapping")
    for row in state.get("nat66-route", []):
        if ip(row["prefix"], "network", 6) != row["prefix"]:
            raise ConfigError("Noncanonical NAT66 route")


def global_lines(state):
    if not state:
        return []
    lines = []
    for row in state.get("nat64-pool", []):
        lines.append(f"nat64 v4 pool {row['number']} {row['first']} {row['last']}")
    for row in state.get("nat64-mapping", []):
        lines.append(f"nat64 v6v4 list {row['list']} pool {row['pool']} vrf {row['vrf']} overload")
    for row in state.get("nat66-prefix", []):
        lines.append(
            f"nat66 prefix inside {row['inside']} outside {row['outside']} vrf {row['vrf']}"
        )
    for row in state.get("nat66-route", []):
        lines.append(f"nat66 route vrf {row['vrf']} {row['prefix']} global")
    return lines


def interface_lines(cfg):
    settings = cfg.get(IFKEY, {})
    return ([" nat64 enable"] if settings.get("enabled") else []) + (
        [" nat66 outside"] if settings.get("outside") else []
    )


def require_profile(platform, device):
    if KEY in device and platform != PROFILE:
        raise ConfigError("Managed IOS XE NAT requires the original SD-WAN profile")
    interfaces = device.get("interfaces", {}).get("interface", [])
    if platform != PROFILE and any(IFKEY in row["config"] for row in interfaces):
        raise ConfigError("Managed IOS XE NAT interface settings require the original profile")


def validate_interfaces(interfaces):
    for row in interfaces:
        cfg = row["config"]
        if IFKEY not in cfg:
            continue
        settings = cfg[IFKEY]
        if settings.get("outside"):
            if "vrf" in cfg or not re.fullmatch(PORT, row["name"]):
                raise ConfigError("NAT66 outside requires a global physical Ethernet interface")
        if settings.get("enabled"):
            if not is_service_vpn(cfg.get("vrf")) or not re.fullmatch(
                PORT + r"(?:\.[0-9]+)?", row["name"]
            ):
                raise ConfigError("Managed NAT64 enable requires an Ethernet service VPN interface")
