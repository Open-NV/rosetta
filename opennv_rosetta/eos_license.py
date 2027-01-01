"""Strict adapter for bounded offline EOS license operations and observations."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from .model import ConfigError

_PROFILE = "eos"
_FILENAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}(?:\.[A-Za-z0-9_-]{1,63})*\.json")
_ACTIONS = {"license-import", "license-update", "show-license", "show-license-files"}


@lru_cache(maxsize=1)
def _schema() -> DataModel:
    folder = Path(__file__).with_name("yang")
    return DataModel.from_file(str(folder / "eos-license-library.json"), [str(folder)])


def _fail() -> None:
    raise ConfigError("Invalid or unsupported EOS license operation")


def validate(data: object) -> dict:
    """Validate one EOS action without storing license contents or credentials."""
    if not isinstance(data, dict) or data.get("profile") != _PROFILE:
        _fail()
    action = data.get("action")
    if not isinstance(action, str) or action not in _ACTIONS:
        _fail()
    expected = (
        {"profile", "action", "filename"} if action == "license-import" else {"profile", "action"}
    )
    if set(data) != expected:
        _fail()
    if action == "license-import":
        filename = data.get("filename")
        if (
            not isinstance(filename, str)
            or not 6 <= len(filename) <= 256
            or _FILENAME.fullmatch(filename) is None
        ):
            _fail()
    raw = {"opennv-eos-license:license-operation": data}
    try:
        node = _schema().from_raw(raw)
        node.validate(ctype=ContentType.config)
        if node.raw_value() != raw:
            _fail()
    except (YangsonException, TypeError, ValueError, KeyError, AttributeError):
        raise ConfigError("Invalid or unsupported EOS license operation") from None
    return data


def parse(text: str) -> dict:
    """Parse one command without opening the named license file."""
    if not isinstance(text, str):
        _fail()
    command = text[:-1] if text.endswith("\n") else text
    if not command or "\n" in command or "\r" in command or "\x1b" in command:
        _fail()
    if command == "license update":
        result = {"profile": _PROFILE, "action": "license-update"}
    elif command == "show license":
        result = {"profile": _PROFILE, "action": "show-license"}
    elif command == "show license files":
        result = {"profile": _PROFILE, "action": "show-license-files"}
    else:
        match = re.fullmatch(r"license import flash:([A-Za-z0-9][A-Za-z0-9_.-]*\.json)", command)
        if match is None:
            _fail()
        result = {"profile": _PROFILE, "action": "license-import", "filename": match[1]}
    return validate(result)


def render(data: dict) -> str:
    """Render one explicitly selected EOS operation or read-only observation."""
    validate(data)
    action = data["action"]
    if action == "license-import":
        command = f"license import flash:{data['filename']}"
    else:
        command = {
            "license-update": "license update",
            "show-license": "show license",
            "show-license-files": "show license files",
        }[action]
    return command + "\n"
