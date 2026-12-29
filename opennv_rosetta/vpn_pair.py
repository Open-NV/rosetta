"""Offline route-target intent comparison for two VRF configurations."""

from __future__ import annotations

from dataclasses import dataclass

from .model import ROOT, ConfigError
from .parsers import parse

SUPPORTED_PROFILES = {"ios", "iosxe", "iosxr", "nxos", "eos", "vyos"}
FAMILIES = {"ipv4", "ipv6", "vrf"}
EXPECTATIONS = {"bidirectional", "isolated", "left-to-right", "right-to-left"}


@dataclass(frozen=True)
class VpnPairResult:
    passed_pair_checks: bool
    issues: tuple[str, ...]
    reviews: tuple[str, ...]
    expected: str
    observed: tuple[str, ...]


def _target_values(
    profile: str, target_set: dict | None, family: str
) -> tuple[set[str], set[str], bool, bool, bool]:
    """Return explicitly exported and imported RT values for the requested family."""
    if not isinstance(target_set, dict) or target_set.get("profile") != profile:
        raise ConfigError("Invalid VPN target scope")
    if any(row["family"] == family for row in target_set.get("stitching-target-set", [])):
        raise ConfigError("The VPN pair check cannot assess EVPN stitching targets")
    rows = target_set.get("target-set")
    if not isinstance(rows, list):
        raise ConfigError("Invalid VPN target entries")
    if not rows:
        raise ConfigError("Empty VPN target entries")
    exports: set[str] = set()
    imports: set[str] = set()
    family_seen = False
    export_seen = False
    import_seen = False
    for row in rows:
        if not isinstance(row, dict):
            raise ConfigError("Invalid VPN target entry")
        row_family = row.get("family")
        direction = row.get("direction")
        values = row.get("value")
        if row_family not in FAMILIES or direction not in {"import", "export", "both"}:
            raise ConfigError("Invalid VPN target entry")
        if (
            not isinstance(values, list)
            or not values
            or any(not isinstance(value, str) or not value for value in values)
        ):
            raise ConfigError("Invalid VPN target values")
        selected_family = row_family == family or (
            profile == "ios" and family == "ipv4" and row_family == "vrf"
        )
        if not selected_family:
            continue
        family_seen = True
        if direction in {"export", "both"}:
            export_seen = True
            exports.update(values)
        if direction in {"import", "both"}:
            import_seen = True
            imports.update(values)
    return exports, imports, family_seen, export_seen, import_seen


def compare_vpn_target_sets(
    left_profile: str,
    left_target_set: dict | None,
    right_profile: str,
    right_target_set: dict | None,
    *,
    family: str = "ipv4",
    expected: str = "bidirectional",
) -> VpnPairResult:
    """Compare explicit route-target intersections without returning target values."""
    issues: set[str] = set()
    reviews: set[str] = {
        "route-target-intent-only",
        "route-import-does-not-prove-route-presence-or-forwarding",
    }
    if not isinstance(expected, str) or expected not in EXPECTATIONS:
        return VpnPairResult(False, ("expectation-invalid",), tuple(sorted(reviews)), "", ())
    if not isinstance(family, str) or family not in FAMILIES:
        return VpnPairResult(False, ("family-invalid",), tuple(sorted(reviews)), expected, ())
    if not isinstance(left_profile, str) or not isinstance(right_profile, str):
        return VpnPairResult(False, ("profile-unsupported",), tuple(sorted(reviews)), expected, ())
    if left_profile not in SUPPORTED_PROFILES or right_profile not in SUPPORTED_PROFILES:
        return VpnPairResult(False, ("profile-unsupported",), tuple(sorted(reviews)), expected, ())
    if family == "vrf" and (left_profile != "ios" or right_profile != "ios"):
        return VpnPairResult(
            False, ("family-profile-mismatch",), tuple(sorted(reviews)), expected, ()
        )
    try:
        left_export, left_import, left_family_seen, left_export_seen, left_import_seen = (
            _target_values(left_profile, left_target_set, family)
        )
    except (ConfigError, TypeError, ValueError, KeyError, RecursionError):
        issues.add("left-target-scope-invalid-or-absent")
        left_export, left_import, left_family_seen = set(), set(), False
        left_export_seen = left_import_seen = False
    try:
        right_export, right_import, right_family_seen, right_export_seen, right_import_seen = (
            _target_values(right_profile, right_target_set, family)
        )
    except (ConfigError, TypeError, ValueError, KeyError, RecursionError):
        issues.add("right-target-scope-invalid-or-absent")
        right_export, right_import, right_family_seen = set(), set(), False
        right_export_seen = right_import_seen = False

    if not left_family_seen and "left-target-scope-invalid-or-absent" not in issues:
        issues.add("left-target-family-absent")
    if not right_family_seen and "right-target-scope-invalid-or-absent" not in issues:
        issues.add("right-target-family-absent")
    for side, export_seen, import_seen in (
        ("left", left_export_seen, left_import_seen),
        ("right", right_export_seen, right_import_seen),
    ):
        if not export_seen:
            reviews.add(side + "-export-policy-absent")
        if not import_seen:
            reviews.add(side + "-import-policy-absent")

    observed: set[str] = set()
    if left_export & right_import:
        observed.add("left-to-right")
    if right_export & left_import:
        observed.add("right-to-left")
    expected_directions = {
        "bidirectional": {"left-to-right", "right-to-left"},
        "isolated": set(),
        "left-to-right": {"left-to-right"},
        "right-to-left": {"right-to-left"},
    }[expected]
    if observed != expected_directions:
        if expected_directions - observed:
            issues.add("expected-direction-missing")
        if observed - expected_directions:
            issues.add("unexpected-direction-present")
    if expected == "isolated" and not all(
        (left_export_seen, left_import_seen, right_export_seen, right_import_seen)
    ):
        issues.add("isolation-policy-incomplete")
    if left_profile != right_profile:
        reviews.add("cross-profile-route-target-semantics-unverified")
    return VpnPairResult(
        not issues,
        tuple(sorted(issues)),
        tuple(sorted(reviews)),
        expected,
        tuple(sorted(observed)),
    )


