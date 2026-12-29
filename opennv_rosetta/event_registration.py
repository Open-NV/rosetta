"""Declaration-only IOS XR EEM registration and literal EOS event-handler subset."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"iosxr", "eos"}
_IDENT = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,31}")
_USER = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,31}")
_BASENAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,58}\.tcl")
_XR_POLICY = re.compile(
    r"event manager policy ([A-Za-z][A-Za-z0-9_.-]{0,58}\.tcl) username ([A-Za-z][A-Za-z0-9_.-]{0,31})"
    r"(?: persist-time (infinite|[1-9][0-9]{0,9}))? type user"
)
_HANDLER = re.compile(r"event-handler ([A-Za-z][A-Za-z0-9_-]{0,31})")
_ACTION = re.compile(r"action bash echo ([A-Za-z][A-Za-z0-9_-]{0,31})")
_INTERFACE_TRIGGER = re.compile(
    r"trigger on-intf (?:ethernet ([1-9][0-9]{0,3})|Ethernet([1-9][0-9]{0,3})) operstatus"
)


def _fail(message="Invalid or unsupported event registration configuration"):
    raise ConfigError(message)


def _validate_xr(data):
    if (
        not isinstance(data, dict)
        or set(data) != {"profile", "eem-policy"}
        or data["profile"] != "iosxr"
    ):
        _fail("Invalid IOS XR EEM policy registration model")
    if not isinstance(data["eem-policy"], list) or not data["eem-policy"]:
        _fail("IOS XR EEM registration needs a policy declaration")
    seen = set()
    for row in data["eem-policy"]:
        if (
            not isinstance(row, dict)
            or set(row) - {"basename", "username", "type", "persist-time"}
            or not {"basename", "username", "type"} <= set(row)
        ):
            _fail("Invalid IOS XR EEM policy metadata")
        if not isinstance(row["basename"], str) or not _BASENAME.fullmatch(row["basename"]):
            _fail("EEM policy must be a safe Tcl basename")
        if (
            not isinstance(row["username"], str)
            or not _USER.fullmatch(row["username"])
            or row["type"] != "user"
        ):
            _fail("Only a literal user EEM policy registration is modeled")
        if (
            "persist-time" in row
            and row["persist-time"] != "infinite"
            and (type(row["persist-time"]) is not int or not 1 <= row["persist-time"] <= 999999999)
        ):
            _fail("Invalid IOS XR EEM authentication persist-time")
        if row["basename"] in seen:
            _fail("Duplicate IOS XR EEM policy basename")
        seen.add(row["basename"])


def _validate_eos(data):
    if (
        not isinstance(data, dict)
        or set(data) != {"profile", "event-handler"}
        or data["profile"] != "eos"
    ):
        _fail("Invalid EOS event-handler model")
    rows = data["event-handler"]
    if not isinstance(rows, list) or not rows:
        _fail("EOS event registration needs a handler")
    names = set()
    for row in rows:
        if (
            not isinstance(row, dict)
            or set(row) - {"name", "action", "message", "trigger", "interface", "delay"}
            or not {"name", "action", "message", "trigger"} <= set(row)
        ):
            _fail("Invalid EOS event-handler declaration")
        if (
            not isinstance(row["name"], str)
            or not _IDENT.fullmatch(row["name"])
            or row["name"] in names
        ):
            _fail("Invalid or duplicate EOS event-handler name")
        names.add(row["name"])
        if (
            row["action"] != "echo"
            or not isinstance(row["message"], str)
            or not _IDENT.fullmatch(row["message"])
        ):
            _fail("Only one literal inert echo token is modeled for EOS")
        if row["trigger"] == "onboot":
            if "interface" in row:
                _fail("Boot trigger cannot carry an interface")
        elif row["trigger"] == "interface-operstatus":
            if type(row.get("interface")) is not int or not 1 <= row["interface"] <= 9999:
                _fail("Interface status trigger needs an Ethernet port number")
        else:
            _fail("Unsupported EOS event trigger")
        if "delay" in row and (type(row["delay"]) is not int or not 0 <= row["delay"] <= 86400):
            _fail("EOS event delay must be between 0 and 86400 seconds")


class Projection:
    """Consume only XR EEM registrations or EOS literal echo event handlers."""

    def __init__(self, profile):
        if profile not in {"iosxr", "eos"}:
            _fail("Unsupported event registration profile")
        self.profile = profile
        self.rows = []
        self.open_handler = None

    def consume(self, statement):
        command, parents = statement.command, statement.parents
        if self.profile == "iosxr":
            if not parents and command.startswith("event manager policy"):
                match = _XR_POLICY.fullmatch(command)
                if not match:
                    _fail("Unsupported IOS XR EEM policy registration syntax")
                row = {"basename": match[1], "username": match[2], "type": "user"}
                if match[3]:
                    row["persist-time"] = match[3] if match[3] == "infinite" else int(match[3])
                self.rows.append(row)
                return True
            return False

        if not parents:
            self.open_handler = None
            if command.startswith("event-handler "):
                match = _HANDLER.fullmatch(command)
                if not match:
                    _fail("Invalid EOS event-handler name")
                if any(row["name"] == match[1] for row in self.rows):
                    _fail("Duplicate EOS event-handler name")
                self.open_handler = {"name": match[1]}
                self.rows.append(self.open_handler)
                return True
            return False

        if parents[0].startswith("event-handler "):
            match = _HANDLER.fullmatch(parents[0])
            if (
                not match
                or self.open_handler is None
                or self.open_handler["name"] != match[1]
                or len(parents) != 1
            ):
                _fail("Unsupported EOS event-handler hierarchy")
            row = self.open_handler
            if action := _ACTION.fullmatch(command):
                if "message" in row:
                    _fail("Duplicate EOS event-handler action")
                row.update({"action": "echo", "message": action[1]})
                return True
            if command == "trigger onboot":
                if "trigger" in row:
                    _fail("Duplicate EOS event trigger")
                row["trigger"] = "onboot"
                return True
            if trigger := _INTERFACE_TRIGGER.fullmatch(command):
                if "trigger" in row:
                    _fail("Duplicate EOS event trigger")
                row.update(
                    {
                        "trigger": "interface-operstatus",
                        "interface": int(trigger[1] or trigger[2]),
                    }
                )
                return True
            if delay := re.fullmatch(r"delay (0|[1-9][0-9]{0,4})", command):
                if "delay" in row:
                    _fail("Duplicate EOS event delay")
                row["delay"] = int(delay[1])
                return True
            _fail("Only literal echo, onboot/interface trigger, and optional delay are modeled")
        return False

    def data(self):
        if not self.rows:
            return None
        data = (
            {"profile": self.profile, "eem-policy": self.rows}
            if self.profile == "iosxr"
            else {"profile": self.profile, "event-handler": self.rows}
        )
        if self.profile == "iosxr":
            _validate_xr(data)
        else:
            _validate_eos(data)
        return data


def validate(data):
    if isinstance(data, dict) and data.get("profile") == "iosxr":
        _validate_xr(data)
    elif isinstance(data, dict) and data.get("profile") == "eos":
        _validate_eos(data)
    else:
        _fail("Unsupported event registration profile")


def render(profile, data):
    validate(data)
    if profile != data["profile"]:
        _fail("Event registration profile mismatch")
    if profile == "iosxr":
        return "".join(
            f"event manager policy {row['basename']} username {row['username']}"
            + (f" persist-time {row['persist-time']}" if "persist-time" in row else "")
            + " type user"
            + "\n"
            for row in data["eem-policy"]
        )
    lines = []
    for row in data["event-handler"]:
        lines.extend([f"event-handler {row['name']}", f" action bash echo {row['message']}"])
        lines.append(
            " trigger onboot"
            if row["trigger"] == "onboot"
            else f" trigger on-intf ethernet {row['interface']} operstatus"
        )
        if "delay" in row:
            lines.append(f" delay {row['delay']}")
    return "\n".join(lines) + "\n"
