"""Typed, narrow adapters for selected SONiC service CONFIG_DB fields.

This module owns POLICER rows, REST_SERVER|default.port, the timezone and
FRR ownership fields in DEVICE_METADATA|localhost. It preserves unrelated
CONFIG_DB tables and localhost metadata attributes when rendering.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from .model import ConfigError
from .native import decode_json

_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.:-]{0,127}\Z")
_ZONE = re.compile(r"[A-Za-z0-9._+-]+(?:/[A-Za-z0-9._+-]+)*\Z")
_UINT = re.compile(r"(?:0|[1-9][0-9]{0,19})\Z")
_ACTIONS = {"drop", "forward", "copy", "copy_cancel", "trap", "log", "deny", "transit"}
_POLICER_FIELDS = {
    "meter_type",
    "mode",
    "cir",
    "cbs",
    "pir",
    "pbs",
    "color",
    "green_packet_action",
    "yellow_packet_action",
    "red_packet_action",
}
_TO_CANDIDATE = {
    "meter_type": "meter-type",
    "green_packet_action": "green-packet-action",
    "yellow_packet_action": "yellow-packet-action",
    "red_packet_action": "red-packet-action",
}
_FROM_CANDIDATE = {value: key for key, value in _TO_CANDIDATE.items()}


@dataclass(frozen=True)
class Policer:
    name: str
    meter_type: str
    mode: str
    cir: int | None = None
    cbs: int | None = None
    pir: int | None = None
    pbs: int | None = None
    color: str | None = None
    green_packet_action: str | None = None
    yellow_packet_action: str | None = None
    red_packet_action: str | None = None


@dataclass(frozen=True)
class SonicServicesConfig:
    policers: tuple[Policer, ...] = ()
    rest_server_port: int | None = None
    timezone: str | None = None
    docker_routing_config_mode: str | None = None
    frr_mgmt_framework_config: bool | None = None


def _uint(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        number = value
    elif isinstance(value, str) and _UINT.fullmatch(value):
        number = int(value)
    else:
        return None
    return number if 0 <= number <= 18_446_744_073_709_551_615 else None


def _policer(row: object, name: object) -> Policer:
    if not isinstance(name, str) or not _NAME.fullmatch(name) or not isinstance(row, Mapping):
        raise ConfigError("Invalid SONiC policer row")
    if not set(row) <= _POLICER_FIELDS or not {"meter_type", "mode"} <= set(row):
        raise ConfigError("Unsupported SONiC policer fields")
    if any(not isinstance(value, str) for value in row.values()):
        raise ConfigError("SONiC policer fields must be strings")
    if row["meter_type"] not in {"bytes", "packets"}:
        raise ConfigError("Invalid SONiC policer meter type")
    if row["mode"] not in {"sr_tcm", "tr_tcm", "storm"}:
        raise ConfigError("Invalid SONiC policer mode")
    for field in ("cir", "cbs", "pir", "pbs"):
        if field in row and _uint(row[field]) is None:
            raise ConfigError("Invalid SONiC policer numeric field")
    if ("cir" in row) != ("cbs" in row) or ("pir" in row) != ("pbs" in row):
        raise ConfigError("SONiC policer rate and burst fields must be paired")
    if "color" in row and row["color"] not in {"aware", "blind"}:
        raise ConfigError("Invalid SONiC policer color mode")
    if any(
        row.get(field) not in _ACTIONS
        for field in _POLICER_FIELDS
        & set(row)
        & {"green_packet_action", "yellow_packet_action", "red_packet_action"}
    ):
        raise ConfigError("Invalid SONiC policer action")
    values: dict[str, Any] = {"name": name, "meter_type": row["meter_type"], "mode": row["mode"]}
    for field in _POLICER_FIELDS - {"meter_type", "mode"}:
        if field in row:
            values[field] = (
                _uint(row[field]) if field in {"cir", "cbs", "pir", "pbs"} else row[field]
            )
    return Policer(**values)


def validate(config: SonicServicesConfig) -> SonicServicesConfig:
    if not isinstance(config, SonicServicesConfig) or not isinstance(config.policers, tuple):
        raise ConfigError("Expected typed SONiC service configuration")
    names: set[str] = set()
    for item in config.policers:
        if not isinstance(item, Policer):
            raise ConfigError("Expected a SONiC policer")
        native = {
            field: (
                str(getattr(item, field))
                if field in {"cir", "cbs", "pir", "pbs"}
                else getattr(item, field)
            )
            for field in _POLICER_FIELDS
            if getattr(item, field) is not None
        }
        native["meter_type"] = item.meter_type
        native["mode"] = item.mode
        checked = _policer(native, item.name)
        if item.name in names or checked != item:
            raise ConfigError("Invalid or duplicate SONiC policer")
        names.add(item.name)
    if config.rest_server_port is not None and (
        isinstance(config.rest_server_port, bool)
        or not isinstance(config.rest_server_port, int)
        or not 1 <= config.rest_server_port <= 65535
    ):
        raise ConfigError("Invalid SONiC REST server port")
    if config.timezone is not None and (
        not isinstance(config.timezone, str)
        or len(config.timezone) > 128
        or not _ZONE.fullmatch(config.timezone)
        or config.timezone.startswith("/")
        or {".", ".."}.intersection(config.timezone.split("/"))
    ):
        raise ConfigError("Invalid SONiC timezone name")
    if config.docker_routing_config_mode is not None and (
        not isinstance(config.docker_routing_config_mode, str)
        or config.docker_routing_config_mode
        not in {"separated", "unified", "split", "split-unified"}
    ):
        raise ConfigError("Invalid SONiC routing configuration mode")
    if (
        config.frr_mgmt_framework_config is not None
        and type(config.frr_mgmt_framework_config) is not bool
    ):
        raise ConfigError("Invalid SONiC routing manager flag")
    return config


def from_candidate(value: Mapping[str, Any]) -> SonicServicesConfig:
    """Decode the module's `sonic-services` candidate fragment strictly."""
    if not isinstance(value, Mapping) or set(value) - {
        "policer",
        "rest-server-port",
        "timezone",
        "docker-routing-config-mode",
        "frr-mgmt-framework-config",
    }:
        raise ConfigError("Invalid SONiC services candidate")
    rows = value.get("policer", [])
    if not isinstance(rows, list):
        raise ConfigError("Invalid SONiC services policer list")
    policers: list[Policer] = []
    for row in rows:
        if not isinstance(row, Mapping) or set(row) - {
            "name",
            "meter-type",
            "mode",
            "cir",
            "cbs",
            "pir",
            "pbs",
            "color",
            "green-packet-action",
            "yellow-packet-action",
            "red-packet-action",
        }:
            raise ConfigError("Invalid SONiC services policer candidate")
        if not {"name", "meter-type", "mode"} <= set(row):
            raise ConfigError("Incomplete SONiC services policer candidate")
        native = {}
        for key, item_value in row.items():
            if key == "name":
                continue
            field = _FROM_CANDIDATE.get(key, key)
            if field in {"cir", "cbs", "pir", "pbs"}:
                if not isinstance(item_value, str) or _uint(item_value) is None:
                    raise ConfigError("Invalid RFC 7951 SONiC policer counter value")
            native[field] = item_value
        policers.append(_policer(native, row["name"]))
    port = value.get("rest-server-port")
    zone = value.get("timezone")
    for field_name in ("docker-routing-config-mode", "frr-mgmt-framework-config"):
        if field_name in value and value[field_name] is None:
            raise ConfigError("Invalid SONiC routing metadata")
    return validate(
        SonicServicesConfig(
            tuple(policers),
            port,
            zone,
            value.get("docker-routing-config-mode"),
            value.get("frr-mgmt-framework-config"),
        )
    )


