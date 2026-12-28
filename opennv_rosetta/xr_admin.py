"""Offline parsing for a narrow IOS XR administration configuration scope."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from .model import ConfigError

_CONTEXT = "admin-config"
_LOCATION = re.compile(r"(?:0|[1-9][0-9]*)/(?:0|[1-9][0-9]*)/CPU0")
_COMMAND = re.compile(
    r"(?P<negated>no )?hw-module power saving location "
    r"(?P<location>(?:0|[1-9][0-9]*)/(?:0|[1-9][0-9]*)/CPU0) "
    r"slice (?P<slice>[1-3])"
)


@dataclass(frozen=True, slots=True)
class SlicePowerSaving:
    """Power-saving setting for one ASR 9000 line-card slice."""

    location: str
    slice: int
    enabled: bool


@dataclass(frozen=True, slots=True)
class XRAdminConfig:
    """Explicit IOS XR admin-config candidate fragment."""

    context: Literal["admin-config"]
    slice_power: tuple[SlicePowerSaving, ...]


def _validate_setting(setting: SlicePowerSaving) -> None:
    if type(setting) is not SlicePowerSaving:
        raise ConfigError("IOS XR admin setting must be a slice power-saving value")
    if type(setting.location) is not str or not _LOCATION.fullmatch(setting.location):
        raise ConfigError("Expected a canonical IOS XR line-card location")
    if type(setting.slice) is not int or setting.slice not in {1, 2, 3}:
        raise ConfigError("IOS XR power saving supports slices 1 through 3")
    if type(setting.enabled) is not bool:
        raise ConfigError("IOS XR slice power-saving state must be a strict boolean")


def _validate_model(model: XRAdminConfig) -> None:
    if (
        type(model) is not XRAdminConfig
        or type(model.context) is not str
        or model.context != _CONTEXT
    ):
        raise ConfigError("Expected an explicit IOS XR admin-config model")
    if type(model.slice_power) is not tuple:
        raise ConfigError("IOS XR admin slice settings must be an immutable tuple")
    if not model.slice_power:
        raise ConfigError("IOS XR admin config requires at least one slice assignment")
    seen = set()
    for setting in model.slice_power:
        _validate_setting(setting)
        key = (setting.location, setting.slice)
        if key in seen:
            raise ConfigError("Duplicate IOS XR slice power-saving assignment")
        seen.add(key)


def parse_xr_admin(text: str) -> XRAdminConfig:
    """Parse exact admin-config command bodies without EXEC or mode commands."""
    if type(text) is not str or not text:
        raise ConfigError("IOS XR admin input must be nonempty configuration text")
    settings = []
    for line in text.removesuffix("\n").split("\n"):
        if not line or line != line.strip() or "\r" in line:
            raise ConfigError("IOS XR admin commands must be exact unindented configuration lines")
        match = _COMMAND.fullmatch(line)
        if match is None:
            raise ConfigError("Unsupported command or mode in IOS XR admin configuration")
        setting = SlicePowerSaving(
            location=match["location"],
            slice=int(match["slice"]),
            enabled=match["negated"] is None,
        )
        settings.append(setting)
    model = XRAdminConfig(context=_CONTEXT, slice_power=tuple(settings))
    _validate_model(model)
    return model


def render_xr_admin(model: XRAdminConfig) -> str:
    """Render a validated admin-config fragment without entering or committing it."""
    _validate_model(model)
    lines = []
    for setting in model.slice_power:
        prefix = "" if setting.enabled else "no "
        lines.append(
            f"{prefix}hw-module power saving location {setting.location} slice {setting.slice}"
        )
    return "".join(line + "\n" for line in lines)
