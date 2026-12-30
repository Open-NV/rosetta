"""Offline Cisco EEM syslog detectors and notification actions."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"ios", "iosxe", "iosxe_sdwan", "nxos"}
_PRIORITIES = {
    "emergencies",
    "alerts",
    "critical",
    "errors",
    "warnings",
    "notifications",
    "informational",
    "debugging",
}
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,31}")
_LABEL = re.compile(r"(?:0|[1-9][0-9]{0,15})(?:\.[0-9])?")
# Literal text only. Do not evaluate device expressions or expand variables.
_PATTERN = re.compile(r"[A-Za-z0-9%_/-][A-Za-z0-9%_ /-]{0,118}[A-Za-z0-9_/-]")
_MESSAGE = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .,/_:-]{0,198}[A-Za-z0-9._/-]")


def cli(profile, applets, statement):
    """Only accept commands in the exact global/applet hierarchy."""
    if profile not in PROFILES:
        return False
    head, *tail = (*statement.parents, statement.command)
    header = re.fullmatch(r"event manager applet (\S+)", head)
    if not header:
        return False
    name = header[1]
    if not tail:
        if name in applets:
            raise ConfigError("Duplicate event manager applet")
        applets[name] = {"profile": profile, "name": name}
        return True
    if len(tail) != 1 or name not in applets:
        return False
    row = applets[name]
    trigger = (
        r'event syslog(?: occurs ([1-9][0-9]{0,4}))? pattern "([^"]+)"'
        if profile == "nxos"
        else r'event syslog pattern "([^"]+)"(?: occurs ([1-9][0-9]?))?'
    )
    if profile in {"iosxe", "iosxe_sdwan"} and tail[0] == "event none":
        if "manual" in row or "pattern" in row:
            raise ConfigError("Repeated manual event")
        row["manual"] = True
    elif m := re.fullmatch(trigger, tail[0]):
        if "pattern" in row or "manual" in row:
            raise ConfigError("Duplicate EEM syslog detector")
        pattern, count = m.groups()[::-1] if profile == "nxos" else m.groups()
        row["pattern"] = pattern
        if count:
            row["occurs"] = int(count)
    elif m := re.fullmatch(r'action (\S+) syslog(?: priority ([a-z]+))? msg "([^"]+)"', tail[0]):
        action = {"label": m[1], "message": m[3]}
        if m[2]:
            action["priority"] = m[2]
        row.setdefault("eem-notification", []).append(action)
    else:
        return False
    return True


def validate(applets):
    if not isinstance(applets, list) or not applets:
        raise ConfigError("Missing EEM applets")
    patterns = set()
    messages = []
    names = set()
    source = None
    for row in applets:
        if not isinstance(row, dict):
            raise ConfigError("Invalid EEM applet")
        manual_capable = row.get("profile") in ("iosxe", "iosxe_sdwan")
        manual = row.get("manual") is True
        required = {"profile", "name", "eem-notification"}
        if manual:
            required.add("manual")
        else:
            required.add("pattern")
        optional = set() if manual else {"occurs"}
        if not required <= row.keys() <= required | optional:
            raise ConfigError("Invalid EEM applet")
        profile = row["profile"]
        if not isinstance(profile, str) or profile not in PROFILES or source not in (None, profile):
            raise ConfigError("Unsupported or conflicting EEM dialect")
        source = profile
        if (
            not isinstance(row["name"], str)
            or not _NAME.fullmatch(row["name"])
            or row["name"] in names
            or (profile == "iosxe_sdwan" and not manual)
            or (manual and not manual_capable)
            or (
                not manual
                and (not isinstance(row["pattern"], str) or not _PATTERN.fullmatch(row["pattern"]))
            )
        ):
            raise ConfigError("Expected a unique EEM name and literal syslog text")
        names.add(row["name"])
        count = row.get("occurs", 1)
        if type(count) is not int or not 1 <= count <= (65000 if profile == "nxos" else 32):
            raise ConfigError("Unsupported EEM detector count")
        if not manual:
            patterns.add(row["pattern"])
        actions = row["eem-notification"]
        if not isinstance(actions, list) or not actions:
            raise ConfigError("Missing EEM notification")
        labels = set()
        for action in actions:
            if not isinstance(action, dict) or not {"label", "message"} <= action.keys() <= {
                "label",
                "message",
                "priority",
            }:
                raise ConfigError("Invalid EEM action")
            if "priority" in action and (
                (profile == "iosxe_sdwan" and manual)
                or not isinstance(action["priority"], str)
                or action["priority"] not in _PRIORITIES
            ):
                raise ConfigError("Unsupported EEM notification priority")
            label = action["label"]
            if (
                not isinstance(label, str)
                or not _LABEL.fullmatch(label)
                or not isinstance(action["message"], str)
                or not _MESSAGE.fullmatch(action["message"])
            ):
                raise ConfigError("Unsupported EEM notification")
            # Preserve label spelling, but do not alias 1 and 1.0.
            if label.removesuffix(".0") in labels:
                raise ConfigError("Conflicting EEM action labels")
            labels.add(label.removesuffix(".0"))
            messages.append(action["message"])
    if any(pattern in message for pattern in patterns for message in messages):
        raise ConfigError("A modeled notification contains a configured detector pattern")


def lines(profile, applets):
    validate(applets)
    for row in applets:
        if row["profile"] != profile:
            raise ConfigError("EEM applets require their source profile")
        yield "event manager applet " + row["name"]
        if row.get("manual"):
            yield " event none"
        else:
            pattern = f' pattern "{row["pattern"]}"'
            count = f" occurs {row['occurs']}" if "occurs" in row else ""
            yield " event syslog" + (count + pattern if profile == "nxos" else pattern + count)
        for action in row["eem-notification"]:
            priority = " priority " + action["priority"] if "priority" in action else ""
            yield f' action {action["label"]} syslog{priority} msg "{action["message"]}"'
        yield "!"
