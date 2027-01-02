"""Offline consistency checks for one IOS campus border and its control plane."""

from __future__ import annotations

from dataclasses import dataclass
from ipaddress import ip_interface, ip_network

from .ios_campus import global_loopbacks
from .model import ROOT
from .parsers import parse


@dataclass(frozen=True)
class CampusPairResult:
    passed_pair_checks: bool
    issues: tuple[str, ...]
    reviews: tuple[str, ...]
    compared: tuple[str, ...]


def _locators(fabric):
    return {
        locator["address"]
        for group in fabric.get("lisp-locator-set", [])
        for locator in group["campus-locator"]
    }


def _families(fabric):
    return {row["afi"]: row for row in fabric.get("lisp-address-family", [])}


def _site_prefixes(control):
    allowed = {}
    for site in control.get("campus-site", []):
        for item in site["campus-eid-prefix"]:
            allowed.setdefault(item["instance-id"], []).append(
                (ip_network(item["prefix"]), item.get("accept-more-specifics", False))
            )
    return allowed


def _covered(pool, allowed):
    return any(
        pool == parent or (more and pool.version == parent.version and pool.subnet_of(parent))
        for parent, more in allowed
    )


def _check_tables(device, tables, sites, issues):
    vrfs = {
        row["name"]: row["config"]
        for row in device.get("network-instances", {}).get("network-instance", [])
    }
    if not tables or {row["instance-id"] for row in tables} != set(sites):
        issues.add("ios-campus-instance-id")
    requested = set()
    for row in tables:
        table = row["table"]
        if table != "default" and table not in vrfs:
            issues.add("ios-campus-vrf")
        for prefix in row["map-request-prefix"]:
            pool = ip_network(prefix)
            family = f"ipv{pool.version}"
            requested.add(family)
            if table in vrfs:
                config = vrfs[table]
                enabled = config.get(
                    "address-family", [] if config.get("ios-vrf-definition") else ["ipv4"]
                )
                if family not in enabled:
                    issues.add("ios-campus-vrf-address-family")
            if not _covered(pool, sites.get(row["instance-id"], [])):
                issues.add("ios-campus-pool-coverage")
    return requested


def _check_locators(device, fabric, issues):
    interfaces = device.get("interfaces", {}).get("interface", [])
    loops = global_loopbacks(interfaces)
    addresses = _locators(fabric)
    if not addresses or not addresses <= set().union(*loops.values()):
        issues.add("ios-campus-local-locator")
    return addresses, loops


def _check_sources(device, fabric, loops, locators, issues):
    ports = {
        row["name"]: row["config"] for row in device.get("interfaces", {}).get("interface", [])
    }
    sources = set()
    for row in fabric.get("campus-source", []):
        port = ports[row["name"]]
        bound = loops.get(row["source-locator"], set()) & locators
        if (
            not bound
            or port.get("enabled") is False
            or not any(ip_interface(address).version == 4 for address in port.get("address", []))
        ):
            issues.add("ios-campus-source-locator")
        sources.update(bound)
    if not sources:
        issues.add("ios-campus-source-locator")
    return sources


def check_campus_pair(border_text: str, control_text: str) -> CampusPairResult:
    """Compare a self-contained two-device example with no external resolvers."""
    border = parse("ios", border_text)[ROOT]
    control = parse("ios", control_text)[ROOT]
    edge = border.get("ios-campus-vxlan", {})
    server = control.get("ios-campus-vxlan", {})
    issues: set[str] = set()

    requested = _check_tables(
        border, edge.get("lisp-eid-table", []), _site_prefixes(server), issues
    )
    border_locators, loops = _check_locators(border, edge, issues)
    control_locators, _ = _check_locators(control, server, issues)
    if border_locators & control_locators:
        issues.add("ios-campus-local-locator")
    sources = _check_sources(border, edge, loops, border_locators, issues)

    clients, services = _families(edge), _families(server)
    if not requested or requested != clients.keys() or requested != services.keys():
        issues.add("ios-campus-address-family")
    if "campus-site" in edge:
        issues.add("ios-campus-border-role")
    if "lisp-eid-table" in server or "campus-source" in server:
        issues.add("ios-campus-control-role")
    for afi in requested:
        client, service = clients.get(afi, {}), services.get(afi, {})
        if not {"map-server", "map-resolver"} <= service.keys() or (
            {"proxy-etr", "proxy-itr", "itr-map-resolver"} & service.keys()
        ):
            issues.add("ios-campus-control-role")
        if not {"proxy-etr", "proxy-itr", "itr-map-resolver"} <= client.keys() or (
            {"map-server", "map-resolver"} & client.keys()
        ):
            issues.add("ios-campus-border-role")
        if client.get("proxy-itr") not in sources:
            issues.add("ios-campus-local-locator")
        if set(client.get("itr-map-resolver", [])) != control_locators:
            issues.add("ios-campus-resolver")

    return CampusPairResult(
        passed_pair_checks=not issues,
        issues=tuple(sorted(issues)),
        reviews=(
            "offline-configuration-only",
            "ios-campus-site-authentication-review-required",
            "fabric-forwarding-and-peer-state-unverified",
        ),
        compared=(
            "campus-roles",
            "campus-instance-ids",
            "eid-pool-coverage",
            "loopback-locator-bindings",
            "border-source-locator",
            "proxy-and-resolver-targets",
        ),
    )
