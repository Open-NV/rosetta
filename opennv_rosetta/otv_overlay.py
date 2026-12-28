"""Conservative offline checks for one unicast-only OTV overlay on a shared Ethernet core."""

from __future__ import annotations

from dataclasses import dataclass
from ipaddress import IPv4Interface

from .model import ROOT, ConfigError
from .parsers import parse
from .render import normalized, translate


@dataclass(frozen=True)
class OverlayResult:
    passed_overlay_checks: bool
    issues: tuple[str, ...]
    reviews: tuple[str, ...]


_REVIEWS = (
    "hardware-image-license-and-release-unverified",
    "end-to-end-path-mtu-and-ip-reachability-unverified",
    "site-hellos-remote-learning-and-failover-unverified",
)


def _key(name):
    return name.replace(" ", "").casefold()


def _site(native):
    if not isinstance(native, str):
        raise ConfigError("Expected native IOS XE text")
    model = parse("iosxe", native)
    if normalized(model) != normalized(parse("iosxe", translate("iosxe", model))):
        raise ConfigError("Overlay edge failed round trip")
    device = model[ROOT]
    otv = device.get("xe-otv", {})
    overlays = otv.get("overlay-interface", [])
    if len(overlays) != 1:
        raise ConfigError("One overlay per site required for this check")
    return device, otv, overlays[0]


def _attachment(device, otv, overlay, issues):
    join = _key(overlay.get("join-interface", ""))
    ports = {}
    for port in device.get("interfaces", {}).get("interface", []):
        name = _key(port["name"])
        if name in ports:
            issues.add("ambiguous-physical-interface")
        ports[name] = port["config"]
    core = ports.get(join, {})
    if any(a.get("enabled") is not True for a in (core, overlay)):
        issues.add("explicitly-enabled-join-and-overlay-required")
    if core.get("mtu", 0) < 1542:
        issues.add("insufficient-or-unknown-join-mtu")
    if core.get("vrf") or core.get("network-instance"):
        issues.add("non-default-routing-context")
    ips = [IPv4Interface(x) for x in core.get("address", []) if ":" not in x]
    if len(ips) != 1:
        issues.add("one-join-ipv4-address-required")
        address = None
    else:
        address = ips[0]
        ip = address.ip
        if (
            ip.is_multicast
            or ip.is_reserved
            or ip.is_link_local
            or ip.is_loopback
            or ip.is_unspecified
            or ip.packed[0] == 0
            or (
                address.network.prefixlen < 31
                and ip in {address.network.network_address, address.network.broadcast_address}
            )
        ):
            issues.add("invalid-join-ipv4-host")
    internal = device.get("ethernet-services", {}).get("service-instance", [])
    pairs = set()
    for item in internal:
        port = _key(item["interface"])
        if port == join or ports.get(port, {}).get("enabled") is not True:
            issues.add("separate-enabled-internal-interface-required")
        if set(item) != {"interface", "id", "outer-vlan", "bridge-domain"}:
            issues.add("simple-dot1q-internal-service-required")
        pair = (item.get("outer-vlan"), item.get("bridge-domain"))
        if pair in pairs:
            issues.add("ambiguous-internal-service")
        pairs.add(pair)
    local = otv.get("site-bridge-domain")
    if local is None or not any(bd == local for _, bd in pairs):
        issues.add("site-hello-attachment-missing")
    services = {
        (x["vlan"], x["bridge-domain"]) for x in overlay.get("overlay-service-instance", [])
    }
    if not services or not services <= pairs:
        issues.add("extended-service-attachment-missing")
    if any(bd == local for _, bd in services):
        issues.add("site-bridge-domain-extended")
    if len({bd for _, bd in services}) != len(services):
        issues.add("ambiguous-extended-domain")
    return address, frozenset(tag for tag, _ in services)


def check_unicast_overlay(*sites: str) -> OverlayResult:
    """Check one standalone XE edge per site with one or two local adjacency servers.

    Deliberately stricter than the CLI. Expects one connected subnet, 1500-byte
    payloads, and the same extended VLAN set at every site. No device I/O.
    """
    issues = set()
    if len(sites) < 2:
        issues.add("multiple-sites-required")
    addresses = set()
    servers = set()
    clients = set()
    registrations = set()
    identifiers = set()
    segments = set()
    overlays = set()
    tags = set()
    for native in sites:
        try:
            device, otv, overlay = _site(native)
            address, vlans = _attachment(device, otv, overlay, issues)
        except (ConfigError, ValueError):
            issues.add("invalid-or-ambiguous-iosxe-edge")
            continue
        if "site-identifier" not in otv:
            issues.add("missing-site-identifier")
        else:
            sid = int(otv["site-identifier"].replace(".", ""), 16)
            if sid in identifiers:
                issues.add("duplicate-site-identifier")
            identifiers.add(sid)
        overlays.add(overlay["id"])
        tags.add(vlans)
        if address:
            if address.ip in addresses:
                issues.add("duplicate-join-address")
            addresses.add(address.ip)
            segments.add(address.network)
        target = tuple(overlay.get("use-adjacency-server", []))
        if overlay.get("adjacency-server"):
            if address:
                servers.add(str(address.ip))
        elif not target:
            issues.add("unicast-overlay-required")
        else:
            clients.add(target)
        if target:
            registrations.add(target)
    if len(segments) != 1:
        issues.add("one-connected-core-subnet-required")
    if len(overlays) != 1:
        issues.add("overlay-id-mismatch")
    if len(tags) != 1:
        issues.add("extended-vlan-mismatch")
    if not 1 <= len(servers) <= 2 or not clients:
        issues.add("one-or-two-servers-and-client-required")
    if any(set(target) != servers for target in registrations):
        issues.add("registration-does-not-match-server-joins")
    if len(registrations) > 1:
        issues.add("server-selection-or-priority-mismatch")
    return OverlayResult(not issues, tuple(sorted(issues)), _REVIEWS)