def _target_set(device: dict, profile: str, vrf: str) -> dict | None:
    if profile == "vyos":
        instances = device.get("network-instances", {}).get("network-instance", [])
        if not any(row["name"] == vrf and "table" in row["config"] for row in instances):
            return None
        sets = []
        for row in device.get("vyos-vpn", {}).get("vpn-family", []):
            if row["vrf"] != vrf:
                continue
            for direction in ("import", "export"):
                values = row.get("route-target-" + direction)
                enabled = row.get(direction + "-vpn")
                if bool(enabled) != bool(values):
                    raise ConfigError("Incomplete VPN action and route target")
                if values:
                    sets.append(
                        {
                            "family": row["family"].removesuffix("-unicast"),
                            "direction": direction,
                            "value": values,
                        }
                    )
        return {"profile": profile, "target-set": sets} if sets else None
    if profile == "eos":
        rows = device.get("routing", {}).get("bgp", {}).get("vpn-instance", [])
        field = "vrf"
        target_parent = "self"
    else:
        rows = device.get("network-instances", {}).get("network-instance", [])
        field = "name"
        target_parent = "config"
    if not isinstance(rows, list):
        return None
    matches = [row for row in rows if isinstance(row, dict) and row.get(field) == vrf]
    if len(matches) != 1:
        return None
    parent = matches[0] if target_parent == "self" else matches[0].get(target_parent)
    return parent.get("vpn-targets") if isinstance(parent, dict) else None


def check_vpn_pair(
    left_profile: str,
    left_native: str,
    left_vrf: str,
    right_profile: str,
    right_native: str,
    right_vrf: str,
    *,
    family: str = "ipv4",
    expected: str = "bidirectional",
) -> VpnPairResult:
    """Parse two candidates and compare only their selected VRF RT policy."""
    if not isinstance(expected, str) or expected not in EXPECTATIONS:
        return VpnPairResult(False, ("expectation-invalid",), (), "", ())
    base_reviews = {
        "route-target-intent-only",
        "route-import-does-not-prove-route-presence-or-forwarding",
    }
    if not isinstance(left_vrf, str) or not isinstance(right_vrf, str):
        return VpnPairResult(
            False, ("vrf-selector-invalid",), tuple(sorted(base_reviews)), expected, ()
        )
    if not isinstance(left_native, str) or not isinstance(right_native, str):
        return VpnPairResult(
            False, ("candidate-invalid-or-ambiguous",), tuple(sorted(base_reviews)), expected, ()
        )
    try:
        left_device = parse(left_profile, left_native)[ROOT]
        right_device = parse(right_profile, right_native)[ROOT]
        left_targets = _target_set(left_device, left_profile, left_vrf)
        right_targets = _target_set(right_device, right_profile, right_vrf)
    except (ConfigError, TypeError, ValueError, KeyError, IndexError, RecursionError):
        return VpnPairResult(
            False,
            ("candidate-invalid-or-ambiguous",),
            tuple(sorted(base_reviews)),
            expected if expected in EXPECTATIONS else "",
            (),
        )
    return compare_vpn_target_sets(
        left_profile,
        left_targets,
        right_profile,
        right_targets,
        family=family,
        expected=expected,
    )
