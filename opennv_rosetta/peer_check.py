"""Compare Ethernet redundancy peers without exposing identifiers."""

from __future__ import annotations

import re
from dataclasses import dataclass
from ipaddress import ip_address, ip_interface

from . import eos_esi, nxos_esi, sonic_mclag_pair
from .device_check import check_device
from .managed_ha_pair import check_managed_ha_pair
from .model import ROOT, ConfigError
from .parsers import parse
from .switching import expand
from .xr_iccp_pair import check_xr_iccp_pair


@dataclass(frozen=True)
class PeerCheck:
    platform: str
    passed_pair_checks: bool
    issues: tuple[str, ...]


@dataclass(frozen=True)
class ReviewedPeerCheck(PeerCheck):
    reviews: tuple[str, ...]


@dataclass(frozen=True)
class _Endpoint:
    domain: str | None
    trunk: tuple
    downstream: dict
    control: tuple
    heartbeat: tuple | None
    reload_policy: tuple


_MLAG_REVIEW = {
    "mlag-heartbeat-reachability-review-required",
    "mlag-reload-and-convergence-review-required",
}


@dataclass(frozen=True)
class _MacService:
    imports: frozenset[str]
    exports: frozenset[str]
    rd: str
    udp_port: int | None
    source: str | None


@dataclass(frozen=True)
class _EvpnLeaf:
    services: dict[int, _MacService]
    addresses: frozenset[str]
    local_as: int | None
    peers: dict[str, int | None]


def _evpn_services(text, side, issues, reviews):
    """Index local VLAN policy by the VNI carried between switches."""
    report = check_device("eos", text).candidate
    if not report.round_trip:
        raise ConfigError("Cannot project the EOS tenant configuration")
    if report.unresolved:
        issues.add(f"{side}-unresolved-local-reference")
    reviews.update(report.issues)
    device = parse("eos", text)[ROOT]
    bgp = device.get("routing", {}).get("bgp", {})
    activated = {
        p["address"] for p in bgp.get("evpn", {}).get("evpn-peer", []) if p.get("activate")
    }
    if not activated:
        issues.add(f"{side}-no-active-evpn-neighbor")
    peers = dict.fromkeys(activated)
    for neighbor in bgp.get("neighbor", []):
        if neighbor["address"] in activated:
            config = neighbor["config"]
            peers[neighbor["address"]] = config.get("remote-as")
            controls = config.get("peer-controls", {})
            communities = controls.get("eos-send-community", [])
            if communities and not {"bare", "extended"}.intersection(communities):
                issues.add(f"{side}-evpn-extended-communities-excluded")
            elif not communities:
                reviews.add(f"{side}-verify-inherited-extended-communities")

    ports = {p["name"]: p["config"] for p in device.get("interfaces", {}).get("interface", [])}
    fabric = device.get("eos-vxlan", {})
    policies = {p["vlan"]: p for p in fabric.get("bgp-vlan", [])}
    services = {}
    used = set()
    for tunnel in fabric.get("vxlan-interface", []):
        loopback = ports.get(tunnel["source-interface"], {})
        if not loopback.get("enabled", True) or not ports.get(tunnel["name"], {}).get(
            "enabled", True
        ):
            issues.add(f"{side}-evpn-endpoint-disabled")
        addresses = [str(ip_interface(a).ip) for a in loopback.get("address", []) if ":" not in a]
        if len(addresses) != 1:
            issues.add(f"{side}-evpn-source-address-unclear")
        for mapping in tunnel.get("vlan-map", []):
            policy = policies.get(mapping["vlan"])
            if not policy:
                issues.add(f"{side}-missing-vlan-policy")
                continue
            if not policy.get("redistribute-learned"):
                issues.add(f"{side}-learned-mac-export-missing")
            if policy["rd"] in used:
                issues.add(f"{side}-duplicate-route-distinguisher")
            used.add(policy["rd"])
            shared = [policy["route-target"]] if "route-target" in policy else []
            services[mapping["vni"]] = _MacService(
                frozenset(policy.get("import-target", shared)),
                frozenset(policy.get("export-target", shared)),
                policy["rd"],
                tunnel.get("udp-port"),
                addresses[0] if len(addresses) == 1 else None,
            )
    if not services:
        issues.add(f"{side}-no-mapped-evpn-service")
    addresses = frozenset(
        str(ip_interface(prefix).ip)
        for port in ports.values()
        if not port.get("vrf")
        for prefix in port.get("address", [])
    )
    return _EvpnLeaf(services, addresses, bgp.get("config", {}).get("local-as"), peers)


