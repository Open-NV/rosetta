"""Compare two EOS leaves attached to the same explicit Ethernet segments."""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import lacp
from .switching import expand


@dataclass(frozen=True)
class Segment:
    route_target: str
    redundancy: str
    election: tuple[bool, bool]
    actor: tuple[str, int | None] | None
    service: tuple


@dataclass(frozen=True)
class Endpoint:
    segments: dict[str, Segment]


def _actor(name, port, groups, system, issues):
    bundle = lacp.aggregate_id(name)
    if bundle is None:
        if "channel-group" in port:
            issues.add("eos-esi-segment-on-bundle-member")
        return None
    members = groups.get(bundle, [])
    if not members or any(
        not re.fullmatch(r"ethernet[1-9][0-9]*(?:/[0-9]+){0,2}", member)
        or cfg.get("enabled") is not True
        or cfg.get("routed") is True
        or cfg.keys() & {"address", "vrf", "dot1q", "aggregate-id"}
        or cfg["channel-group"]["mode"] != "active"
        for member, cfg in members
    ):
        issues.add("insufficient-active-lacp-members")
    actor = port.get("lacp", {}).get("system-id")
    if not actor:
        issues.add("eos-esi-lacp-system-id-missing")
    return ((actor or "").casefold(), system.get("lacp", {}).get("system-priority"))


def _service(port, vlans, vnis, issues):
    mode = port.get("mode")
    if mode == "trunk" and "trunk-allowed" in port:
        allowed = expand(port["trunk-allowed"])
    elif mode == "access" and "access-vlan" in port:
        allowed = {port["access-vlan"]}
    else:
        allowed = set()
    if not allowed or not allowed <= vlans:
        issues.add("eos-esi-service-vlans-incomplete")
    if vnis and not allowed <= vnis.keys():
        issues.add("eos-esi-vni-bindings-incomplete")
    return (
        mode,
        {vlan: vnis.get(vlan) for vlan in allowed},
        port.get("native-vlan"),
        port.get("mtu"),
    )


def endpoint(device, issues):
    """Require a complete service on each port, independent of local port numbers."""
    if "multi-chassis" in device:
        issues.add("eos-esi-mlag-combination-outside-profile")
    fabric = device["eos-vxlan"]
    vlans = {vlan["vlan-id"] for vlan in device.get("vlans", {}).get("vlan", [])}
    vnis = {
        binding["vlan"]: binding["vni"]
        for vti in fabric.get("vxlan-interface", [])
        for binding in vti.get("vlan-map", [])
    }
    system = device.get("system", {}).get("config", {})
    ports, groups = {}, {}
    for row in device.get("interfaces", {}).get("interface", []):
        name, port = row["name"].casefold(), row["config"]
        if name in ports:
            issues.add("ambiguous-interface-name")
        ports[name] = port
        if group := port.get("channel-group"):
            groups.setdefault(group["id"], []).append((name, port))
    segments = {}
    for es in fabric["ethernet-segment"]:
        name = es["interface"].casefold()
        port = ports.get(name, {})
        if port.get("enabled") is not True or port.get("routed") is True or "address" in port:
            issues.add("eos-esi-expected-enabled-switchport")
        actor = _actor(name, port, groups, system, issues)
        service = _service(port, vlans, vnis, issues)
        if "auto-lacp" in es:
            # A matching command cannot establish the remote system MAC or LACP key.
            issues.add("eos-esi-learned-identifier-required")
            continue
        identifier = es["identifier"].casefold()
        if identifier in {"0000:0000:0000:0000:0000", "ffff:ffff:ffff:ffff:ffff"}:
            issues.add("eos-esi-reserved-identifier")
        segments[identifier] = Segment(
            es["route-target-import"].casefold(),
            es.get("redundancy", "all-active"),
            ("df-preference" in es, "dont-preempt" in es),
            actor,
            service,
        )
    return Endpoint(segments)


def compare(left, right, issues):
    if not isinstance(left, Endpoint) or not isinstance(right, Endpoint):
        issues.add("eos-esi-mlag-peer-mismatch")
        return
    a, b = left.segments, right.segments
    if a.keys() != b.keys():
        issues.add("eos-esi-identifier-mismatch")
    for identifier in a.keys() & b.keys():
        first, second = a[identifier], b[identifier]
        if first.route_target != second.route_target:
            issues.add("eos-esi-import-target-mismatch")
        if first.redundancy != second.redundancy:
            issues.add("eos-esi-redundancy-mismatch")
        # Values may intentionally differ to prefer one leaf. Compare the policy.
        if first.election != second.election:
            issues.add("eos-esi-election-policy-mismatch")
        if first.actor != second.actor:
            issues.add("eos-esi-lacp-actor-mismatch")
        if first.service != second.service:
            issues.add("eos-esi-service-mismatch")
