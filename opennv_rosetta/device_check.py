"""Offline full-device checks. Results omit configuration, paths and supplied identifiers."""

from __future__ import annotations

from dataclasses import dataclass

from . import sonic_paths, vyos_paths
from .model import PLATFORMS, ROOT, ConfigError
from .native import decode_json, inspect
from .parsers import parse
from .references import ReferenceIssue, check_references
from .render import normalized, translate
from .sonic_frr import check_ospf_template


@dataclass(frozen=True)
class InputCheck:
    statements: int
    round_trip: bool
    issues: tuple[str, ...]
    unresolved: tuple[ReferenceIssue, ...]

    @property
    def passed(self):
        return self.round_trip and not self.issues and not self.unresolved


@dataclass(frozen=True)
class DeviceCheck:
    platform: str
    candidate: InputCheck
    readback: InputCheck | None
    comparison: str
    passed_offline_checks: bool


def _check(profile, text, implicit_vrfs):
    count = 0
    issues = set()
    try:
        count = len(inspect(profile, text).statements)
        candidate = parse(profile, text)
        if not count or not candidate[ROOT]:
            return InputCheck(count, False, ("empty-configuration",), ()), None
        rendered = translate(profile, candidate)
        intent = normalized(candidate)
        if normalized(parse(profile, rendered)) != intent:
            return InputCheck(count, False, ("projection-mismatch",), ()), None
        unresolved = check_references(candidate, implicit_vrfs=implicit_vrfs)
    except (ConfigError, TypeError, ValueError, KeyError, IndexError, RecursionError):
        return InputCheck(count, False, ("invalid-or-unsupported-configuration",), ()), None

    device = candidate[ROOT]
    if profile == "eos" and "static-fdb" in device:
        ports = {entry["interface"] for entry in device["static-fdb"]["entry"]}
        for row in device["interfaces"]["interface"]:
            cfg = row["config"]
            if row["name"] in ports and (cfg.get("routed") is not False or "mode" not in cfg):
                issues.add("eos-fdb-port-state-unverified")
    if "ios-netconf" in device.get("system", {}).get("config", {}):
        issues.add("ios-netconf-access-review-required")
    if "console" in device:
        issues.add("console-access-review-required")
    aaa = device.get("aaa-servers", {})
    if aaa.get("enabled") or aaa.get("method-list"):
        # The profile cannot establish console recovery or live AAA policy.
        issues.add("aaa-access-review-required")
    access = device.get("local-access", {})
    if access.get("account-privilege") or access.get("operator-membership"):
        issues.add("incomplete-account-metadata")
    if profile == "vyos":
        for instance in device.get("multicast", {}).get("multicast-instance", []):
            for link in instance.get("multicast-link", []):
                if "response-milliseconds" in link:
                    issues.add("vyos-mld-response-time-commit-risk")
                if "last-member-milliseconds" in link:
                    issues.add("vyos-mld-last-member-conversion-unverified")
        if not vyos_paths.validate(text).valid or not vyos_paths.validate(rendered).valid:
            issues.add("vyos-unverified-path")
    if profile == "sonic":
        for source in (text, rendered):
            try:
                paths = sonic_paths.validate(source)
            except ConfigError:
                issues.add("sonic-invalid-shape")
                continue
            if paths.unverified_tables or paths.unverified_fields:
                issues.add("sonic-unverified-path")
            if paths.invalid_fields:
                issues.add("sonic-invalid-value")
        if any("OSPF" in table.upper() for table in decode_json(text)):
            try:
                issues.update(check_ospf_template(text)["issues"])
            except (ConfigError, KeyError, IndexError, TypeError):
                issues.add("sonic-ospf-unverified")
        nat = device.get("nat44", {})
        if nat.get("binding"):
            issues.add("sonic-unfiltered-nat-binding")
        if (nat.get("static-mapping") or nat.get("binding")) and nat.get("timeouts", {}).get(
            "admin-mode"
        ) != "enabled":
            issues.add("sonic-nat-activation-unconfirmed")
    return InputCheck(count, True, tuple(sorted(issues)), unresolved), intent


def check_device(
    platform: str, text: str, *, readback: str | None = None, implicit_vrfs: tuple[str, ...] = ()
) -> DeviceCheck:
    """Check the supplied native configuration and optionally compare complete native readback.

    Typed equivalence permits canonical spellings, format changes and supported
    representation normalization. No device is contacted and no state is inferred.
    """
    if platform not in PLATFORMS:
        raise ConfigError("Unknown platform")
    if not isinstance(implicit_vrfs, tuple) or any(
        not isinstance(v, str) or not v for v in implicit_vrfs
    ):
        raise ConfigError("Invalid implicit VRF names")
    desired, left = _check(platform, text, implicit_vrfs)
    observed = None
    comparison = "not-requested"
    passed = desired.passed
    if readback is not None:
        observed, right = _check(platform, readback, implicit_vrfs)
        if left is None or right is None:
            comparison = "unavailable"
        elif left != right:
            comparison = "different"
        elif text == readback:
            comparison = "identical"
        else:
            comparison = "equivalent-model"
        passed = passed and observed.passed and comparison in {"identical", "equivalent-model"}
    return DeviceCheck(platform, desired, observed, comparison, passed)