def _check_peer_as(local, remote, side, issues, reviews):
    for address, remote_as in local.peers.items():
        if address not in remote.addresses:
            # A route reflector or spine may sit between these leaves.
            reviews.add("evpn-intermediate-peer-routing-review-required")
        elif remote_as is None or remote.local_as is None:
            reviews.add(f"{side}-verify-inherited-evpn-peer-as")
        elif remote_as != remote.local_as:
            issues.add(f"{side}-evpn-peer-as-mismatch")


def _check_targets(sender, receiver, direction, issues):
    by_target = {}
    for vni, service in receiver.items():
        for target in service.imports:
            by_target.setdefault(target, set()).add(vni)
    for vni, service in sender.items():
        matched = set()
        for target in service.exports:
            matched.update(by_target.get(target, ()))
        if vni not in matched:
            issues.add(f"{direction}-no-matching-import")
        if matched - {vni}:
            issues.add(f"{direction}-cross-vni-import")


def check_evpn_pair(left: str, right: str) -> ReviewedPeerCheck:
    """Check two EOS leaves intended to share the same isolated, bidirectional VNIs."""
    issues = set()
    reviews = {"evpn-control-plane-and-traffic-review-required"}
    first = _evpn_services(left, "left", issues, reviews)
    second = _evpn_services(right, "right", issues, reviews)
    _check_peer_as(first, second, "left", issues, reviews)
    _check_peer_as(second, first, "right", issues, reviews)
    a, b = first.services, second.services
    if a.keys() != b.keys():
        issues.add("evpn-vni-set-mismatch")
    if {s.rd for s in a.values()} & {s.rd for s in b.values()}:
        issues.add("evpn-route-distinguisher-reused")
    for vni in a.keys() & b.keys():
        if a[vni].source and a[vni].source == b[vni].source:
            issues.add("evpn-source-address-reused")
        if a[vni].udp_port is None or b[vni].udp_port is None:
            reviews.add("evpn-default-udp-port-review-required")
        elif a[vni].udp_port != b[vni].udp_port:
            issues.add("evpn-udp-port-mismatch")
    _check_targets(a, b, "left-to-right", issues)
    _check_targets(b, a, "right-to-left", issues)
    return ReviewedPeerCheck("eos", not issues, tuple(sorted(issues)), tuple(sorted(reviews)))


def _heartbeat(mc, ports, control, issues):
    """Check one directly connected, non-control heartbeat path."""
    if not (spec := mc.get("heartbeat")):
        return None
    target = ip_address(spec["peer-address"])
    vrf = spec.get("vrf")
    candidates = []
    for name, cfg in ports.items():
        if not re.fullmatch(r"(?:Management|Ethernet)[1-9][0-9]*(?:/[0-9]+){0,2}", name):
            continue
        if cfg.get("vrf") != vrf or cfg.get("enabled") is not True:
            continue
        if "channel-group" in cfg or cfg.get("mode") in ("access", "trunk"):
            continue
        if name.startswith("Ethernet") and cfg.get("routed") is not True:
            continue
        for prefix in cfg.get("address", []):
            local = ip_interface(prefix)
            if target in local.network:
                candidates.append(local)
    if len(candidates) != 1:
        issues.add("mlag-heartbeat-direct-link-unresolved")
        return None
    local = candidates[0]
    network = local.network
    if (
        target == local.ip
        or (network.version == control.version and network.overlaps(control.network))
        or (
            network.prefixlen < network.max_prefixlen - 1
            and (
                network.network_address in (local.ip, target)
                or (network.version == 4 and network.broadcast_address in (local.ip, target))
            )
        )
    ):
        issues.add("mlag-heartbeat-invalid-or-shared-path")
    return (local.ip, target, network, vrf)


