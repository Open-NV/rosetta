"""Offline inspection of saved Catalyst SD-WAN Manager configuration previews."""

from dataclasses import dataclass

from .audit import AuditResult, _managed_urpf, audit
from .model import ROOT, ConfigError
from .native import decode_json, inspect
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


@dataclass(frozen=True)
class ManagerReadbacks:
    """A comparison of the two saved views, without native text or device identifiers."""

    accepted: bool
    preview: ManagerPreview
    sdwan_running: str
    running: str
    views_agree: bool | None
    findings: tuple[str, ...]


def _configuration(text):
    result = audit(PROFILE, text)
    if result.accepted and result.statement_count:
        candidate = parse(PROFILE, text)
        if candidate[ROOT]:
            return result, normalized(candidate)
    return result, None


def _preview(text):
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
    existing, baseline = _configuration(old) if old.strip() else (None, None)
    proposed, target = _configuration(new)
    for label, result, model in (("existing", existing, baseline), ("proposed", proposed, target)):
        if result is not None and model is None:
            issues.append(f"{label}-{result.input_status if not result.accepted else 'empty'}")
    comparison = "unavailable"
    if not issues:
        if existing is None:
            comparison = "no-baseline"
        elif baseline == target:
            comparison = "equal"
        else:
            comparison = "different"
    report = ManagerPreview(not issues, comparison, tuple(issues), existing, proposed)
    return report, baseline, target, new


def audit_preview(text: str) -> ManagerPreview:
    """Read a Manager configuration-group preview response without contacting Manager."""
    return _preview(text)[0]


def _urpf_lines(text):
    # Compare literal interface/command pairs only. Never reinterpret as standalone XE.
    return {
        (s.parents[0], s.command) for s in inspect(PROFILE, text).statements if _managed_urpf(s)
    }


def _local_acl_changes(target, observed):
    """Compare normalized local filters without including any user values in reports."""

    def bindings(wan):
        result = {}
        for port in wan.get("transport", {}).values():
            for group in port.get("local-access-group", {}).values():
                key = (port["name"], group["family"], group["name"])
                result.setdefault(key, set()).add(group["direction"])
        return result

    want = target[ROOT].get("sd-wan", {})
    have = observed[ROOT].get("sd-wan", {})
    before, after = bindings(want), bindings(have)
    changes = set()
    for key in before.keys() | after.keys():
        family = key[1]
        expected, actual = before.get(key, set()), after.get(key, set())
        if expected - actual and actual - expected:
            changes.add(f"{family}-acl-direction-changed")
        elif expected - actual:
            changes.add(f"{family}-acl-binding-missing")
        elif actual - expected:
            changes.add(f"{family}-acl-binding-unexpected")

    for family, kind in (("ipv4", "access-list"), ("ipv6", "ipv6-access-list")):
        planned = want.get("managed-policy", {}).get(kind, {})
        saved = have.get("managed-policy", {}).get(kind, {})
        if planned.keys() != saved.keys():
            changes.add(f"{family}-acl-definitions-changed")
        for key in planned.keys() & saved.keys():
            left, right = planned[key], saved[key]
            if left.get("default-action") != right.get("default-action"):
                changes.add(f"{family}-acl-default-changed")
            a, b = left["policy-sequence"], right["policy-sequence"]
            if a.keys() != b.keys():
                changes.add(f"{family}-acl-sequences-changed")
            for number in a.keys() & b.keys():
                x, y = a[number], b[number]
                if x["action"] != y["action"]:
                    changes.add(f"{family}-acl-action-changed")
                for field in x["match"].keys() | y["match"].keys():
                    if x["match"].get(field) != y["match"].get(field):
                        label = "port" if field in {"source-port", "destination-port"} else "match"
                        changes.add(f"{family}-acl-{label}-changed")
    return sorted(changes)


def audit_readbacks(text: str, sdwan_running: str, running: str) -> ManagerReadbacks:
    """Compare like-for-like saved snippets from the same managed device and change."""
    preview, baseline, target, proposed = _preview(text)
    findings = list(preview.findings)
    planned = (
        _urpf_lines(proposed)
        if "managed-urpf-check-device-readback" in preview.proposed.issues
        else set()
    )

    def compare(label, native):
        result, model = _configuration(native)
        if planned and result.input_status != "invalid" and planned - _urpf_lines(native):
            findings.append(f"{label}-urpf-line-not-found")
        if model is None:
            status = result.input_status if not result.accepted else "empty"
        elif target is None:
            status = "unavailable"
        elif model == target:
            return "matches-proposal", model
        elif model == baseline:
            status = "matches-baseline"
        else:
            status = "different"
        findings.append(f"{label}-{status}")
        if model is not None and target is not None:
            findings.extend(f"{label}-{change}" for change in _local_acl_changes(target, model))
        return status, model

    sdwan_status, left = compare("sdwan-running", sdwan_running)
    running_status, right = compare("running", running)
    agree = left == right if left is not None and right is not None else None
    if agree is False:
        findings.append("device-views-disagree")
    return ManagerReadbacks(
        not findings, preview, sdwan_status, running_status, agree, tuple(findings)
    )
