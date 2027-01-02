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


def _differences(left, right, path=""):
    """Only report schema field names. Point names and match values stay private."""
    if isinstance(left, dict) and isinstance(right, dict):
        for key in left.keys() | right.keys():
            field = f"{path}.{key}" if path else key
            if key not in left or key not in right:
                yield field
            else:
                yield from _differences(left[key], right[key], field)
    elif isinstance(left, list) and isinstance(right, list):
        # Only autonomous XE uses a keyed list. Order can differ in a device display.
        by_name = {item["name"]: item for item in left}
        observed = {item["name"]: item for item in right}
        if by_name.keys() != observed.keys():
            yield f"{path}.name"
        for name in by_name.keys() & observed.keys():
            yield from _differences(by_name[name], observed[name], path)
    elif left != right:
        yield path


def compare(profile: str, requested: str, first: str, second: str) -> dict:
    """Compare two standalone parameter readbacks with the complete requested setup."""
    expected, early, late = (
        parse(profile, text)[ROOT][profile.replace("_", "-")] for text in (requested, first, second)
    )
    fields = {
        "first": sorted(set(_differences(expected, early))),
        "second": sorted(set(_differences(expected, late))),
        "between_reads": sorted(set(_differences(early, late))),
    }
    return {
        "platform": profile,
        "matched": not any(fields.values()),
        "changed_fields": fields,
        "deployment_blocked": True,
    }
