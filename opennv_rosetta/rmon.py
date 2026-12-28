"""Bounded Cisco RMON alarm and local-log configuration projection."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"ios", "iosxe", "nxos"}
_NAME = re.compile(r"[A-Za-z0-9_.-]{1,32}")
_MIB_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.]*")
_OID = re.compile(r"(?:[0-9]+\.)+[0-9]+")
_UINT = re.compile(r"(?:0|[1-9][0-9]*)")
_ALARM = re.compile(
    r"rmon alarm ([1-9][0-9]{0,4}) (\S+) ([1-9][0-9]{0,9}) (absolute|delta) "
    r"rising-threshold ([0-9]+)(?: ([1-9][0-9]{0,4}))? "
    r"falling-threshold ([0-9]+)(?: ([1-9][0-9]{0,4}))?"
    r"(?: owner ([A-Za-z0-9_.-]{1,32}))?"
)
_EVENT_IOS = re.compile(
    r"rmon event ([1-9][0-9]{0,4}) log"
    r'(?: description "([A-Za-z0-9 _.:-]{1,64})")?'
    r"(?: owner ([A-Za-z0-9_.-]{1,32}))?"
)
_EVENT_NXOS = re.compile(r"rmon event ([1-9][0-9]{0,4}) log(?: owner ([A-Za-z0-9_.-]{1,32}))?")


def _require(ok, message="Invalid or unsupported RMON configuration"):
    if not ok:
        raise ConfigError(message)


def _number(value, low, high, label):
    _require(
        isinstance(value, int) and not isinstance(value, bool) and low <= value <= high,
        f"Invalid RMON {label}",
    )
    return value


def _index(value, label):
    return _number(value, 1, 65535, label)


def _name(value, label):
    _require(isinstance(value, str) and _NAME.fullmatch(value) is not None, f"Invalid RMON {label}")
    return value


def _mib(value, profile):
    _require(isinstance(value, str), "Invalid RMON MIB object")
    _require(len(value) <= 256 and ".." not in value and not value.endswith("."))
    if _OID.fullmatch(value):
        _require(all(len(part) <= 10 and int(part) <= 4294967295 for part in value.split(".")))
    if profile == "nxos":
        _require(_OID.fullmatch(value) is not None, "NX-OS RMON requires a dotted numeric MIB OID")
        parts = value.split(".")
        _require(
            len(parts) >= 2 and all(part == "0" or not part.startswith("0") for part in parts),
            "RMON OID must be canonical",
        )
        _require(
            int(parts[0]) <= 2 and (int(parts[0]) == 2 or int(parts[1]) <= 39),
            "Invalid RMON OID root",
        )
    else:
        _require(
            _MIB_NAME.fullmatch(value) is not None or _OID.fullmatch(value) is not None,
            "Invalid IOS RMON MIB object",
        )
    return value


class Projection:
    def __init__(self, profile: str):
        _require(
            isinstance(profile, str) and profile in PROFILES,
            "RMON supports classic IOS, autonomous IOS XE, or NX-OS",
        )
        self.profile = profile
        self.alarms = []
        self.events = []
        self._alarm_ids = set()
        self._event_ids = set()

    def consume(self, statement) -> bool:
        command, parents = statement.command, statement.parents
        if parents or not command.startswith("rmon "):
            return False
        alarm = _ALARM.fullmatch(command)
        if alarm:
            idx, mib, interval, kind, rising, rise_event, falling, fall_event, owner = (
                alarm.groups()
            )
            index = _index(int(idx), "alarm index")
            _require(index not in self._alarm_ids, "Repeated RMON alarm index")
            mib = _mib(mib, self.profile)
            interval = _number(int(interval), 1, 2147483647, "sample interval")
            rising = _number(int(rising), 0, 2147483647, "rising threshold")
            falling = _number(int(falling), 0, 2147483647, "falling threshold")
            _require(falling < rising, "RMON falling threshold must be less than rising threshold")
            row = {
                "index": index,
                "mib-object": mib,
                "interval": interval,
                "sample-type": kind,
                "rising-threshold": rising,
                "falling-threshold": falling,
            }
            if rise_event:
                row["rising-event"] = _index(int(rise_event), "rising event index")
            if fall_event:
                row["falling-event"] = _index(int(fall_event), "falling event index")
            if owner:
                row["owner"] = _name(owner, "alarm owner")
            self._alarm_ids.add(index)
            self.alarms.append(row)
            return True
        event = (
            _EVENT_NXOS.fullmatch(command)
            if self.profile == "nxos"
            else _EVENT_IOS.fullmatch(command)
        )
        if event:
            if self.profile == "nxos":
                idx, owner = event.groups()
                description = None
            else:
                idx, description, owner = event.groups()
            index = _index(int(idx), "event index")
            _require(index not in self._event_ids, "Repeated RMON event index")
            row = {"index": index, "log": True}
            if description is not None:
                row["description"] = description
            if owner:
                row["owner"] = _name(owner, "event owner")
            self._event_ids.add(index)
            self.events.append(row)
            return True
        raise ConfigError("Malformed or unsupported global RMON command")

    def data(self):
        if not (self.alarms or self.events):
            return None
        result = {"profile": self.profile}
        if self.alarms:
            result["alarm"] = [dict(row) for row in self.alarms]
        if self.events:
            result["event"] = [dict(row) for row in self.events]
        validate(result)
        return result


def validate(subtree):
    _require(
        isinstance(subtree, dict)
        and isinstance(subtree.get("profile"), str)
        and subtree["profile"] in PROFILES
    )
    _require(set(subtree) <= {"profile", "alarm", "event"})
    alarms = subtree.get("alarm", [])
    events = subtree.get("event", [])
    _require(isinstance(alarms, list) and isinstance(events, list))
    seen_alarms = set()
    for row in alarms:
        _require(
            isinstance(row, dict)
            and set(row)
            <= {
                "index",
                "mib-object",
                "interval",
                "sample-type",
                "rising-threshold",
                "falling-threshold",
                "rising-event",
                "falling-event",
                "owner",
            }
            and {
                "index",
                "mib-object",
                "interval",
                "sample-type",
                "rising-threshold",
                "falling-threshold",
            }
            <= set(row)
        )
        idx = _index(row["index"], "alarm index")
        _require(idx not in seen_alarms, "Repeated RMON alarm index")
        seen_alarms.add(idx)
        _mib(row["mib-object"], subtree["profile"])
        _number(row["interval"], 1, 2147483647, "sample interval")
        _require(row["sample-type"] in {"absolute", "delta"}, "Invalid RMON sample type")
        rising = _number(row["rising-threshold"], 0, 2147483647, "rising threshold")
        falling = _number(row["falling-threshold"], 0, 2147483647, "falling threshold")
        _require(falling < rising, "RMON falling threshold must be less than rising threshold")
        for field in ("rising-event", "falling-event"):
            if field in row:
                _index(row[field], field)
        if "owner" in row:
            _name(row["owner"], "alarm owner")
    seen_events = set()
    for row in events:
        _require(
            isinstance(row, dict)
            and set(row) <= {"index", "log", "description", "owner"}
            and {"index", "log"} <= set(row)
        )
        idx = _index(row["index"], "event index")
        _require(idx not in seen_events, "Repeated RMON event index")
        seen_events.add(idx)
        _require(row["log"] is True, "Only local RMON logging events are supported")
        if "description" in row:
            _require(
                subtree["profile"] != "nxos", "NX-OS local log description syntax is not modeled"
            )
            _require(
                isinstance(row["description"], str)
                and re.fullmatch(r"[A-Za-z0-9 _.:-]{1,64}", row["description"]) is not None,
                "Invalid RMON event description",
            )
        if "owner" in row:
            _name(row["owner"], "event owner")
    _require(bool(alarms or events), "Empty RMON configuration")


def render(profile, subtree) -> str:
    validate(subtree)
    _require(profile == subtree["profile"], "RMON data requires its source profile")
    lines = []
    for row in subtree.get("alarm", []):
        command = (
            f"rmon alarm {row['index']} {row['mib-object']} {row['interval']} "
            f"{row['sample-type']} rising-threshold {row['rising-threshold']}"
        )
        if "rising-event" in row:
            command += f" {row['rising-event']}"
        command += f" falling-threshold {row['falling-threshold']}"
        if "falling-event" in row:
            command += f" {row['falling-event']}"
        if "owner" in row:
            command += f" owner {row['owner']}"
        lines.append(command + "\n")
    for row in subtree.get("event", []):
        command = f"rmon event {row['index']} log"
        if "description" in row and profile != "nxos":
            command += f' description "{row["description"]}"'
        if "owner" in row:
            command += f" owner {row['owner']}"
        lines.append(command + "\n")
    return "".join(lines)