def to_candidate(config: SonicServicesConfig) -> dict[str, Any]:
    validate(config)
    rows = []
    for item in config.policers:
        row: dict[str, Any] = {"name": item.name, "meter-type": item.meter_type, "mode": item.mode}
        for field in _POLICER_FIELDS - {"meter_type", "mode"}:
            value = getattr(item, field)
            if value is not None:
                row[_TO_CANDIDATE.get(field, field)] = (
                    str(value) if field in {"cir", "cbs", "pir", "pbs"} else value
                )
        rows.append(row)
    result: dict[str, Any] = {}
    if rows:
        result["policer"] = rows
    if config.rest_server_port is not None:
        result["rest-server-port"] = config.rest_server_port
    if config.timezone is not None:
        result["timezone"] = config.timezone
    if config.docker_routing_config_mode is not None:
        result["docker-routing-config-mode"] = config.docker_routing_config_mode
    if config.frr_mgmt_framework_config is not None:
        result["frr-mgmt-framework-config"] = config.frr_mgmt_framework_config
    return result


def parse(text: str) -> SonicServicesConfig:
    """Parse selected service fields from a full CONFIG_DB JSON document."""
    data = decode_json(text)
    if not isinstance(data, Mapping):
        raise ConfigError("Expected SONiC CONFIG_DB object")
    policer_table = data.get("POLICER", {})
    if not isinstance(policer_table, Mapping):
        raise ConfigError("Invalid SONiC POLICER table")
    policers = tuple(_policer(row, name) for name, row in policer_table.items())
    server_table = data.get("REST_SERVER", {})
    if not isinstance(server_table, Mapping):
        raise ConfigError("Invalid SONiC REST_SERVER table")
    if set(server_table) - {"default"}:
        raise ConfigError("Unsupported SONiC REST_SERVER rows")
    server = server_table.get("default", {})
    if not isinstance(server, Mapping) or set(server) - {"port"}:
        raise ConfigError("Invalid SONiC REST_SERVER default row")
    if "default" in server_table and not isinstance(server.get("port"), str):
        raise ConfigError("Expected a decimal port string")
    port = _uint(server["port"]) if "port" in server else None
    if "port" in server and port is None:
        raise ConfigError("Invalid SONiC REST server port")
    metadata_table = data.get("DEVICE_METADATA", {})
    if not isinstance(metadata_table, Mapping):
        raise ConfigError("Invalid SONiC DEVICE_METADATA table")
    if set(metadata_table) - {"localhost"}:
        raise ConfigError("Unsupported SONiC device metadata rows")
    localhost = metadata_table.get("localhost", {})
    if not isinstance(localhost, Mapping) or set(localhost) - {
        "hostname",
        "timezone",
        "docker_routing_config_mode",
        "frr_mgmt_framework_config",
    }:
        raise ConfigError("Invalid SONiC localhost metadata")
    if "localhost" in metadata_table and (
        not localhost or ("timezone" in localhost and not isinstance(localhost["timezone"], str))
    ):
        raise ConfigError("Empty or invalid localhost metadata")
    if "hostname" in localhost and (
        not isinstance(localhost["hostname"], str)
        or not re.fullmatch(
            r"[A-Za-z0-9](?:[A-Za-z0-9.-]{0,61}[A-Za-z0-9])?", localhost["hostname"]
        )
    ):
        raise ConfigError("Invalid SONiC localhost hostname")
    mode = localhost.get("docker_routing_config_mode")
    if "docker_routing_config_mode" in localhost and not isinstance(mode, str):
        raise ConfigError("Invalid SONiC routing configuration mode")
    framework = None
    if "frr_mgmt_framework_config" in localhost:
        raw = localhost["frr_mgmt_framework_config"]
        if raw not in ("true", "false"):
            raise ConfigError("Invalid SONiC routing manager flag")
        framework = raw == "true"
    result = SonicServicesConfig(policers, port, localhost.get("timezone"), mode, framework)
    if port is not None and port > 65535:
        raise ConfigError("Invalid SONiC REST server port")
    return validate(result)


