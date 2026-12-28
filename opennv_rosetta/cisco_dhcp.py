"""Profile-bound DHCPv4 server configuration for Cisco IOS, XE and XR."""

from __future__ import annotations

import ipaddress
import re

from .dhcp_intervals import has_overlap
from .model import ConfigError
from .native import Statement
from .sdwan import is_service_vpn

PROFILES = {"ios", "iosxe", "iosxe_sdwan", "iosxr"}
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,62}\Z")


def _ip(value):
    try:
        parsed = ipaddress.ip_address(value)
    except (ValueError, TypeError):
        raise ConfigError("Invalid DHCPv4 address") from None
    if parsed.version != 4 or str(parsed) != value:
        raise ConfigError("Expected canonical IPv4 address")
    return value


def _network(value):
    try:
        parsed = ipaddress.ip_network(value, strict=True)
    except (ValueError, TypeError):
        raise ConfigError("Invalid DHCPv4 pool network") from None
    if parsed.version != 4 or str(parsed) != value:
        raise ConfigError("Expected canonical IPv4 network")
    return value


def _mask_network(address, mask):
    try:
        parsed = ipaddress.ip_network(f"{address}/{mask}", strict=True)
    except ConfigError:
        raise ConfigError("Invalid DHCPv4 pool network or mask") from None
    except (ValueError, TypeError):
        raise ConfigError("Invalid DHCPv4 pool network or mask") from None
    if parsed.version != 4:
        raise ConfigError("Expected IPv4 DHCP pool network")
    if "." in mask and str(parsed.netmask) != mask:
        raise ConfigError("Expected canonical DHCPv4 subnet mask")
    return str(parsed)


def _add_subnet(index, pool):
    network = ipaddress.ip_network(_network(pool.get("network")))
    scope = pool.get("vrf", "default")
    if not isinstance(scope, str) or network.prefixlen > 30:
        raise ConfigError("Expected an IPv4 host subnet and a routing context")
    index.setdefault(scope, []).append(
        (int(network.network_address), int(network.broadcast_address))
    )
    return network


def _check_subnet_overlaps(index):
    if any(has_overlap(intervals) for intervals in index.values()):
        raise ConfigError("Overlapping DHCP pools in a routing context")


def _pool_lease(profile, value):
    if value == "infinite" and profile in {"ios", "iosxe"}:
        return value
    match = isinstance(value, str) and re.fullmatch(
        r"(0|[1-9][0-9]{0,3})(?: (0|[1-9][0-9]?)(?: (0|[1-9][0-9]?))?)?", value
    )
    if not match:
        raise ConfigError("Invalid DHCP lease")
    days, hours, minutes = (int(part or "0") for part in match.groups())
    if days > 3650 or hours > 23 or minutes > 59 or not any((days, hours, minutes)):
        raise ConfigError("DHCP lease is outside supported bounds")
    return value


def _routers(network, addresses):
    for address in addresses:
        if (
            not network.network_address
            < ipaddress.IPv4Address(_ip(address))
            < network.broadcast_address
        ):
            raise ConfigError("DHCP router must be a host on the client subnet")


def _name(value):
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        raise ConfigError("Invalid DHCP profile or pool name")
    return value


def _append_once(items, value, label):
    if value in items:
        raise ConfigError(f"Duplicate DHCP {label}")
    items.append(value)


