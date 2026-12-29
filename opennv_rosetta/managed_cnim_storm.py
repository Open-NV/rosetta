"""Offline, explicitly unqualified C-NIM storm-control candidate.

This extension preserves the documented module CLI for review. It does not
claim that the command is accepted by a Cisco SD-WAN Manager template.
"""

from __future__ import annotations

import re


class CandidateError(ValueError):
    """Malformed or out-of-scope C-NIM storm-control candidate."""


PLATFORM = "C8300"
MODULE = "C-NIM-8T"
IOSXE_MINIMUM = "17.11.1"
MANAGER_MINIMUM = "20.11"
TEMPLATE_STATUS = "unqualified"
ROOT = "opennv-managed-cnim-storm:candidate"
_PORT = re.compile(r"GigabitEthernet0/1/[0-7]")
_LEVEL = re.compile(r"100(?:\.0{1,2})?|(?:0|[1-9][0-9]?)(?:\.[0-9]{1,2})?")
_KINDS = {"broadcast", "multicast", "unicast"}


def _fail() -> None:
    raise CandidateError("Invalid or out-of-scope C-NIM storm-control candidate")


def _threshold(value: object) -> str:
    if not isinstance(value, str) or not _LEVEL.fullmatch(value):
        _fail()
    return value


def validate(data: object) -> dict:
    """Validate a fixed C8300/C-NIM-8T controller-mode review candidate."""
    if not isinstance(data, dict):
        _fail()
    required = {
        "platform",
        "module",
        "iosxe-minimum",
        "manager-minimum",
        "template-status",
        "port",
        "threshold",
    }
    if set(data) not in (required, required | {"action"}):
        _fail()
    if (
        data["platform"] != PLATFORM
        or data["module"] != MODULE
        or data["iosxe-minimum"] != IOSXE_MINIMUM
        or data["manager-minimum"] != MANAGER_MINIMUM
        or data["template-status"] != TEMPLATE_STATUS
        or not isinstance(data["port"], str)
        or not _PORT.fullmatch(data["port"])
    ):
        _fail()
    thresholds = data["threshold"]
    if not isinstance(thresholds, list) or not thresholds:
        _fail()
    seen: set[str] = set()
    normalized = []
    for row in thresholds:
        if not isinstance(row, dict) or set(row) != {"kind", "high", "low"}:
            _fail()
        kind = row["kind"]
        if not isinstance(kind, str) or kind not in _KINDS or kind in seen:
            _fail()
        high = _threshold(row["high"])
        low = _threshold(row["low"])
        if float(low) > float(high):
            _fail()
        seen.add(kind)
        normalized.append({"kind": kind, "high": high, "low": low})
    if "action" in data and (
        not isinstance(data["action"], str) or data["action"] not in {"trap", "shutdown"}
    ):
        _fail()
    result = {**data, "threshold": normalized}
    return result


def parse(native: str) -> dict:
    """Parse the bounded interface fragment documented for the C-NIM."""
    if not isinstance(native, str) or len(native) > 2048:
        _fail()
    if re.search(r"[\x00\v\f\x1c-\x1e\x85\u2028\u2029]", native):
        _fail()
    text = native.replace("\r\n", "\n")
    if "\r" in text:
        _fail()
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    if not lines or not lines[0].startswith("interface "):
        _fail()
    port = lines[0][len("interface ") :]
    if not _PORT.fullmatch(port):
        _fail()
    thresholds = []
    action = None
    for line in lines[1:]:
        match = re.fullmatch(
            r"\s+storm-control (broadcast|multicast|unicast) level "
            r"((?:0|[1-9][0-9]?|100)(?:\.[0-9]{1,2})?) "
            r"((?:0|[1-9][0-9]?|100)(?:\.[0-9]{1,2})?)",
            line,
        )
        if match:
            thresholds.append({"kind": match[1], "high": match[2], "low": match[3]})
            continue
        match = re.fullmatch(r"\s+storm-control action (trap|shutdown)", line)
        if match and action is None:
            action = match[1]
            continue
        _fail()
    candidate = {
        "platform": PLATFORM,
        "module": MODULE,
        "iosxe-minimum": IOSXE_MINIMUM,
        "manager-minimum": MANAGER_MINIMUM,
        "template-status": TEMPLATE_STATUS,
        "port": port,
        "threshold": thresholds,
    }
    if action is not None:
        candidate["action"] = action
    return validate(candidate)


def render_candidate(data: object) -> str:
    """Render candidate CLI for Manager preview and device-side review only."""
    candidate = validate(data)
    lines = ["interface " + candidate["port"]]
    for row in candidate["threshold"]:
        lines.append(f" storm-control {row['kind']} level {row['high']} {row['low']}")
    if candidate.get("action"):
        lines.append(" storm-control action " + candidate["action"])
    return "\n".join(lines) + "\n"
