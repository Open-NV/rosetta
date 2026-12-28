"""Offline pair checks for explicit managed IOS XE Catalyst SD-WAN firewall HA."""

from __future__ import annotations

from dataclasses import dataclass

from . import managed_ha
from .model import ROOT, ConfigError
from .parsers import parse
from .references import check_references

PROFILE = "iosxe_sdwan"
REVIEW = (
    "controller-deployment-not-tested",
    "forwarding-and-failover-not-tested",
    "verify-vpn-tracker-and-interface-definitions",
    "peer-platform-and-live-interface-mapping-not-verified",
    "rii-topology-coverage-not-checked",
    "tracker-definitions-not-checked",
)
TOPOLOGY_REVIEW = (
    "controller-deployment-not-tested",
    "forwarding-and-failover-not-tested",
    "verify-vpn-tracker-and-interface-definitions",
    "peer-platform-and-live-interface-mapping-not-verified",
    "rii-live-interface-mapping-not-verified",
    "tracker-live-state-not-verified",
)


@dataclass(frozen=True)
class ManagedHaPairResult:
    passed_pair_checks: bool
    issues: tuple[str, ...]
    reviews: tuple[str, ...]


def _invalid(side: str) -> ManagedHaPairResult:
    return ManagedHaPairResult(False, (f"{side}-configuration-invalid-or-incomplete",), REVIEW)


def _endpoint(text: str):
    tree = parse(PROFILE, text)
    ports = {
        item["name"]: item["config"]
        for item in tree[ROOT].get("interfaces", {}).get("interface", [])
    }
    data = tree[ROOT].get("managed-ha")
    if not isinstance(data, dict):
        raise ConfigError("Managed HA configuration is missing")
    groups = data.get("group")
    if not isinstance(groups, list) or not groups:
        raise ConfigError("Managed HA groups are missing")
    normalized = {}
    track_enable_ids = set()
    trackers = {}
    for row in groups:
        group_id = row.get("id")
        required = {
            "init-role",
            "control",
            "data-interface",
            "vpn",
            "track",
            "track-enable",
            "asymmetric-routing-interface",
            "always-divert",
        }
        if (
            not required <= row.keys()
            or not row["vpn"]
            or not row["track"]
            or not row["asymmetric-routing-interface"]
        ):
            raise ConfigError("Managed HA group is incomplete")
        if row["always-divert"] is not True:
            raise ConfigError("Managed HA peer diversion is not explicit")
        if row["track-enable"] in track_enable_ids:
            raise ConfigError("Managed HA track-enable identifiers are not distinct")
        track_enable_ids.add(row["track-enable"])
        for item in row["track"]:
            prior = trackers.setdefault(str(item["id"]), item["name"])
            if prior != item["name"]:
                raise ConfigError("Conflicting managed HA tracker references")
        normalized[group_id] = {
            "role": row["init-role"],
            "protocol": row["control"]["protocol"],
            "control": row["control"]["interface"],
            "data": row["data-interface"],
            "vpn": frozenset(row["vpn"]),
            "tracks": frozenset((item["id"], item["name"]) for item in row["track"]),
            "track-enable": row["track-enable"],
            "preempt": row.get("preempt", False),
            "path-optimization": row.get("path-optimization", False),
            "asymmetric": frozenset(row["asymmetric-routing-interface"]),
            "always-divert": row["always-divert"],
        }
    rii = data.get("rii")
    if not isinstance(rii, list) or not rii:
        raise ConfigError("Managed HA RII bindings are missing")
    rii_map = {item["interface"]: item["id"] for item in rii}
    involved = set(rii_map)
    for group in normalized.values():
        involved.update((group["control"], group["data"], *group["asymmetric"]))
    if check_references(tree):
        raise ConfigError("Unresolved HA configuration references")
    if any(ports.get(name, {}).get("enabled") is not True for name in involved):
        raise ConfigError("Disabled HA interface")
    return normalized, rii_map, trackers


