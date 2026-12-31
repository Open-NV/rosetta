"""Read explicitly listed, sanitized native pairs serially and emit value-free reports."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .device_check import check_device
from .model import PLATFORMS, ConfigError
from .native import decode_json


@dataclass(frozen=True)
class FleetRow:
    number: int
    platform: str
    comparison: str
    passed_offline_checks: bool
    issues: tuple[str, ...]
    changed_fields: tuple[str, ...] = ()


@dataclass(frozen=True)
class FleetReport:
    input_kind: str
    checked: int
    passed: int
    failed: int
    missing_profiles: tuple[str, ...]
    passed_offline_checks: bool
    rows: tuple[FleetRow, ...]


def _local(root: Path, name: str) -> Path:
    if not isinstance(name, str) or not name or "\x00" in name:
        raise ConfigError("Invalid relative input")
    item = Path(name)
    if item.anchor or ".." in item.parts:
        raise ConfigError("Input outside manifest directory")
    path = root
    for part in item.parts:
        path /= part
        if path.is_symlink():
            raise ConfigError("Symbolic links are outside the fleet profile")
    if not path.is_file() or not path.resolve(strict=True).is_relative_to(root):
        raise ConfigError("Expected a local regular file")
    return path


def _codes(side, result):
    codes = set(result.issues)
    codes.update("unresolved-" + ref.code for ref in result.unresolved)
    return {side + "-" + code for code in codes}


def _check(root, record, number, used):
    if not isinstance(record, dict) or record.keys() != {"platform", "candidate", "readback"}:
        return FleetRow(number, "unknown", "unavailable", False, ("invalid-entry",))
    profile = record["platform"]
    if profile not in PLATFORMS:
        return FleetRow(number, "unknown", "unavailable", False, ("invalid-profile",))
    try:
        desired = _local(root, record["candidate"])
        observed = _local(root, record["readback"])
        identity = observed.stat()
        key = (identity.st_dev, identity.st_ino)
        if os.path.samefile(desired, observed) or key in used:
            return FleetRow(number, profile, "unavailable", False, ("reused-readback",))
        used.add(key)
        result = check_device(
            profile,
            desired.read_bytes().decode("utf-8"),
            readback=observed.read_bytes().decode("utf-8"),
        )
    except (ConfigError, OSError, ValueError, RecursionError, OverflowError):
        return FleetRow(number, profile, "unavailable", False, ("invalid-or-unreadable-input",))
    codes = _codes("candidate", result.candidate) | _codes("readback", result.readback)
    if result.comparison == "different":
        codes.add("configuration-drift")
    return FleetRow(
        number,
        profile,
        result.comparison,
        result.passed_offline_checks,
        tuple(sorted(codes)),
        result.changed_fields,
    )


def check_fleet(manifest: Path, *, require_all_profiles: bool = False) -> FleetReport:
    """Process a batch of complete candidate/readback pairs. This function performs no network I/O."""
    try:
        if manifest.is_symlink() or not manifest.is_file():
            raise ConfigError("Expected a local manifest")
        source = manifest.resolve(strict=True)
        data = decode_json(source.read_bytes().decode("utf-8"))
        if (
            not isinstance(data, dict)
            or data.keys() != {"input_kind", "devices"}
            or data["input_kind"] not in ("synthetic", "sanitized")
            or not isinstance(data["devices"], list)
            or not data["devices"]
        ):
            raise ConfigError("Missing or invalid fleet entries")
    except (OSError, ValueError, RecursionError, OverflowError):
        raise ConfigError("Cannot read or validate fleet manifest") from None
    used = set()
    rows = tuple(
        _check(source.parent, record, number, used)
        for number, record in enumerate(data["devices"], 1)
    )
    profiles = {row.platform for row in rows if row.comparison != "unavailable"}
    missing = tuple(p for p in PLATFORMS if p not in profiles)
    passed = sum(row.passed_offline_checks for row in rows)
    complete = passed == len(rows) and (not require_all_profiles or not missing)
    return FleetReport(
        data["input_kind"], len(rows), passed, len(rows) - passed, missing, complete, rows
    )