@dataclass(frozen=True)
class _EsiEndpoint:
    source: str | None
    uplinks: frozenset
    election: tuple
    segments: dict


def _esi_side(device, issues):
    """Check two PIP leaves carrying the same set of LACP Ethernet segments."""
    fabric = device["cisco-nve"]
    if "lacp" not in device.get("system", {}).get("config", {}).get("nxos-feature", []):
        issues.add("missing-lacp-feature")
    ports, groups = {}, {}
    for interface in device.get("interfaces", {}).get("interface", []):
        name, cfg = interface["name"].casefold(), interface["config"]
        if name in ports:
            issues.add("ambiguous-interface-name")
        ports[name] = cfg
        if group := cfg.get("channel-group"):
            groups.setdefault(group["id"], []).append(cfg)
    uplinks = set()
    for name in fabric.get("esi-core-interface", []):
        port = ports.get(name.casefold(), {})
        addresses = {ip_interface(address).ip for address in port.get("address", [])}
        if port.get("enabled") is not True or port.get("routed") is not True or not addresses:
            issues.add("nxos-esi-core-link-incomplete")
        if addresses & uplinks:
            issues.add("nxos-esi-duplicate-core-address")
        uplinks.update(addresses)
    vlans = {vlan["vlan-id"] for vlan in device.get("vlans", {}).get("vlan", [])}
    vnis = {row["vlan"]: row["vni"] for row in fabric.get("cisco-vlan-vni", [])}
    segments = {}
    for row in fabric.get("cisco-esi-interface", []):
        port = ports.get(row["name"].casefold(), {})
        if port.get("enabled") is not True or port.get("routed") is not False:
            issues.add("nxos-esi-expected-enabled-switchport")
        bundle = int(row["name"][len("port-channel") :])
        members = groups.get(bundle, [])
        if not members or any(
            member.get("enabled") is not True
            or member["channel-group"]["mode"] != "active"
            or member.get("routed") is True
            or "address" in member
            for member in members
        ):
            issues.add("insufficient-active-lacp-members")
        if port.get("mode") == "trunk" and "trunk-allowed" in port:
            service = expand(port["trunk-allowed"])
        elif port.get("mode") == "access" and "access-vlan" in port:
            service = {port["access-vlan"]}
        else:
            service = set()
        if not service or not service <= vlans:
            issues.add("nxos-esi-service-vlans-incomplete")
        if vnis and not service <= vnis.keys():
            issues.add("nxos-esi-vni-bindings-incomplete")
        segments[nxos_esi.effective(fabric, row)] = (
            port.get("mode"),
            service,
            {vlan: vnis.get(vlan) for vlan in service},
            port.get("native-vlan"),
            port.get("mtu"),
        )
    election = (
        fabric.get("esi-df-election-mode", "per-flow"),
        float(fabric.get("esi-df-election-time", "3")),
        fabric.get("esi-delay-restore", 180),
        "esi-ead-evi-route" in fabric,
    )
    return _EsiEndpoint(fabric.get("esi-frr-source"), frozenset(uplinks), election, segments)