def render(config: SonicServicesConfig, data: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Merge owned fields into CONFIG_DB, retaining unrelated tables and leaves."""
    validate(config)
    if data is not None and not isinstance(data, Mapping):
        raise ConfigError("Expected SONiC CONFIG_DB mapping")
    result: dict[str, Any] = dict(data or {})
    if config.policers:
        existing = result.get("POLICER", {})
        if not isinstance(existing, Mapping):
            raise ConfigError("Invalid SONiC POLICER table")
        table = dict(existing)
        for item in config.policers:
            existing_row = table.get(item.name, {})
            if not isinstance(existing_row, Mapping):
                raise ConfigError("Invalid SONiC policer row")
            row = dict(existing_row)
            row.update({"meter_type": item.meter_type, "mode": item.mode})
            for field in _POLICER_FIELDS - {"meter_type", "mode"}:
                value = getattr(item, field)
                if value is not None:
                    row[field] = str(value) if field in {"cir", "cbs", "pir", "pbs"} else value
            table[item.name] = row
        result["POLICER"] = table
    if config.rest_server_port is not None:
        existing = result.get("REST_SERVER", {})
        if not isinstance(existing, Mapping):
            raise ConfigError("Invalid SONiC REST_SERVER table")
        table = dict(existing)
        existing_row = table.get("default", {})
        if not isinstance(existing_row, Mapping):
            raise ConfigError("Invalid SONiC REST_SERVER default row")
        row = dict(existing_row)
        row["port"] = str(config.rest_server_port)
        table["default"] = row
        result["REST_SERVER"] = table
    metadata = {}
    if config.timezone is not None:
        metadata["timezone"] = config.timezone
    if config.docker_routing_config_mode is not None:
        metadata["docker_routing_config_mode"] = config.docker_routing_config_mode
    if config.frr_mgmt_framework_config is not None:
        metadata["frr_mgmt_framework_config"] = (
            "true" if config.frr_mgmt_framework_config else "false"
        )
    if metadata:
        existing = result.get("DEVICE_METADATA", {})
        if not isinstance(existing, Mapping):
            raise ConfigError("Invalid SONiC DEVICE_METADATA table")
        table = dict(existing)
        existing_row = table.get("localhost", {})
        if not isinstance(existing_row, Mapping):
            raise ConfigError("Invalid SONiC localhost metadata")
        row = dict(existing_row)
        row.update(metadata)
        table["localhost"] = row
        result["DEVICE_METADATA"] = table
    return result
