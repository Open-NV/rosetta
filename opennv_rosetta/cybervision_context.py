"""Offline Cyber Vision platform and release prerequisite checks."""

from __future__ import annotations

import re

from .model import ConfigError

_VERSION = re.compile(r"(?:0|[1-9][0-9]{0,3})(?:\.(?:0|[1-9][0-9]{0,3})){2,3}\Z")
_REVIEWED_TRAINS = ("20.15", "20.16", "20.18", "26.1", "26.2")
# This is Rosetta's reviewed release-train subset, not a claim that other trains
# are unsupported by Cisco. Unlisted trains fail closed until separately reviewed.
_MODELS = {
    "IR1101": ((20, 15, 1), False),
    "IR1821": ((20, 16, 1), False),
    "IR1831": ((20, 16, 1), False),
    "IR1833": ((20, 16, 1), False),
    "IR1835": ((20, 16, 1), False),
    "IR8340": ((26, 1, 1, 1), True),
}


def _version(value: object) -> tuple[int, ...]:
    if not isinstance(value, str) or not _VERSION.fullmatch(value):
        raise ConfigError("Invalid Cyber Vision release version")
    return tuple(int(component) for component in value.split("."))


def validate(context: object) -> dict:
    """Check documented model/release floors and monitoring-layer support.

    This is an offline prerequisite check. It cannot establish device identity,
    Manager/controller readiness, configuration acceptance, or traffic capture.
    """
    if not isinstance(context, dict) or set(context) != {
        "model",
        "control-components",
        "center",
        "monitoring",
    }:
        raise ConfigError("Invalid Cyber Vision context fields")

    model = context["model"]
    if not isinstance(model, str) or model not in _MODELS:
        raise ConfigError("Unsupported Cyber Vision model")
    floor, supports_layer2 = _MODELS[model]

    control = context["control-components"]
    control_version = _version(control)
    train = ".".join(control.split(".")[:2])
    if train not in _REVIEWED_TRAINS:
        raise ConfigError("Unrecognized Cyber Vision control-components release train")
    if control_version < floor:
        raise ConfigError("Control-components release is below the documented model floor")

    center = context["center"]
    center_version = _version(center)
    if center_version[0] != 5 or center_version < (5, 0, 0):
        raise ConfigError("Unsupported Cyber Vision Center release")

    monitoring = context["monitoring"]
    if not isinstance(monitoring, str) or monitoring not in {"layer-2", "layer-3", "both"}:
        raise ConfigError("Unsupported Cyber Vision monitoring layer")
    if monitoring in {"layer-2", "both"} and not supports_layer2:
        raise ConfigError("Layer 2 monitoring is documented only for IR8340")

    checks = [
        "verify-manager-device-model-and-release",
        "verify-center-reachability-and-feature-profile-preview",
        "verify-deployed-monitoring-session-and-captured-traffic",
    ]
    return {
        "model": model,
        "control-components-floor": ".".join(str(part) for part in floor),
        "control-components-train": train,
        "center-floor": "5.0.0",
        "monitoring": monitoring,
        "layer-2-supported": supports_layer2,
        "prerequisites-only": True,
        "controller-ready": False,
        "checks": checks,
    }