def _side(platform, text, issues, reviews):
    report = check_device(platform, text).candidate
    if not report.round_trip:
        raise ConfigError("Cannot project a peer")
    if report.unresolved:
        issues.add("unresolved-local-reference")
    device = parse(platform, text)[ROOT]
    if platform == "eos" and device.get("eos-vxlan", {}).get("ethernet-segment"):
        advisory = {
            "fabric-underlay-and-forwarding-review-required",
            "lacp-peer-and-platform-review-required",
        }
        reviews.update(advisory.intersection(report.issues))
        reviews.add("eos-esi-election-and-failover-review-required")
        issues.update(set(report.issues) - advisory)
        return eos_esi.endpoint(device, issues)
    if platform == "nxos" and "evpn-multihoming" in device.get("cisco-nve", {}):
        advisory = {
            "fabric-underlay-and-forwarding-review-required",
            "nxos-esi-peer-platform-and-failover-review-required",
        }
        reviews.update(advisory.intersection(report.issues))
        issues.update(set(report.issues) - advisory)
        return _esi_side(device, issues)
    reviews.update(_MLAG_REVIEW.intersection(report.issues))
    issues.update(set(report.issues) - _MLAG_REVIEW - {"multichassis-peer-review-required"})
    mc = device.get("multi-chassis")
    if not mc:
        raise ConfigError("No peer configuration")
    ports = {
        row["name"]: row["config"] for row in device.get("interfaces", {}).get("interface", [])
    }
    aggregates = {}
    seen = set()
    for name, cfg in ports.items():
        if name.lower() in seen:
            issues.add("ambiguous-interface-name")
        seen.add(name.lower())
        if group := cfg.get("channel-group"):
            if not re.fullmatch(r"Ethernet[1-9][0-9]*(?:/[0-9]+){0,2}", name):
                issues.add("ambiguous-bundle-member")
            if cfg.keys() & {"address", "vrf", "dot1q", "aggregate-id"}:
                issues.add("routed-bundle-member")
            aggregates.setdefault(group["id"], []).append((group["mode"], cfg.get("enabled")))
    if platform == "nxos" and "lacp" not in device.get("system", {}).get("config", {}).get(
        "nxos-feature", []
    ):
        issues.add("missing-lacp-feature")

    def bundle(name, minimum):
        cfg = ports.get(name, {})
        if cfg.get("mode") != "trunk" or "trunk-allowed" not in cfg:
            issues.add("missing-explicit-trunk-policy")
        if cfg.get("enabled") is False:
            issues.add("disabled-bundle")
        if name:
            members = aggregates.get(int(name[len("Port-Channel") :]), [])
            if len(members) < minimum or any(
                mode != "active" or enabled is False for mode, enabled in members
            ):
                issues.add("insufficient-active-lacp-members")
        return (expand(cfg.get("trunk-allowed", "none")), cfg.get("native-vlan"), cfg.get("mtu"))

    trunk = bundle(mc.get("peer-link"), 2)
    down = {row["id"]: bundle(row["interface"], 1) for row in mc.get("mc-member", [])}
    if not down:
        issues.add("missing-downstream-binding")
    if any(not policy[0] or not policy[0] <= trunk[0] for policy in down.values()):
        issues.add("service-vlan-absent-on-peer-link")
    if platform == "eos":
        svi = mc.get("local-interface", "")
        addr = [ip_interface(i) for i in ports.get(svi, {}).get("address", []) if ":" not in i]
        if len(addr) != 1 or not svi or ports.get(svi, {}).get("enabled") is False:
            raise ConfigError("Expected one control address")
        vid = int(svi[4:])
        if vid not in trunk[0] or vid not in {
            v["vlan-id"] for v in device.get("vlans", {}).get("vlan", [])
        }:
            issues.add("missing-control-vlan")
        if any(vid in policy[0] for policy in down.values()):
            issues.add("control-vlan-on-downstream-link")
        if "vrf" in ports[svi]:
            issues.add("mlag-control-vrf-outside-profile")
        local = addr[0]
        if (
            local.ip in (local.network.network_address, local.network.broadcast_address)
            and local.network.prefixlen < 31
        ):
            issues.add("invalid-control-host")
        endpoints = (str(local.ip), mc.get("peer-address"), (svi, local.network))
    else:
        ka = mc.get("keepalive", {})
        endpoints = (ka.get("source"), ka.get("destination"), ka.get("vrf"))
    heartbeat = _heartbeat(mc, ports, local, issues) if platform == "eos" else None
    delay = tuple(mc.get(k) for k in ("reload-delay", "reload-delay-non-mlag", "reload-delay-mode"))
    if "infinity" in delay:
        issues.add("mlag-indefinite-reload-holdoff")
    if delay[2] and not delay[0]:
        issues.add("mlag-standby-holdoff-not-explicit")
    return _Endpoint(mc.get("domain"), trunk, down, endpoints, heartbeat, delay)


