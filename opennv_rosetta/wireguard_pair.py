"""Offline comparison of synthetic single-peer VyOS WireGuard templates over Ethernet."""

from __future__ import annotations

from dataclasses import dataclass
from ipaddress import ip_interface, ip_network

from .model import ROOT, ConfigError
from .parsers import parse
from .render import translate


@dataclass(frozen=True)
class TemplatePair:
    passed_pair_checks: bool
    issues: tuple[str, ...]
    reviews: tuple[str, ...] = (
        "external-keys-and-peer-identities-unverified",
        "routing-firewall-handshake-and-transport-unverified",
        "path-mtu-and-packet-delivery-unverified",
    )


def _edge(text):
    if not isinstance(text, str):
        raise ConfigError("Expected a configuration template")
    data = parse("vyos", text)
    translate("vyos", data)
    device = data[ROOT]
    links = device.get("vyos-wireguard", {}).get("interface", [])
    ports = [
        p["config"]
        for p in device.get("interfaces", {}).get("interface", [])
        if p["name"].startswith("eth")
    ]
    if len(links) != 1 or len(ports) != 1:
        raise ConfigError("Select one tunnel and one Ethernet interface")
    link = links[0]
    peers = link.get("wireguard-peer", [])
    if (
        len(peers) != 1
        or len(link.get("address", [])) != 1
        or len(ports[0].get("address", [])) != 1
    ):
        raise ConfigError("Select one peer and a numbered underlay and tunnel")
    return (
        link,
        peers[0],
        ip_interface(link["address"][0]),
        ports[0],
        ip_interface(ports[0]["address"][0]),
    )


def check_wireguard_pair(left: str, right: str) -> TemplatePair:
    """Apply fixture conventions only. No key values are accepted or resolved."""
    try:
        a, b = _edge(left), _edge(right)
    except ConfigError:
        return TemplatePair(False, ("ambiguous-or-invalid-wireguard-template",))
    issues = set()
    if a[0]["private-key-reference"] == b[0]["private-key-reference"]:
        issues.add("shared-local-key-reference")
    if a[1].get("preshared-key-reference") != b[1].get("preshared-key-reference"):
        issues.add("preshared-key-reference-mismatch")
    if not any("address" in endpoint[1] for endpoint in (a, b)):
        issues.add("missing-initiating-endpoint")
    if a[4].network != b[4].network or a[4].ip == b[4].ip:
        issues.add("direct-ethernet-underlay-mismatch")
    if a[2].network != b[2].network or a[2].ip == b[2].ip:
        issues.add("numbered-tunnel-endpoint-mismatch")
    if a[0].get("mtu") != b[0].get("mtu"):
        issues.add("tunnel-mtu-mismatch")
    for local, remote in ((a, b), (b, a)):
        link, peer, inner, port, outer = local
        if link.get("disable") or peer.get("disable") or port.get("enabled") is False:
            issues.add("endpoint-disabled")
        if link.get("vrf") or port.get("vrf"):
            issues.add("non-default-routing-context")
        if outer.version == inner.version and outer.network.overlaps(inner.network):
            issues.add("overlapping-underlay-and-inner-addressing")
        for addr in (inner, outer):
            if (
                addr.ip.is_unspecified
                or addr.ip.is_loopback
                or addr.ip.is_multicast
                or (
                    addr.version == 4
                    and addr.network.prefixlen < 31
                    and addr.ip in {addr.network.network_address, addr.network.broadcast_address}
                )
            ):
                issues.add("invalid-point-to-point-address")
        if (
            peer["public-key-reference"]
            != remote[0]["private-key-reference"].removesuffix("PRIVATE_KEY") + "PUBLIC_KEY"
        ):
            issues.add("peer-key-reference-label-mismatch")
        if "host-name" in peer:
            issues.add("unresolved-endpoint-host-name")
        if "address" in peer and (
            peer["address"] != str(remote[4].ip) or peer["port"] != remote[0].get("port")
        ):
            issues.add("remote-address-or-port-mismatch")
        permitted = [ip_network(p) for p in peer["allowed-ips"]]
        if not any(remote[2].ip in p for p in permitted):
            issues.add("remote-tunnel-address-outside-allowed-prefixes")
        if any(inner.ip in p or remote[4].ip in p for p in permitted):
            issues.add("local-or-underlay-address-in-allowed-prefixes")
        if "mtu" not in link:
            issues.add("explicit-tunnel-mtu-required")
        elif link["mtu"] + 80 > port.get("mtu", 1500):
            issues.add("insufficient-underlay-mtu-for-template")
    return TemplatePair(not issues, tuple(sorted(issues)))
