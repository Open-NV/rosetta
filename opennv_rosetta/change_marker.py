"""Offline, nonexecuting artifacts for documented change-session markers.

This module parses and renders one marker command. It has no device backend and
must remain separate from ordinary configuration translation.
"""

from __future__ import annotations

import re

from .model import ConfigError

_EOS_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", re.ASCII)
_EOS_DESCRIPTION = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,79}", re.ASCII)
_NX_NAME = re.compile(r"[A-Za-z0-9]{1,80}", re.ASCII)
_NX_DESCRIPTION = re.compile(r"[A-Za-z0-9]+(?: [A-Za-z0-9]+){0,79}", re.ASCII)


def _fail(message="Invalid or unsupported change marker"):
    raise ConfigError(message) from None


def _one_line(native):
    if (
        not isinstance(native, str)
        or len(native) > 256
        or not native.isascii()
        or not re.fullmatch(r"[ -~]+(?:\r?\n)?", native)
    ):
        _fail("Expected one native marker command")
    return native.removesuffix("\n").removesuffix("\r")


def validate_change_marker(profile, data):
    if not isinstance(data, dict) or data.get("profile") != profile:
        _fail("Change marker profile mismatch")
    if profile == "eos":
        if data.get("marker") != "config-session-opener" or set(data) - {
            "profile",
            "marker",
            "session-name",
            "description",
        }:
            _fail("Expected an EOS configuration-session opener artifact")
        if "session-name" in data:
            name = data["session-name"]
            if (
                not isinstance(name, str)
                or not _EOS_NAME.fullmatch(name)
                or any(
                    word.startswith(name.casefold()) for word in ("abort", "commit", "description")
                )
            ):
                _fail("Invalid EOS configuration-session name")
        if "description" in data:
            description = data["description"]
            if not isinstance(description, str) or not _EOS_DESCRIPTION.fullmatch(description):
                _fail("Invalid EOS configuration-session description")
            if description != description.strip():
                _fail("EOS session description cannot have surrounding whitespace")
        return data
    if profile == "nxos":
        if data.get("marker") != "checkpoint-create" or set(data) - {
            "profile",
            "marker",
            "checkpoint-name",
            "description",
        }:
            _fail("Expected an NX-OS checkpoint-creation artifact")
        if "checkpoint-name" in data:
            name = data["checkpoint-name"]
            if not isinstance(name, str) or not _NX_NAME.fullmatch(name):
                _fail("NX-OS checkpoint name must be alphanumeric and at most 80 characters")
            if any(word.startswith(name.casefold()) for word in ("file", "description")):
                _fail("Ambiguous NX-OS checkpoint name")
            if name.lower().startswith("system"):
                _fail("NX-OS checkpoint names cannot begin with system")
        if "description" in data:
            description = data["description"]
            if (
                not isinstance(description, str)
                or len(description) > 80
                or not _NX_DESCRIPTION.fullmatch(description)
            ):
                _fail("NX-OS checkpoint description must be alphanumeric words and spaces")
        return data
    _fail("Only EOS configuration sessions and NX-OS checkpoint markers are modeled")


def parse_change_marker(profile, native):
    line = _one_line(native)
    if profile == "eos":
        match = re.fullmatch(
            r"configure session(?: (?!description(?: |$))([A-Za-z0-9][A-Za-z0-9_.-]{0,63}))?(?: description ([A-Za-z0-9][A-Za-z0-9 _.-]{0,79}))?",
            line,
            re.ASCII,
        )
        if not match:
            _fail("Only an EOS configure-session opener is modeled")
        data = {"profile": profile, "marker": "config-session-opener"}
        if match[1]:
            data["session-name"] = match[1]
        if match[2]:
            data["description"] = match[2]
        return validate_change_marker(profile, data)
    if profile == "nxos":
        match = re.fullmatch(
            r"checkpoint(?: (?!description(?: |$))([A-Za-z0-9]{1,80}))?(?: description ([A-Za-z0-9]+(?: [A-Za-z0-9]+){0,79}))?",
            line,
            re.ASCII,
        )
        if not match:
            _fail("Only NX-OS checkpoint creation is modeled")
        data = {"profile": profile, "marker": "checkpoint-create"}
        if match[1]:
            data["checkpoint-name"] = match[1]
        if match[2]:
            data["description"] = match[2]
        return validate_change_marker(profile, data)
    _fail("Only EOS and NX-OS change markers are modeled")


def render_change_marker(profile, data):
    validate_change_marker(profile, data)
    if profile == "eos":
        words = ["configure", "session"]
        if "session-name" in data:
            words.append(data["session-name"])
        if "description" in data:
            words.extend(("description", data["description"]))
        return " ".join(words) + "\n"
    words = ["checkpoint"]
    if "checkpoint-name" in data:
        words.append(data["checkpoint-name"])
    if "description" in data:
        words.extend(("description", data["description"]))
    return " ".join(words) + "\n"