class Projection:
    """Consume a deliberately small, lossless DHCP server CLI subset."""

    def __init__(self, platform):
        if platform not in PROFILES:
            raise ConfigError("Unsupported Cisco DHCP profile")
        self.profile = platform
        self.config = {"profile": platform}
        self.relay_only = False
        self._declared_pools = set()
        self._pools_by_name = {}
        self._xr_profiles_by_name = {}
        self._xr_daps_by_key = {}
        self._xr_daps_names = set()

    def _pool(self, name):
        if name in self._pools_by_name:
            return self._pools_by_name[name]
        rows = self.config.setdefault("pool", [])
        row = {"name": name}
        rows.append(row)
        self._pools_by_name[name] = row
        return row

    def _assign(self, row, key, value):
        if key in row:
            raise ConfigError("Duplicate or conflicting DHCP pool setting")
        row[key] = value

    def consume(self, statement: Statement) -> bool:
        if not isinstance(statement, Statement):
            return False
        line, parents, p = statement.command, statement.parents, self.profile
        if p in {"ios", "iosxe", "iosxe_sdwan"}:
            if not parents and (
                m := re.fullmatch(
                    r"ip dhcp excluded-address (?:(?:vrf (\S+) )?)(\S+)(?: (\S+))?", line
                )
            ):
                vrf, raw_start, raw_end = m[1], m[2], m[3]
                if vrf and p != "iosxe":
                    raise ConfigError("VRF-qualified DHCP exclusions are IOS XE-only")
                if vrf:
                    _name(vrf)
                start = _ip(raw_start)
                end = _ip(raw_end or raw_start)
                if int(ipaddress.ip_address(start)) > int(ipaddress.ip_address(end)):
                    raise ConfigError("DHCP excluded range is reversed")
                key = "vrf-excluded-address" if vrf else "excluded-address"
                rows = self.config.setdefault(key, [])
                row = {"start": start, "end": end}
                if vrf:
                    row["vrf"] = vrf
                _append_once(rows, row, "excluded range")
                return True
            if not parents and (m := re.fullmatch(r"ip dhcp pool (\S+)", line)):
                _name(m[1])
                if m[1] in self._declared_pools:
                    raise ConfigError("Duplicate DHCP pool declaration")
                self._declared_pools.add(m[1])
                self._pool(m[1])
                return True
            if len(parents) == 1 and (m := re.fullmatch(r"ip dhcp pool (\S+)", parents[0])):
                row = self._pool(_name(m[1]))
                if m[1] not in self._declared_pools:
                    raise ConfigError("DHCP pool child has no declared parent")
                if line.startswith("network "):
                    match = re.fullmatch(r"network ([0-9.]+) ([0-9.]+)", line)
                    prefix = re.fullmatch(r"network ([0-9.]+)/([0-9]{1,2})", line)
                    if match:
                        network = _mask_network(match[1], match[2])
                    elif prefix:
                        network = _network(f"{prefix[1]}/{prefix[2]}")
                    else:
                        raise ConfigError("Unsupported DHCP network spelling")
                    self._assign(row, "network", network)
                    return True
                if p == "iosxe_sdwan" and (m := re.fullmatch(r"vrf ([0-9]+)", line)):
                    if not is_service_vpn(m[1]):
                        raise ConfigError("DHCP pool VRF must be a service VPN")
                    self._assign(row, "vrf", m[1])
                    return True
                if p in {"ios", "iosxe"} and (m := re.fullmatch(r"vrf (\S+)", line)):
                    self._assign(row, "vrf", _name(m[1]))
                    return True
                if p == "iosxe_sdwan" and (m := re.fullmatch(r"redundancy ([1-9])", line)):
                    number = int(m[1])
                    if number > 2:
                        raise ConfigError("DHCP redundancy group is outside the supported range")
                    self._assign(row, "redundancy", str(number))
                    return True
                if m := re.fullmatch(r"default-router ((?:[0-9.]+)(?: [0-9.]+){0,7})", line):
                    values = row.setdefault("default-router", [])
                    for address in m[1].split():
                        _append_once(values, _ip(address), "default router")
                    return True
                if m := re.fullmatch(r"dns-server ((?:[0-9.]+)(?: [0-9.]+){0,7})", line):
                    values = row.setdefault("dns-server", [])
                    for address in m[1].split():
                        _append_once(values, _ip(address), "DNS server")
                    return True
                if p in {"ios", "iosxe", "iosxe_sdwan"} and (
                    m := re.fullmatch(r"option 150 ip ((?:[0-9.]+)(?: [0-9.]+){0,7})", line)
                ):
                    values = row.setdefault("option-150", [])
                    for address in m[1].split():
                        _append_once(values, _ip(address), "option 150 address")
                    return True
                if line.startswith("lease "):
                    self._assign(row, "lease", _pool_lease(p, line[6:]))
                    return True
                if line.startswith(
                    (
                        "network ",
                        "vrf ",
                        "redundancy ",
                        "default-router ",
                        "dns-server ",
                        "lease ",
                        "option ",
                    )
                ):
                    raise ConfigError("Malformed or unsupported DHCP pool command")
                raise ConfigError("Unsupported command in DHCP pool scope")
        if p == "iosxr":
            if not parents and line == "dhcp ipv4":
                if self.config.get("enabled"):
                    raise ConfigError("Duplicate IOS XR DHCPv4 context")
                self.config["enabled"] = True
                return True
            # IOS XR uses one `dhcp ipv4` root for server and relay profiles.
            # Leave relay branches to the dedicated relay projection.
            if parents == ("dhcp ipv4",) and re.fullmatch(r"profile \S+ relay", line):
                self.relay_only = True
                return False
            if (
                len(parents) == 2
                and parents[0] == "dhcp ipv4"
                and re.fullmatch(r"profile \S+ relay", parents[1])
            ):
                self.relay_only = True
                return False
            if parents == ("dhcp ipv4",) and (m := re.fullmatch(r"profile (\S+) server", line)):
                name = _name(m[1])
                rows = self.config.setdefault("server-profile", [])
                if name in self._xr_profiles_by_name:
                    raise ConfigError("Duplicate DHCP server profile")
                row = {"name": name, "pool": []}
                rows.append(row)
                self._xr_profiles_by_name[name] = row
                return True
            if (
                parents
                and parents[0] == "dhcp ipv4"
                and len(parents) == 2
                and (m := re.fullmatch(r"profile (\S+) server", parents[1]))
            ):
                row = self._xr_profile(_name(m[1]))
                if m2 := re.fullmatch(r"pool (\S+)", line):
                    _append_once(row["pool"], _name(m2[1]), "pool reference")
                    return True
                if m2 := re.fullmatch(r"dns-server ((?:[0-9.]+)(?: [0-9.]+){0,7})", line):
                    values = row.setdefault("dns-server", [])
                    for address in m2[1].split():
                        _append_once(values, _ip(address), "DNS server")
                    return True
                if m2 := re.fullmatch(r"default-router ((?:[0-9.]+)(?: [0-9.]+){0,7})", line):
                    values = row.setdefault("default-router", [])
                    for address in m2[1].split():
                        _append_once(values, _ip(address), "default router")
                    return True
                if line == "lease infinite":
                    self._assign(row, "lease", "infinite")
                    return True
                if m2 := re.fullmatch(r"lease (0|[1-9][0-9]{0,3}) ([0-9]{1,2}) ([0-9]{1,2})", line):
                    self._assign(row, "lease", " ".join(m2.groups()))
                    return True
                if line.startswith(("pool ", "dns-server ", "default-router ", "lease ")):
                    raise ConfigError("Malformed or unsupported IOS XR DHCP profile command")
                raise ConfigError("Unsupported command in IOS XR DHCP server profile")
            if not parents and (m := re.fullmatch(r"pool vrf (\S+) ipv4 (\S+)", line)):
                rows = self.config.setdefault("daps-pool", [])
                vrf, name = _name(m[1]), _name(m[2])
                if name in self._xr_daps_names:
                    raise ConfigError("Duplicate IOS XR DAPS pool")
                row = {"name": name, "vrf": vrf}
                rows.append(row)
                self._xr_daps_by_key[name, vrf] = row
                self._xr_daps_names.add(name)
                return True
            if len(parents) == 1 and (m := re.fullmatch(r"pool vrf (\S+) ipv4 (\S+)", parents[0])):
                pool = self._xr_daps(_name(m[2]), _name(m[1]))
                if n := re.fullmatch(
                    r"network ([0-9.]+)/(\d{1,2})(?: default-router ([0-9.]+))?", line
                ):
                    network = _network(f"{n[1]}/{n[2]}")
                    self._assign(pool, "network", network)
                    if n[3]:
                        self._assign(pool, "default-router", _ip(n[3]))
                    return True
                if n := re.fullmatch(r"exclude ([0-9.]+) ([0-9.]+)", line):
                    start, end = _ip(n[1]), _ip(n[2])
                    if int(ipaddress.ip_address(start)) > int(ipaddress.ip_address(end)):
                        raise ConfigError("Reversed IOS XR DAPS exclusion")
                    rows = pool.setdefault("daps-exclusion", [])
                    _append_once(rows, {"start": start, "end": end}, "DAPS exclusion")
                    return True
                if line.startswith("network "):
                    raise ConfigError("Malformed IOS XR DAPS network")
                if line.startswith("exclude "):
                    raise ConfigError("Malformed IOS XR DAPS exclusion")
                raise ConfigError("Unsupported command in IOS XR DAPS pool scope")
        return False

    def _xr_profile(self, name):
        if name in self._xr_profiles_by_name:
            return self._xr_profiles_by_name[name]
        raise ConfigError("DHCP profile child has no declared parent")

    def _xr_daps(self, name, vrf):
        if (name, vrf) in self._xr_daps_by_key:
            return self._xr_daps_by_key[name, vrf]
        raise ConfigError("IOS XR DAPS child has no declared parent")

    def data(self):
        if (
            self.profile == "iosxr"
            and self.relay_only
            and not (self.config.get("server-profile") or self.config.get("daps-pool"))
        ):
            # The shared root may contain only DHCP relay profiles, which are
            # owned by dhcp_relay rather than this DHCP server projection.
            return None
        return self.config if len(self.config) > 1 else None