def check_pair(platform: str, left: str, right: str, *, topology: dict | None = None) -> PeerCheck:
    """Check one documented design for the selected platform and role."""
    if topology is not None and platform != "iosxe_sdwan":
        raise ConfigError("Expected RII and tracker inventory requires managed IOS XE")
    if platform == "sonic":
        issues = sonic_mclag_pair.pair_issues(left, right)
        return ReviewedPeerCheck(platform, not issues, issues, sonic_mclag_pair.REVIEWS)
    if platform in ("iosxr", "iosxe_sdwan"):
        result = (
            check_xr_iccp_pair(left, right)
            if platform == "iosxr"
            else check_managed_ha_pair(left, right, topology=topology)
        )
        return ReviewedPeerCheck(platform, result.passed_pair_checks, result.issues, result.reviews)
    if platform not in ("eos", "nxos"):
        raise ConfigError("Unsupported redundancy peer profile")
    issues = set()
    reviews = set()
    try:
        a = _side(platform, left, issues, reviews)
        b = _side(platform, right, issues, reviews)
    except (ConfigError, TypeError, ValueError, KeyError, IndexError, RecursionError):
        issues.add("invalid-or-incomplete-peer")
    else:
        if isinstance(a, eos_esi.Endpoint) or isinstance(b, eos_esi.Endpoint):
            eos_esi.compare(a, b, issues)
            return ReviewedPeerCheck(
                platform, not issues, tuple(sorted(issues)), tuple(sorted(reviews))
            )
        if isinstance(a, _EsiEndpoint) or isinstance(b, _EsiEndpoint):
            if not isinstance(a, _EsiEndpoint) or not isinstance(b, _EsiEndpoint):
                issues.add("nxos-esi-vpc-peer-mismatch")
            else:
                if a.source and a.source == b.source:
                    issues.add("nxos-esi-frr-source-reused")
                if a.uplinks & b.uplinks:
                    issues.add("nxos-esi-duplicate-core-address")
                if a.election != b.election:
                    issues.add("nxos-esi-election-or-recovery-mismatch")
                if a.segments.keys() != b.segments.keys():
                    issues.add("nxos-esi-identifier-mismatch")
                if any(
                    a.segments[k] != b.segments[k] for k in a.segments.keys() & b.segments.keys()
                ):
                    issues.add("nxos-esi-service-mismatch")
            return ReviewedPeerCheck(
                platform, not issues, tuple(sorted(issues)), tuple(sorted(reviews))
            )
        if not a.domain or a.domain != b.domain:
            issues.add("domain-mismatch")
        if a.trunk != b.trunk:
            issues.add("peer-trunk-mismatch")
        if a.downstream != b.downstream:
            issues.add("downstream-policy-mismatch")
        local, remote, scope = a.control
        if (
            not all((local, remote, scope))
            or local == remote
            or (remote, local, scope) != b.control
        ):
            issues.add("control-endpoint-mismatch")
        if a.heartbeat or b.heartbeat:
            if (
                not a.heartbeat
                or not b.heartbeat
                or (a.heartbeat[1], a.heartbeat[0], *a.heartbeat[2:]) != b.heartbeat
            ):
                issues.add("mlag-heartbeat-endpoint-mismatch")
        if a.reload_policy != b.reload_policy:
            issues.add("mlag-reload-policy-mismatch")
    if reviews:
        return ReviewedPeerCheck(
            platform, not issues, tuple(sorted(issues)), tuple(sorted(reviews))
        )
    return PeerCheck(platform, not issues, tuple(sorted(issues)))
