"""Check ephemeral declarations offline. Never echo source text or execute an action."""

import re

from .capture_plan import parse_capture_plan, render_capture_plan
from .change_marker import parse_change_marker, render_change_marker
from .model import ConfigError

KINDS = ("capture-setup", "change-marker")
PROFILES = ("ios", "iosxe", "iosxe_sdwan", "nxos", "eos")
MAX_INPUT = 4096


def audit_operation(kind: str, profile: str, native: str) -> dict:
    if (
        kind not in KINDS
        or profile not in PROFILES
        or not isinstance(native, str)
        or not native.isascii()
        or len(native) > MAX_INPUT
        or not native
    ):
        raise ConfigError("Unsupported offline declaration")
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
    if (
        kind == "capture-setup"
        and profile == "iosxe"
        and not re.fullmatch(r"[A-Za-z0-9_]{1,8}", model["capture"]["name"])
    ):
        # The switch guide constrains names. Keep other documented dialects
        # readable and warn before assuming a command will create the point.
        reviews.append("iosxe-capture-name-length-and-characters-review-required")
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