def validate(data):
    if not isinstance(data, dict) or data.get("profile") not in PROFILES:
        raise ConfigError("Expected profile-bound Cisco DHCP configuration")
    p = data["profile"]
    allowed = (
        {"profile", "pool", "excluded-address", "vrf-excluded-address"}
        if p != "iosxr"
        else {"profile", "enabled", "server-profile", "daps-pool"}
    )
    if set(data) - allowed:
        raise ConfigError("Unsupported Cisco DHCP model member")
    if p == "iosxr":
        if data.get("enabled") is not True:
            raise ConfigError("IOS XR DHCPv4 must be explicitly enabled")
        pools = data.get("daps-pool", [])
        profiles = data.get("server-profile", [])
        if not pools or not profiles:
            raise ConfigError("IOS XR DHCP server needs DAPS pool and server profile")
        names = set()
        xr_networks = {}
        by_name = {}
        pools_with_default_router = set()
        for pool in pools:
            if not isinstance(pool, dict):
                raise ConfigError("Invalid IOS XR DAPS pool")
            if set(pool) - {"name", "vrf", "network", "default-router", "daps-exclusion"} or not {
                "name",
                "vrf",
                "network",
            } <= set(pool):
                raise ConfigError("Invalid IOS XR DAPS pool")
            _name(pool["name"])
            _name(pool["vrf"])
            if pool["name"] in names:
                raise ConfigError("Ambiguous IOS XR pool reference across routing contexts")
            network = _add_subnet(xr_networks, pool)
            by_name[pool["name"]] = network
            if "default-router" in pool:
                pools_with_default_router.add(pool["name"])
                _routers(network, [pool["default-router"]])
            exclusions = pool.get("daps-exclusion", [])
            if not isinstance(exclusions, list):
                raise ConfigError("Invalid IOS XR DAPS exclusions")
            normalized_exclusions = []
            for exclusion in exclusions:
                if not isinstance(exclusion, dict) or set(exclusion) != {"start", "end"}:
                    raise ConfigError("Invalid IOS XR DAPS exclusion")
                start, end = _ip(exclusion["start"]), _ip(exclusion["end"])
                start_int, end_int = (
                    int(ipaddress.ip_address(start)),
                    int(ipaddress.ip_address(end)),
                )
                if start_int > end_int:
                    raise ConfigError("Reversed IOS XR DAPS exclusion")
                if start_int < int(network.network_address) or end_int > int(
                    network.broadcast_address
                ):
                    raise ConfigError("IOS XR DAPS exclusion falls outside its network")
                normalized_exclusions.append((start_int, end_int))
            normalized_exclusions.sort()
            if any(a[1] >= b[0] for a, b in zip(normalized_exclusions, normalized_exclusions[1:])):
                raise ConfigError("Overlapping IOS XR DAPS exclusions")
            names.add(pool["name"])
        for profile in profiles:
            if not isinstance(profile, dict):
                raise ConfigError("Invalid IOS XR server profile")
            if set(profile) - {"name", "pool", "dns-server", "default-router", "lease"}:
                raise ConfigError("Invalid IOS XR server profile")
            _name(profile.get("name"))
            if not profile.get("pool") or set(profile["pool"]) - names:
                raise ConfigError("IOS XR profile references an unknown DAPS pool")
            for key in ("dns-server", "default-router"):
                if key in profile and (not isinstance(profile[key], list) or not profile[key]):
                    raise ConfigError("Invalid IOS XR DHCP address list")
                values = [_ip(address) for address in profile.get(key, [])]
                if len(values) != len(set(values)):
                    raise ConfigError("Duplicate IOS XR DHCP address")
            for name in profile["pool"]:
                _routers(by_name[name], profile.get("default-router", []))
            if "lease" in profile:
                lease = profile["lease"]
                match = (
                    re.fullmatch(r"(0|[1-9][0-9]{0,3}) (0|[1-9][0-9]?) (0|[1-9][0-9]?)", lease)
                    if isinstance(lease, str) and lease != "infinite"
                    else None
                )
                if lease != "infinite" and (
                    not match or int(match[1]) > 3650 or int(match[2]) > 59 or int(match[3]) > 59
                ):
                    raise ConfigError("Invalid IOS XR DHCP lease")
            if "default-router" in profile and pools_with_default_router.intersection(
                profile["pool"]
            ):
                raise ConfigError("Default-router is configured at both DAPS and profile scope")
        _check_subnet_overlaps(xr_networks)
        return
    pools = data.get("pool", [])
    global_excluded = data.get("excluded-address", [])
    vrf_excluded = data.get("vrf-excluded-address", [])
    if not isinstance(pools, list) or (not pools and not global_excluded and not vrf_excluded):
        raise ConfigError("A DHCP pool or exclusion is required")
    names = set()
    networks = {}
    for pool in pools:
        if not isinstance(pool, dict) or set(pool) - {
            "name",
            "network",
            "default-router",
            "dns-server",
            "option-150",
            "lease",
            "vrf",
            "redundancy",
        }:
            raise ConfigError("Invalid DHCP pool")
        name = _name(pool.get("name"))
        if name in names:
            raise ConfigError("Duplicate DHCP pool name")
        names.add(name)
        network = _add_subnet(networks, pool)
        for key in ("default-router", "dns-server", "option-150"):
            values = pool.get(key, [])
            if not isinstance(values, list) or len(values) > 8:
                raise ConfigError("Invalid DHCP address list")
            canonical = [_ip(address) for address in values]
            if key in pool and not canonical:
                raise ConfigError("Empty DHCP option list is not meaningful")
            if len(canonical) != len(set(canonical)):
                raise ConfigError("Duplicate DHCP address value")
        _routers(network, pool.get("default-router", []))
        if "option-150" in pool and p not in {"ios", "iosxe", "iosxe_sdwan"}:
            raise ConfigError("Option 150 is unsupported on this profile")
        if p == "iosxe_sdwan":
            if not is_service_vpn(pool.get("vrf")):
                raise ConfigError("Managed DHCP server pool requires a service VPN")
        elif "redundancy" in pool:
            raise ConfigError("Pool redundancy is cEdge-only")
        elif "vrf" in pool and p not in {"ios", "iosxe"}:
            raise ConfigError("Pool VRF is unsupported on this profile")
        elif "vrf" in pool:
            _name(pool["vrf"])
        if "redundancy" in pool and not re.fullmatch(r"[1-2]", pool["redundancy"]):
            raise ConfigError("Managed DHCP supports redundancy groups 1 and 2")
        if "lease" in pool:
            _pool_lease(p, pool["lease"])
    _check_subnet_overlaps(networks)
    excluded = global_excluded
    if not isinstance(excluded, list) or (excluded and p == "iosxe_sdwan"):
        raise ConfigError("Invalid or unsupported DHCP exclusions")
    for row in excluded:
        if not isinstance(row, dict) or set(row) != {"start", "end"}:
            raise ConfigError("Invalid DHCP exclusion")
        start, end = _ip(row["start"]), _ip(row["end"])
        if int(ipaddress.ip_address(start)) > int(ipaddress.ip_address(end)):
            raise ConfigError("Reversed DHCP exclusion")
    if not isinstance(vrf_excluded, list) or (vrf_excluded and p != "iosxe"):
        raise ConfigError("VRF-qualified exclusions are autonomous IOS XE-only")
    for row in vrf_excluded:
        if not isinstance(row, dict) or set(row) != {"vrf", "start", "end"}:
            raise ConfigError("Invalid VRF-qualified DHCP exclusion")
        _name(row["vrf"])
        start, end = _ip(row["start"]), _ip(row["end"])
        if int(ipaddress.ip_address(start)) > int(ipaddress.ip_address(end)):
            raise ConfigError("Reversed DHCP exclusion")
    ranges_by_scope = {"default": []}
    for row in excluded:
        ranges_by_scope["default"].append(
            (int(ipaddress.ip_address(row["start"])), int(ipaddress.ip_address(row["end"])))
        )
    for row in vrf_excluded:
        ranges_by_scope.setdefault(row["vrf"], []).append(
            (int(ipaddress.ip_address(row["start"])), int(ipaddress.ip_address(row["end"])))
        )
    for ranges in ranges_by_scope.values():
        ranges.sort()
        if any(left[1] >= right[0] for left, right in zip(ranges, ranges[1:])):
            raise ConfigError("Overlapping DHCP exclusion ranges in a routing context")
    if p == "iosxe":
        pool_vrfs = {pool.get("vrf") for pool in pools if pool.get("vrf")}
        if any(row["vrf"] not in pool_vrfs for row in vrf_excluded):
            raise ConfigError("VRF-qualified exclusion has no DHCP pool in that VRF")


