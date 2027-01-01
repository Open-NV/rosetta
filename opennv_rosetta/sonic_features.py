"""Lossless SONiC FEATURE policy. Package installation and runtime are external."""

from __future__ import annotations

import re

from .model import ConfigError

_NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,31}")
_FLAGS = {"true", "false", "True", "False"}
_STATES = {"enabled", "disabled", "always_enabled", "always_disabled"}
_VALUES = {
    "state": _STATES,
    "auto_restart": {"enabled", "disabled", "always_enabled"},
    "high_mem_alert": {"enabled", "disabled"},
    "set_owner": {"kube", "local"},
    "delayed": _FLAGS,
    "has_global_scope": _FLAGS,
    "has_per_asic_scope": _FLAGS,
    "has_per_dpu_scope": _FLAGS,
    "check_up_status": _FLAGS,
    "support_syslog_rate_limit": _FLAGS,
}


def parse_row(name: str, fields: dict) -> dict:
    """Keep omitted settings unspecified and retain each input flag spelling."""
    if not isinstance(name, str) or not _NAME.fullmatch(name):
        raise ConfigError("Invalid SONiC service name")
    if not isinstance(fields, dict) or not fields or not fields.keys() <= _VALUES.keys():
        raise ConfigError("Unsupported SONiC FEATURE fields")
    row = {"name": name}
    for key, value in fields.items():
        # init_cfg.json.j2 also emits a JSON boolean for this one flag.
        if key == "has_global_scope" and isinstance(value, bool):
            row["has-global-scope"] = value
        elif isinstance(value, str) and value in _VALUES[key]:
            row[key.replace("_", "-")] = value
        else:
            raise ConfigError("Invalid SONiC FEATURE policy value")
    return row


def render(rows: list) -> dict:
    """Check the same closed vocabulary in both directions, including JSON types."""
    if not isinstance(rows, list) or not rows:
        raise ConfigError("Expected SONiC service policies")
    result = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("name"), str):
            raise ConfigError("Missing SONiC service name")
        name = row["name"]
        if name in result:
            raise ConfigError("Duplicate SONiC service policy")
        fields = {key.replace("-", "_"): value for key, value in row.items() if key != "name"}
        if parse_row(name, fields) != row:
            raise ConfigError("Invalid SONiC service policy fields")
        result[name] = fields
    return result


def issues(rows: list) -> set[str]:
    """Even a single administrative change needs an image and dependency check."""
    flags = {"sonic-feature-package-and-runtime-review-required"}
    for row in rows:
        if row["name"] == "netconf-server":
            flags.add("sonic-netconf-optional-build-and-capabilities-review-required")
        if isinstance(row.get("has-global-scope"), bool):
            flags.add("sonic-feature-global-scope-readback-type-review-required")
        if "set-owner" in row:
            flags.add("sonic-feature-orchestrator-ownership-review-required")
        if row.keys() & {"has-global-scope", "has-per-asic-scope", "has-per-dpu-scope"}:
            flags.add("sonic-feature-instance-scope-review-required")
        if "state" in row or "auto-restart" in row or "delayed" in row:
            flags.add("sonic-feature-startup-and-dependency-review-required")
    return flags
