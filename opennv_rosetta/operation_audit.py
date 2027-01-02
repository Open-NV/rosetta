"""Check ephemeral declarations offline. Never echo source text or execute an action."""

import re

from .capture_plan import parse_capture_plan, render_capture_plan
from .change_marker import parse_change_marker, render_change_marker
from .model import ConfigError

KINDS = ("capture-setup", "change-marker", "monitor-traffic")
PROFILES = ("ios", "iosxe", "iosxe_sdwan", "nxos", "eos", "vyos")
MAX_INPUT = 4096


def audit_operation(
    kind: str, profile: str, native: str, *, configuration: str | None = None
) -> dict:
    if (
        kind not in KINDS
        or profile not in PROFILES
        or not isinstance(native, str)
        or not native.isascii()
        or len(native) > MAX_INPUT
        or not native
    ):
        raise ConfigError("Unsupported offline declaration")
    if kind == "monitor-traffic":
        from . import vyos_monitor_traffic as monitor

        if profile != "vyos":
            raise ConfigError("Expected a VyOS monitor procedure")
        candidate = monitor.parse(native)
        if monitor.parse(monitor.render(candidate)) != candidate:
            raise ConfigError("Unstable VyOS monitor operation")
        status = monitor.interface_status(candidate, configuration)
        data = candidate[monitor.ROOT]
        reviews = ["capture-authorization-and-stop-condition-review-required"]
        if status != "configured":
            reviews.append("capture-interface-" + status)
        if "save-path" in data:
            reviews.append("capture-file-storage-and-retention-review-required")
        if "unfiltered" in data:
            reviews.append("unfiltered-packet-capture-review-required")
        return {
            "platform": profile,
            "kind": kind,
            "round_trip": True,
            "deployment_blocked": True,
            "interface_status": status,
            "review_reasons": reviews,
        }
    if configuration is not None or profile == "vyos":
        raise ConfigError("Unexpected operation or configuration context")
    if kind == "capture-setup":
        parse, render = parse_capture_plan, render_capture_plan
        reviews = ["capture-authorization-filter-interface-and-memory-review-required"]
        if profile == "iosxe_sdwan":
            reviews.append("managed-target-and-release-review-required")
    else:
        parse, render = parse_change_marker, render_change_marker
        reviews = [
            "eos-session-name-ownership-and-lifetime-review-required"
            if profile == "eos"
            else "nxos-checkpoint-name-and-storage-review-required"
        ]
    model = parse(profile, native)
    if kind == "capture-setup" and profile in {"iosxe", "iosxe_sdwan"}:
        captures = model["captures"] if "captures" in model else [model["capture"]]
        if profile == "iosxe" and any(
            not re.fullmatch(r"[A-Za-z0-9_]{1,8}", point["name"]) for point in captures
        ):
            reviews.append("iosxe-capture-name-length-and-characters-review-required")
        if any("match" not in point for point in captures):
            reviews.append(
                "iosxe-capture-acl-binding-and-rules-review-required"
                if profile == "iosxe"
                else "managed-capture-filter-definition-review-required"
            )
        wide = {
            match["family"]
            for point in captures
            if (match := point.get("match"))
            and "protocol" not in match
            and (
                match["family"] == "any"
                or match["source"]["kind"] == match["destination"]["kind"] == "any"
            )
        }
        if wide & {"any", "mac"}:
            reviews.append("unfiltered-packet-capture-review-required")
        if wide & {"ipv4", "ipv6"}:
            reviews.append("capture-all-addresses-in-family-review-required")
    replay = render(profile, model)
    if parse(profile, replay) != model:
        raise ConfigError("Unstable offline declaration")
    return {
        "platform": profile,
        "kind": kind,
        "round_trip": True,
        "deployment_blocked": True,
        "review_reasons": reviews,
    }
