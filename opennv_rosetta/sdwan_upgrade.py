"""Strict offline plan for a documented managed Catalyst SD-WAN upgrade workflow.

This is a local planning representation, not a Cisco Manager API body and it
does not connect to, inspect, or change a device or Manager.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from .model import ConfigError

ROOT = "opennv-sdwan-upgrade:sdwan-upgrade"
PROFILE = "managed-iosxe-catalyst-sdwan-20.18-workflow"
_DEVICE_ID = re.compile(r"[a-zA-Z][a-zA-Z0-9_.-]{0,62}\Z")
_DEVICE_VERSION = re.compile(r"17\.([0-9]{1,2})\.([1-9][0-9]?)(a?)\Z", re.ASCII)
_MANAGER_VERSION = re.compile(r"20\.(18)\.([1-9][0-9]?)\Z", re.ASCII)


@dataclass(frozen=True)
class UpgradePlan:
    device_id: str
    manager_release: str
    device_release: str
    image_release: str
    action: str
    schedule: str


def _invalid() -> None:
    raise ConfigError("Invalid or unsupported managed Catalyst SD-WAN upgrade plan")


def _release(value: object, pattern: re.Pattern[str], minimum: tuple[int, int]) -> str:
    if not isinstance(value, str):
        _invalid()
    match = pattern.fullmatch(value)
    if match is None or len(value) > 16:
        _invalid()
    minor, patch = map(int, match.groups()[:2])
    if (minor, patch) < minimum or minor > 18 or patch > 99:
        _invalid()
    suffix = match.group(3) if pattern is _DEVICE_VERSION else ""
    if (minor, patch) in {(8, 1), (9, 1)} and suffix != "a":
        _invalid()
    return value


def _device_release_order(value: str) -> tuple[int, int]:
    match = _DEVICE_VERSION.fullmatch(value)
    if match is None:
        _invalid()
    return int(match.group(1)), int(match.group(2))


def parse_plan(value: Any) -> UpgradePlan:
    """Validate the exact offline plan shape and documented release boundary."""
    fields = {
        "profile",
        "device_mode",
        "platform_family",
        "device_id",
        "manager_release",
        "device_release",
        "image_release",
        "image_platform_family",
        "image_repository",
        "action",
        "schedule",
        "tloc_extension",
    }
    if not isinstance(value, dict) or set(value) != fields:
        _invalid()
    if (
        value["profile"] != PROFILE
        or value["device_mode"] != "controller"
        or value["platform_family"] != "c8000v"
        or value["image_platform_family"] != "c8000v"
        or not isinstance(value["image_repository"], str)
        or value["image_repository"] not in {"local", "remote-added"}
    ):
        _invalid()
    device_id = value["device_id"]
    if not isinstance(device_id, str) or not _DEVICE_ID.fullmatch(device_id):
        _invalid()
    manager = _release(value["manager_release"], _MANAGER_VERSION, (18, 1))
    device = _release(value["device_release"], _DEVICE_VERSION, (8, 1))
    image = _release(value["image_release"], _DEVICE_VERSION, (8, 1))
    action = value["action"]
    if not isinstance(action, str) or action not in {"download-only", "download-and-upgrade"}:
        _invalid()
    schedule = value["schedule"]
    if not isinstance(schedule, str) or schedule not in {"now", "later"}:
        _invalid()
    # Cisco documents scheduled upgrade from device 17.9.1a; release parsing
    # is numeric here, and the documented boundary is applied conservatively.
    if schedule == "later":
        if action != "download-and-upgrade" or _device_release_order(device) < (9, 1):
            _invalid()
    tloc_extension = value["tloc_extension"]
    if type(tloc_extension) is not bool:
        _invalid()
    current = _DEVICE_VERSION.fullmatch(device)
    target = _DEVICE_VERSION.fullmatch(image)
    assert current is not None and target is not None
    current_pair = tuple(map(int, current.groups()[:2]))
    target_pair = tuple(map(int, target.groups()[:2]))
    restricted_target = (target_pair[0] == 12 and 1 <= target_pair[1] <= 4) or (
        target_pair[0] == 15 and 1 <= target_pair[1] <= 2
    )
    if (
        tloc_extension
        and action == "download-and-upgrade"
        and current_pair[0] <= 9
        and restricted_target
    ):
        _invalid()
    if action == "download-and-upgrade" and _device_release_order(image) <= _device_release_order(
        device
    ):
        # Cisco documents install-and-activate as the Upgrade action but does
        # not define downgrade behavior. This local plan rejects equal and
        # lower target versions instead of implying that downgrade is safe.
        _invalid()
    return UpgradePlan(device_id, manager, device, image, action, schedule)


def render_plan(value: Any) -> dict[str, str]:
    """Return a canonical local workflow-plan object (never an API request)."""
    plan = parse_plan(value)
    return {
        "profile": PROFILE,
        "device_mode": "controller",
        "platform_family": "c8000v",
        "device_id": plan.device_id,
        "manager_release": plan.manager_release,
        "device_release": plan.device_release,
        "image_release": plan.image_release,
        "image_platform_family": "c8000v",
        "image_repository": value["image_repository"],
        "action": plan.action,
        "schedule": plan.schedule,
        "tloc_extension": value["tloc_extension"],
    }


@lru_cache(maxsize=1)
def _yang_schema() -> DataModel:
    library = {
        "ietf-yang-library:modules-state": {
            "module-set-id": "opennv-sdwan-upgrade-offline",
            "module": [
                {
                    "name": "opennv-sdwan-upgrade",
                    "revision": "2026-12-29",
                    "conformance-type": "implement",
                }
            ],
        }
    }
    return DataModel(json.dumps(library), [str(Path(__file__).with_name("yang"))])


def _check_yang(value: object) -> dict:
    if not isinstance(value, dict) or set(value) != {ROOT}:
        _invalid()
    try:
        supplied = json.dumps(value, sort_keys=True)
        node = _yang_schema().from_raw(value)
        node.validate(ctype=ContentType.config)
        checked = node.raw_value()
        if json.dumps(checked, sort_keys=True) != supplied:
            _invalid()
        return checked
    except (YangsonException, TypeError, AttributeError, KeyError, ValueError, IndexError):
        _invalid()


def model_to_yang(value: object) -> dict:
    """Wrap a strict flat plan in its standalone YANG envelope."""
    plan = render_plan(value)
    body = {key.replace("_", "-"): val for key, val in plan.items()}
    return _check_yang({ROOT: {"workflow": body}})


def yang_to_model(value: object) -> dict:
    """Validate and unwrap a YANG instance to the strict flat plan shape."""
    checked = _check_yang(value)
    root = checked[ROOT]
    if set(root) != {"workflow"}:
        _invalid()
    model = {key.replace("-", "_"): val for key, val in root["workflow"].items()}
    return render_plan(model)
