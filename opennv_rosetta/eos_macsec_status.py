"""Compare EOS MACsec intent with two saved status samples without identifying ports."""

from __future__ import annotations

import re

from .model import ROOT, ConfigError
from .parsers import parse

_FIELDS = {
    "Active Profiles": "active-profiles",
    "Data Delay Protection": "data-delay-protection",
    "FIPS Mode": "fips-mode",
    "Secured Interfaces": "secured-interfaces",
    "License": "license",
}


def _bad():
    raise ConfigError("Expected a complete EOS MACsec status sample")


def parse_status(text: str) -> dict:
    """Read only the five switch-wide fields. Never preserve arbitrary output."""
    if not isinstance(text, str) or len(text) > 4096 or not text.isascii():
        _bad()
    result = {}
    for line in text.replace("\r\n", "\n").split("\n"):
        if not line.strip(" \t"):
            continue
        if any(ord(c) < 32 and c != "\t" or ord(c) == 127 for c in line):
            _bad()
        name, colon, value = line.strip().partition(":")
        key = _FIELDS.get(name.strip())
        if not colon or not key or key in result:
            _bad()
        value = value.strip().lower()
        if key in {"active-profiles", "secured-interfaces"}:
            if not re.fullmatch(r"0|[1-9][0-9]{0,5}", value):
                _bad()
            result[key] = int(value)
        elif key == "license":
            if value not in {
                "enabled",
                "disabled",
                "not required",
                "not applicable",
                "licensed",
                "unlicensed",
            }:
                _bad()
            result[key] = value
        elif value in {"yes", "no", "enabled", "disabled"}:
            result[key] = value in {"yes", "enabled"}
        else:
            _bad()
    if len(result) != len(_FIELDS):
        _bad()
    return result


def check(config: str, first: str, repeat: str) -> dict:
    """A count match cannot establish which link is secure or verify the license."""
    device = parse("eos", config)[ROOT]
    settings = device.get("macsec", {})
    profiles = {p["name"] for p in settings.get("policy", [])}
    ports = [
        row["config"]
        for row in device.get("interfaces", {}).get("interface", [])
        if "macsec" in row["config"]
    ]
    assigned = {port["macsec"]["policy"] for port in ports}
    if not settings and not ports:
        raise ConfigError("Expected EOS MACsec configuration")
    observations = [parse_status(sample) for sample in (first, repeat)]
    issues = set()
    if observations[0] != observations[1]:
        issues.add("status-changed-between-reads")
    if not ports:
        issues.add("no-macsec-port-bindings")
    if assigned - profiles:
        issues.add("missing-configuration-for-bound-profile")
    if any(cfg.get("enabled") is False for cfg in ports):
        issues.add("bound-interface-disabled")
    switch = settings.get("eos-global", {})
    if "license-reset" in switch:
        issues.add("license-removal-requested")
    for sample in observations:
        if sample["license"] not in {"enabled", "licensed"}:
            issues.add("license-not-confirmed-enabled")
        if switch.get("fips-restrictions") and not sample["fips-mode"]:
            issues.add("requested-fips-mode-not-observed")
        if sample["secured-interfaces"] != len(ports):
            issues.add("secured-interface-count-mismatch")
        if sample["active-profiles"] != len(assigned):
            issues.add("active-profile-count-mismatch")
    return {
        "configured_profiles": len(profiles),
        "bound_profiles": len(assigned),
        "bound_interfaces": len(ports),
        "observations": observations,
        "issues": sorted(issues),
        "consistent": not issues,
        "entitlement_verified": False,
        "per_port_protection_verified": False,
        "traffic_verified": False,
    }
