"""Translate temporary Cisco capture settings without executing capture commands."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from .capture_plan import PROFILES, parse_capture_plan, render_capture_plan
from .model import ConfigError

ROOT = "opennv-cisco-capture-setup:capture-setup"


@lru_cache(maxsize=1)
def _schema() -> DataModel:
    folder = Path(__file__).with_name("yang")
    return DataModel.from_file(str(folder / "cisco-capture-setup-library.json"), [str(folder)])


def _checked(profile: str, value: object) -> dict:
    if not isinstance(profile, str) or profile not in PROFILES:
        raise ConfigError("Unsupported capture setup profile")
    key = profile.replace("_", "-")
    if (
        not isinstance(value, dict)
        or set(value) != {ROOT}
        or not isinstance(value[ROOT], dict)
        or set(value[ROOT]) != {key}
    ):
        raise ConfigError("Capture setup profile mismatch")
    try:
        node = _schema().from_raw(value)
        node.validate(ctype=ContentType.config)
        checked = node.raw_value()
        if json.dumps(checked, sort_keys=True) != json.dumps(value, sort_keys=True):
            raise ConfigError("Lossy capture setup representation")
        return checked[ROOT][key]
    except (
        YangsonException,
        TypeError,
        ValueError,
        AttributeError,
        IndexError,
        KeyError,
        OverflowError,
        RecursionError,
    ):
        raise ConfigError("Invalid Cisco capture setup data") from None


def parse(profile: str, native: str) -> dict:
    """Return a profile-specific YANG tree for setup commands only."""
    data = parse_capture_plan(profile, native)
    del data["profile"]
    if profile == "iosxe":
        data = {"capture": data["captures"] if "captures" in data else [data["capture"]]}
    result = {ROOT: {profile.replace("_", "-"): data}}
    _checked(profile, result)
    return result


def render(profile: str, value: object) -> str:
    """Require a lossless same-profile conversion before returning setup text."""
    data = _checked(profile, value)
    if profile == "iosxe":
        points = data["capture"]
        data = {"capture": points[0]} if len(points) == 1 else {"captures": points}
    text = render_capture_plan(profile, {"profile": profile, **data})
    if parse(profile, text) != value:
        raise ConfigError("Unstable Cisco capture setup")
    return text