def render(platform, data):
    if platform not in PROFILES or not isinstance(data, dict) or data.get("profile") != platform:
        raise ConfigError("Cisco DHCP profile cannot change platforms")
    validate(data)
    lines = []
    if platform == "iosxr":
        for pool in data["daps-pool"]:
            lines.append(f"pool vrf {pool['vrf']} ipv4 {pool['name']}")
            lines.append(
                f" network {pool['network']}"
                + (
                    f" default-router {pool['default-router']}"
                    if pool.get("default-router")
                    else ""
                )
            )
            for exclusion in pool.get("daps-exclusion", []):
                lines.append(f" exclude {exclusion['start']} {exclusion['end']}")
            lines.append(" !")
        lines.append("dhcp ipv4")
        for profile in data["server-profile"]:
            lines.append(f" profile {profile['name']} server")
            if "lease" in profile:
                lines.append(f"  lease {profile['lease']}")
            for address in profile.get("default-router", []):
                lines.append(f"  default-router {address}")
            for address in profile.get("dns-server", []):
                lines.append(f"  dns-server {address}")
            for pool_name in profile["pool"]:
                lines.append(f"  pool {pool_name}")
            lines.append(" !")
    else:
        for row in data.get("excluded-address", []):
            suffix = f" {row['end']}" if row["end"] != row["start"] else ""
            lines.append(f"ip dhcp excluded-address {row['start']}{suffix}")
        for row in data.get("vrf-excluded-address", []):
            suffix = f" {row['end']}" if row["end"] != row["start"] else ""
            lines.append(f"ip dhcp excluded-address vrf {row['vrf']} {row['start']}{suffix}")
        for pool in data.get("pool", []):
            lines.append(f"ip dhcp pool {pool['name']}")
            if "vrf" in pool:
                lines.append(f" vrf {pool['vrf']}")
            network = ipaddress.ip_network(pool["network"])
            lines.append(f" network {network.network_address} {network.netmask}")
            for key in ("default-router", "dns-server"):
                if pool.get(key):
                    lines.append(f" {key} {' '.join(pool[key])}")
            if pool.get("option-150"):
                lines.append(f" option 150 ip {' '.join(pool['option-150'])}")
            if "lease" in pool:
                lines.append(f" lease {pool['lease']}")
            if "redundancy" in pool:
                lines.append(f" redundancy {pool['redundancy']}")
            lines.append("!")
    return "\n".join(lines) + "\n"
