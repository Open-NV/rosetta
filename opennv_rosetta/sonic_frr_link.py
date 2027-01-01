"""Offline pair checks for selected SONiC split-FRR peer interfaces.

These checks compare configuration text only; they do not establish runtime,
platform, or forwarding behavior.
"""

from __future__ import annotations

from .frr_split import FrrSplitConfig, _valid_interface, parse_frr_split
from .model import ConfigError


def _invalid() -> ConfigError:
    return ConfigError("Invalid SONiC FRR link check arguments")


def _parse(text: object) -> FrrSplitConfig:
    if not isinstance(text, str):
        raise _invalid()
    return parse_frr_split(text)


def _ospf6(left: FrrSplitConfig, right: FrrSplitConfig, li: str, ri: str) -> set[str]:
    issues: set[str] = set()
    lmap = {item.name: item for item in left.ospf6_interfaces}
    rmap = {item.name: item for item in right.ospf6_interfaces}
    a, b = lmap.get(li), rmap.get(ri)
    if a is None or b is None:
        issues.add("interface_not_found")
        return issues
    if a.passive != b.passive:
        issues.add("passive_mismatch")
    elif a.passive:
        issues.add("both_passive")
    if left.ospf6_router is None or right.ospf6_router is None:
        issues.add("router_id_unresolved")
    elif left.ospf6_router.router_id == right.ospf6_router.router_id:
        issues.add("router_id_duplicate")
    for field, mismatch, unresolved in (
        ("area", "area_mismatch", "area_unresolved"),
        ("network", "network_mismatch", "network_unresolved"),
    ):
        av, bv = getattr(a, field), getattr(b, field)
        if av is not None and bv is not None and av != bv:
            issues.add(mismatch)
        elif field == "area" and (av is None or bv is None):
            issues.add(unresolved)
        elif (av is None) != (bv is None):
            issues.add(unresolved)
    for field in ("hello_interval", "dead_interval"):
        av, bv = getattr(a, field), getattr(b, field)
        if av is not None and bv is not None and av != bv:
            issues.add(f"{field}_mismatch")
        elif (av is None) != (bv is None):
            issues.add("timer_unresolved")
    return issues


def _isis_levels(config: FrrSplitConfig) -> set[int] | None:
    router = config.isis_router
    if router is None:
        return None
    return {"level-1": {1}, "level-2-only": {2}, "level-1-2": {1, 2}}.get(router.level)


def _isis(config: FrrSplitConfig, li: str, ri: str, other: FrrSplitConfig) -> set[str]:
    issues: set[str] = set()
    lmap = {item.name: item for item in config.isis_interfaces}
    rmap = {item.name: item for item in other.isis_interfaces}
    a, b = lmap.get(li), rmap.get(ri)
    if a is None or b is None:
        issues.add("interface_not_found")
        return issues
    if a.passive != b.passive:
        issues.add("passive_mismatch")
    elif a.passive:
        issues.add("both_passive")
    if a.point_to_point != b.point_to_point:
        issues.add("point_to_point_mismatch")
    if config.isis_router is None or other.isis_router is None:
        issues.add("system_id_unresolved")
        issues.add("level_unresolved")
        issues.add("address_family_unresolved")
        return issues
    # The system ID is the six octets immediately before the NET's N-selector.
    left_net = config.isis_router.net.replace(".", "").upper()
    right_net = other.isis_router.net.replace(".", "").upper()
    if left_net[-14:-2] == right_net[-14:-2]:
        issues.add("system_id_duplicate")
    la, ra = _isis_levels(config), _isis_levels(other)
    if la is None or ra is None:
        issues.add("level_unresolved")
        shared: set[int] = set()
    else:
        shared = la & ra
        if not shared:
            issues.add("level_mismatch")
        if 1 in shared:
            # NET area is everything before the six-byte system ID and N-selector.
            if left_net[:-14] != right_net[:-14]:
                issues.add("area_mismatch")
    if (a.ipv4, a.ipv6) != (b.ipv4, b.ipv6):
        issues.add("address_family_mismatch")
    if config.isis_router.ipv6_unicast != other.isis_router.ipv6_unicast:
        issues.add("topology_mismatch")
    # A missing explicit IPv6 topology is not evidence that the effective topology
    # is disabled; report uncertainty only when IPv6 is enabled on a selected link.
    elif a.ipv6 and not config.isis_router.ipv6_unicast:
        issues.add("topology_unresolved")
    return issues


def check_link(
    protocol: str,
    left_text: str,
    left_interface: str,
    right_text: str,
    right_interface: str,
) -> dict[str, object]:
    """Compare selected OSPFv3 or IS-IS peer interfaces from FRR text."""
    if not isinstance(protocol, str) or protocol not in {"ospf6", "isis"}:
        raise _invalid()
    if (
        not isinstance(left_interface, str)
        or not _valid_interface(left_interface)
        or not isinstance(right_interface, str)
        or not _valid_interface(right_interface)
    ):
        raise _invalid()
    left, right = _parse(left_text), _parse(right_text)
    issues = (
        _ospf6(left, right, left_interface, right_interface)
        if protocol == "ospf6"
        else _isis(left, left_interface, right_interface, right)
    )
    return {
        "protocol": protocol,
        "passed_offline_checks": not issues,
        "issues": sorted(issues),
    }
