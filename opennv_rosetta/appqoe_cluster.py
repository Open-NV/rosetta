"""Check one explicit external AppQoE controller and its saved service-node files."""

from __future__ import annotations

import re
from dataclasses import dataclass
from ipaddress import ip_address, ip_interface

from .device_check import check_device
from .managed_services import IF_TYPES
from .model import ROOT, ConfigError
from .parsers import parse

PROFILE = "iosxe_sdwan"
_REVIEWS = {
    "managed-appqoe-peer-and-traffic-policy-review-required",
    "managed-appqoe-site-role-vrf-and-cluster-health-review-required",
    "managed-appqoe-dre-resources-and-peer-review-required",
    "managed-release-template-ownership-and-rollback-review-required",
    "managed-ssl-proxy-policy-and-certificate-provisioning-review-required",
}
_ETHERNET = re.compile(
    r"(?:" + "|".join(sorted(IF_TYPES)) + r")[0-9]+(?:/[0-9]+)*(?:\.[0-9]+)?", re.I
)


@dataclass(frozen=True)
class ClusterCheck:
    passed_cluster_checks: bool
    configured_nodes: int
    matched_nodes: int
    issues: tuple[str, ...]
    reviews: tuple[str, ...]


def _device(text, issues, reviews):
    report = check_device(PROFILE, text).candidate
    if not report.round_trip:
        raise ConfigError("Cannot read complete AppQoE input")
    if report.unresolved:
        issues.add("appqoe-unresolved-local-reference")
    issues.update(set(report.issues) - _REVIEWS)
    reviews.update(_REVIEWS.intersection(report.issues))
    tree = parse(PROFILE, text)[ROOT]
    app = tree.get("managed-services", {}).get("appqoe", {})
    system = tree.get("sd-wan", {}).get("config", {})
    if not system.get("site-id") or not system.get("system-ip"):
        issues.add("appqoe-system-identity-incomplete")
    ports = {row["name"]: row["config"] for row in tree.get("interfaces", {}).get("interface", [])}
    return app, system, ports


def _ethernet_addresses(ports, vrf=None):
    for name, cfg in ports.items():
        if not _ETHERNET.fullmatch(name) or cfg.get("enabled") is not True:
            continue
        if cfg.get("vrf") != vrf:
            continue
        for prefix in cfg.get("address", []):
            yield str(ip_interface(prefix).ip)


def _controller(app, ports, issues):
    context = app.get("service-context", {})
    controller = app.get("controller-group", {})
    if context.get("cluster-type") != "service-controller" or not context.get("enabled"):
        issues.add("appqoe-enabled-external-controller-required")
    if (
        list(_ethernet_addresses(ports, controller.get("vrf"))).count(controller.get("controller"))
        != 1
    ):
        issues.add("appqoe-controller-ethernet-address-unresolved")
    groups = app.get("node-group", [])
    if len(groups) != 1 or groups[0]["name"] != context.get("service-node-group"):
        issues.add("appqoe-exactly-one-referenced-group-required")
        return set()
    nodes = set(groups[0].get("service-node", []))
    if not nodes or "node-discovery" in groups[0]:
        issues.add("appqoe-static-node-list-required")
    return nodes


def _node(app, ports, issues):
    groups = app.get("node-group", [])
    if len(groups) != 1 or "service-node-role" not in groups[0] or "node-discovery" in groups[0]:
        issues.add("appqoe-external-node-role-required")
        return
    if app.get("tcp-optimization") is not True:
        issues.add("appqoe-node-tcp-optimization-unconfirmed")
    # The private service address behind the node's virtual gateway is distinct
    # from the Ethernet address used by the remote service controller.
    services = groups[0].get("service-node", [])
    bindings = [ports[item["name"]] for item in app.get("service-interface", []) if item["enabled"]]
    if len(services) != 1 or len(bindings) != 1 or bindings[0].get("enabled") is not True:
        issues.add("appqoe-node-local-handoff-incomplete")
        return
    address = ip_address(services[0])
    if str(address) in _ethernet_addresses(ports):
        issues.add("appqoe-private-service-address-reused-on-ethernet")
    gateways = [ip_interface(prefix) for prefix in bindings[0].get("address", [])]
    if not any(
        address in gw.network
        and address != gw.ip
        and not (
            gw.version == 4
            and gw.network.prefixlen < 31
            and address in (gw.network.network_address, gw.network.broadcast_address)
        )
        for gw in gateways
    ):
        issues.add("appqoe-node-local-handoff-unresolved")


def check_cluster(controller: str, nodes: list[str]) -> ClusterCheck:
    """Require a one-to-one match. Return only counts and static review reasons."""
    if not isinstance(nodes, list) or not 1 <= len(nodes) <= 64:
        raise ConfigError("Supply one to 64 AppQoE service nodes")
    issues = set()
    reviews = {"appqoe-manager-deployment-and-live-optimization-review-required"}
    expected, matched = set(), set()
    try:
        app, identity, ports = _device(controller, issues, reviews)
        expected = _controller(app, ports, issues)
        systems = {identity.get("system-ip")}
        for text in nodes:
            node, peer, interfaces = _device(text, issues, reviews)
            if peer.get("site-id") != identity.get("site-id"):
                issues.add("appqoe-cluster-site-mismatch")
            if peer.get("system-ip") in systems:
                issues.add("appqoe-duplicate-system-ip")
            systems.add(peer.get("system-ip"))
            _node(node, interfaces, issues)
            # The documented external node uses an Ethernet interface in VPN 0.
            matches = [ip for ip in _ethernet_addresses(interfaces) if ip in expected]
            if len(matches) != 1:
                issues.add("appqoe-node-ethernet-address-unresolved")
            elif matches[0] in matched:
                issues.add("appqoe-duplicate-node-address")
            else:
                matched.add(matches[0])
        if matched != expected:
            issues.add("appqoe-configured-node-missing")
    except (ConfigError, TypeError, ValueError, KeyError, IndexError, RecursionError):
        issues.add("appqoe-invalid-or-incomplete-input")
    return ClusterCheck(
        not issues, len(expected), len(matched), tuple(sorted(issues)), tuple(sorted(reviews))
    )
