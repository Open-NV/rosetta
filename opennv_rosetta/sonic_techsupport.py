"""Typed CONFIG_DB intent for SONiC event-driven diagnostic collection controls."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from .model import ConfigError

GLOBAL_FIELDS = {
    "state",
    "available_mem_threshold",
    "min_available_mem",
    "rate_limit_interval",
    "max_techsupport_limit",
    "max_core_limit",
    "since",
}
FEATURE_FIELDS = {"state", "available_mem_threshold", "rate_limit_interval"}
# Restrict this adapter to feature names shown in the upstream design examples.
FEATURE_NAMES = frozenset(
    {
        "bgp",
        "database",
        "dhcp_relay",
        "lldp",
        "macsec",
        "mgmt-framework",
        "nat",
        "pmon",
        "radv",
        "restapi",
        "sflow",
        "snmp",
        "swss",
    }
)
_UINT = re.compile(r"(?:0|[1-9][0-9]{0,9})\Z")
_DECIMAL = re.compile(r"(?:0|[1-9][0-9]?)(?:\.[0-9]{1,2})?\Z")
_SINCE = re.compile(
    r"(?:[0-9]{4}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12][0-9]|3[01])|"
    r"(?:[1-9]|[1-9][0-9]{1,2}) (?:day|days|hour|hours) ago)\Z"
)
_GLOBAL_TO_MODEL = {
    "available_mem_threshold": "available-mem-threshold",
    "min_available_mem": "min-available-mem",
    "rate_limit_interval": "rate-limit-interval",
    "max_techsupport_limit": "max-techsupport-limit",
    "max_core_limit": "max-core-limit",
    "since": "since",
    "state": "state",
}
_FEATURE_TO_MODEL = {
    "available_mem_threshold": "available-mem-threshold",
    "rate_limit_interval": "rate-limit-interval",
    "state": "state",
}


@dataclass(frozen=True)
class Feature:
    name: str
    state: str | None = None
    available_mem_threshold: str | None = None
    rate_limit_interval: int | None = None


@dataclass(frozen=True)
class Techsupport:
    global_config: Mapping[str, Any]
    features: tuple[Feature, ...] = ()


def _uint(value: object, maximum: int, label: str) -> int:
    if isinstance(value, bool):
        raise ConfigError(f"Invalid SONiC techsupport {label}")
    if isinstance(value, int):
        number = value
    elif isinstance(value, str) and _UINT.fullmatch(value):
        number = int(value)
    else:
        raise ConfigError(f"Invalid SONiC techsupport {label}")
    if not 0 <= number <= maximum:
        raise ConfigError(f"Invalid SONiC techsupport {label}")
    return number


def _decimal(value: object, label: str) -> str:
    if not isinstance(value, str) or not _DECIMAL.fullmatch(value):
        raise ConfigError(f"Invalid SONiC techsupport {label}")
    if Decimal(value) > Decimal("99.99"):
        raise ConfigError(f"Invalid SONiC techsupport {label}")
    return value


def _state(value: object) -> str:
    if not isinstance(value, str) or value not in {"enabled", "disabled"}:
        raise ConfigError("Invalid SONiC techsupport state")
    return value


def _global(row: object) -> dict[str, Any]:
    if not isinstance(row, Mapping) or not row or not set(row) <= GLOBAL_FIELDS:
        raise ConfigError("Unsupported SONiC AUTO_TECHSUPPORT fields")
    result: dict[str, Any] = {}
    for field, value in row.items():
        if field == "state":
            result[field] = _state(value)
        elif field == "rate_limit_interval":
            result[field] = _uint(value, 65535, field)
        elif field == "min_available_mem":
            result[field] = _uint(value, 4294967295, field)
        elif field in {"available_mem_threshold", "max_techsupport_limit", "max_core_limit"}:
            result[field] = _decimal(value, field)
        elif field == "since":
            if not isinstance(value, str) or not _SINCE.fullmatch(value):
                raise ConfigError("Invalid SONiC techsupport since value")
            if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
                try:
                    date.fromisoformat(value)
                except ValueError:
                    raise ConfigError("Invalid SONiC techsupport since date") from None
            result[field] = value
    return result


def _feature(name: object, row: object) -> Feature:
    if (
        not isinstance(name, str)
        or name not in FEATURE_NAMES
        or not isinstance(row, Mapping)
        or not row
        or not set(row) <= FEATURE_FIELDS
    ):
        raise ConfigError("Unsupported SONiC AUTO_TECHSUPPORT_FEATURE row")
    values: dict[str, Any] = {"name": name}
    for field, value in row.items():
        if field == "state":
            values[field] = _state(value)
        elif field == "available_mem_threshold":
            values[field] = _decimal(value, field)
        elif field == "rate_limit_interval":
            values[field] = _uint(value, 65535, field)
    return Feature(**values)


def parse_db(tables: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(tables, Mapping) or set(tables) - {
        "AUTO_TECHSUPPORT",
        "AUTO_TECHSUPPORT_FEATURE",
    }:
        raise ConfigError("Invalid SONiC techsupport tables")
    global_rows = tables.get("AUTO_TECHSUPPORT", {})
    feature_rows = tables.get("AUTO_TECHSUPPORT_FEATURE", {})
    if not isinstance(global_rows, Mapping) or not isinstance(feature_rows, Mapping):
        raise ConfigError("Invalid SONiC techsupport table rows")
    global_config: dict[str, Any] = {}
    if global_rows:
        if set(global_rows) != {"global"}:
            raise ConfigError("Expected SONiC AUTO_TECHSUPPORT|global row")
        global_config = _global(global_rows["global"])
    features = tuple(_feature(name, row) for name, row in sorted(feature_rows.items()))
    if len({row.name for row in features}) != len(features):
        raise ConfigError("Duplicate SONiC techsupport feature")
    if not global_config and not features:
        return {}
    candidate = {"profile": "sonic"}
    if global_config:
        candidate["global"] = {_GLOBAL_TO_MODEL[k]: v for k, v in global_config.items()}
    if features:
        candidate["feature"] = [
            {
                "name": item.name,
                **{
                    leaf: getattr(item, field)
                    for field, leaf in _FEATURE_TO_MODEL.items()
                    if getattr(item, field) is not None
                },
            }
            for item in features
        ]
    return candidate


def from_candidate(value: object) -> Techsupport:
    if (
        not isinstance(value, Mapping)
        or value.get("profile") != "sonic"
        or set(value) - {"profile", "global", "feature"}
    ):
        raise ConfigError("Invalid SONiC techsupport configuration")
    global_model = value.get("global", {})
    features_model = value.get("feature", [])
    if not isinstance(global_model, Mapping) or not isinstance(features_model, list):
        raise ConfigError("Invalid SONiC techsupport configuration")
    if not (global_model or features_model):
        raise ConfigError("Empty SONiC diagnostics configuration")
    if set(global_model) - set(_GLOBAL_TO_MODEL.values()):
        raise ConfigError("Unsupported SONiC global techsupport field")
    global_native = {_GLOBAL_TO_MODEL_INV[k]: v for k, v in global_model.items()}
    checked_global = _global(global_native) if global_native else {}
    features = []
    for row in features_model:
        if (
            not isinstance(row, Mapping)
            or set(row) - {"name", *_FEATURE_TO_MODEL.values()}
            or "name" not in row
        ):
            raise ConfigError("Invalid SONiC techsupport feature")
        native = {_FEATURE_TO_MODEL_INV[k]: v for k, v in row.items() if k != "name"}
        features.append(_feature(row["name"], native))
    if len({item.name for item in features}) != len(features):
        raise ConfigError("Duplicate SONiC techsupport feature")
    return Techsupport(checked_global, tuple(features))


_GLOBAL_TO_MODEL_INV = {value: key for key, value in _GLOBAL_TO_MODEL.items()}
_FEATURE_TO_MODEL_INV = {value: key for key, value in _FEATURE_TO_MODEL.items()}


def render(candidate: Mapping[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    """Add validated rows to the CONFIG_DB result without invoking any diagnostic service."""
    checked = from_candidate(candidate)
    rendered = result
    if checked.global_config:
        rendered.setdefault("AUTO_TECHSUPPORT", {})["global"] = {
            key: (str(value) if key in {"rate_limit_interval", "min_available_mem"} else value)
            for key, value in checked.global_config.items()
        }
    if checked.features:
        rendered["AUTO_TECHSUPPORT_FEATURE"] = {
            item.name: {
                key: (str(value) if key == "rate_limit_interval" else value)
                for key, value in {
                    "state": item.state,
                    "available_mem_threshold": item.available_mem_threshold,
                    "rate_limit_interval": item.rate_limit_interval,
                }.items()
                if value is not None
            }
            for item in checked.features
        }
    return rendered