def _topology(value):
    if not isinstance(value, dict) or set(value) != {"rii", "trackers"}:
        raise ConfigError("Invalid managed HA topology inventory")
    rii, trackers = value["rii"], value["trackers"]
    if not isinstance(rii, dict) or not rii:
        raise ConfigError("Invalid managed HA RII inventory")
    if not isinstance(trackers, dict) or not trackers:
        raise ConfigError("Invalid managed HA tracker inventory")
    for name, number in rii.items():
        if not isinstance(name, str) or not managed_ha.ETHERNET.fullmatch(name):
            raise ConfigError("Invalid managed HA RII interface inventory")
        if type(number) is not int or not 1 <= number <= 65535:
            raise ConfigError("Invalid managed HA RII identifier inventory")
    if len(set(rii.values())) != len(rii):
        raise ConfigError("Duplicate managed HA RII identifier inventory")
    for number, name in trackers.items():
        if (
            not isinstance(number, str)
            or not number.isascii()
            or not number.isdecimal()
            or number.startswith("0")
            or not 1 <= int(number) <= 65535
        ):
            raise ConfigError("Invalid managed HA tracker identifier inventory")
        if not isinstance(name, str) or not managed_ha.TRACKER.fullmatch(name):
            raise ConfigError("Invalid managed HA tracker name inventory")
    return rii, trackers


def check_managed_ha_pair(left: str, right: str, *, topology=None) -> ManagedHaPairResult:
    """Compare HA intent and optionally exact caller-supplied topology inventory.

    Topology maps must enumerate each RII and tracker reference exactly. This
    checks configured intent only and does not establish live HA state.
    """
    review = REVIEW if topology is None else TOPOLOGY_REVIEW
    if not isinstance(left, str) or not isinstance(right, str):
        return ManagedHaPairResult(False, ("configuration-input-invalid",), review)
    expected = None
    if topology is not None:
        try:
            expected = _topology(topology)
        except (ConfigError, TypeError, ValueError, OverflowError):
            return ManagedHaPairResult(False, ("topology-inventory-invalid",), review)
    try:
        lhs_groups, lhs_rii, lhs_trackers = _endpoint(left)
    except (ConfigError, TypeError, ValueError, KeyError, IndexError, RecursionError):
        result = _invalid("left")
        return ManagedHaPairResult(result.passed_pair_checks, result.issues, review)
    try:
        rhs_groups, rhs_rii, rhs_trackers = _endpoint(right)
    except (ConfigError, TypeError, ValueError, KeyError, IndexError, RecursionError):
        result = _invalid("right")
        return ManagedHaPairResult(result.passed_pair_checks, result.issues, review)

    issues: set[str] = set()
    if set(lhs_groups) != set(rhs_groups):
        issues.add("redundancy-group-set-mismatch")
    else:
        for group_id in sorted(lhs_groups):
            lhs, rhs = lhs_groups[group_id], rhs_groups[group_id]
            if lhs["vpn"] != rhs["vpn"]:
                issues.add("service-vpn-assignment-mismatch")
            if lhs["role"] == rhs["role"]:
                issues.add("group-roles-not-complementary")
            if lhs["control"] != rhs["control"] or lhs["data"] != rhs["data"]:
                issues.add("synchronization-interface-mismatch")
            if lhs["protocol"] != rhs["protocol"]:
                issues.add("control-protocol-mismatch")
            if lhs["tracks"] != rhs["tracks"] or lhs["track-enable"] != rhs["track-enable"]:
                issues.add("tracking-settings-mismatch")
            if any(
                lhs[key] != rhs[key]
                for key in ("preempt", "path-optimization", "asymmetric", "always-divert")
            ):
                issues.add("group-settings-mismatch")

    if lhs_rii != rhs_rii:
        issues.add("rii-mapping-mismatch")
    if expected is not None:
        expected_rii, expected_trackers = expected
        if lhs_rii != expected_rii:
            issues.add("left-rii-topology-mismatch")
        if rhs_rii != expected_rii:
            issues.add("right-rii-topology-mismatch")
        if lhs_trackers != expected_trackers:
            issues.add("left-tracker-inventory-mismatch")
        if rhs_trackers != expected_trackers:
            issues.add("right-tracker-inventory-mismatch")
    return ManagedHaPairResult(not issues, tuple(sorted(issues)), review)
