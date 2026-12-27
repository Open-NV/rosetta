"""Offline inspection of saved Catalyst SD-WAN Manager configuration previews."""

from dataclasses import dataclass

from .audit import AuditResult, audit
from .model import ROOT, ConfigError
from .native import decode_json
from .parsers import parse
from .render import normalized

PROFILE = "iosxe_sdwan"
REQUIRED = {"existingConfig", "newConfig"}
OPTIONAL = {"unsupportedParcels", "unsupportedFeatureTypes", "iOSConfigDeployFailure"}


@dataclass(frozen=True)
class ManagerPreview:
    """No native configurations, diagnostic strings, or model values leave this audit."""

    accepted: bool
    comparison: str
    findings: tuple[str, ...]
    existing: AuditResult | None
    proposed: AuditResult


def audit_preview(text: str) -> ManagerPreview:
    """Read a Manager configuration-group preview response without contacting Manager."""
    if not isinstance(text, str):
        raise ConfigError("Expected a JSON preview response")
    data = decode_json(text)
    if (
        not isinstance(data, dict)
        or not REQUIRED <= data.keys()
        or data.keys() - REQUIRED - OPTIONAL
    ):
        raise ConfigError("Unexpected Manager preview response fields")
    if any(not isinstance(data[k], str) for k in REQUIRED):
        raise ConfigError("Expected existing and proposed CLI text")
    issues = []
    for key, issue in (
        ("unsupportedParcels", "unsupported-parcels"),
        ("unsupportedFeatureTypes", "unsupported-feature-types"),
    ):
        items = data.get(key, [])
        if not isinstance(items, list) or (
            key == "unsupportedParcels" and any(not isinstance(x, dict) for x in items)
        ):
            raise ConfigError("Unexpected Manager unsupported-feature response")
        if items:
            issues.append(issue)
    failure = data.get("iOSConfigDeployFailure", "")
    if not isinstance(failure, str):
        raise ConfigError("Unexpected Manager deployment diagnostic type")
    if failure:
        issues.append("deployment-error")
    old = data["existingConfig"]
    new = data["newConfig"]
    existing = audit(PROFILE, old) if old.strip() else None
    proposed = audit(PROFILE, new)
    for label, result in (("existing", existing), ("proposed", proposed)):
        if result is None:
            continue
        if not result.accepted:
            issues.append(f"{label}-{result.input_status}")
        elif (
            not result.statement_count
            or not parse(PROFILE, old if label == "existing" else new)[ROOT]
        ):
            issues.append(f"{label}-empty")
    comparison = "unavailable"
    if not issues:
        if existing is None:
            comparison = "no-baseline"
        elif normalized(parse(PROFILE, old)) == normalized(parse(PROFILE, new)):
            comparison = "equal"
        else:
            comparison = "different"
    return ManagerPreview(not issues, comparison, tuple(issues), existing, proposed)
