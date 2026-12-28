"""IOS XR SPAN file destinations, ERSPAN endpoint references and explicit Ethernet source attachments."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"iosxr"}
_NAME = r"[A-Za-z][A-Za-z0-9_.-]{0,30}"
_PORT = r"(?:(?:TenGigE|TwentyFiveGigE|FortyGigE|HundredGigE|FourHundredGigE)[0-9]+/[0-9]+/[0-9]+/[0-9]+|Bundle-Ether[1-9][0-9]{0,4})(?:\.[1-9][0-9]{0,4})?"
_TUNNEL = r"tunnel-ip[1-9][0-9]{0,4}"


def require(condition):
    if not condition:
        raise ConfigError("Unsupported or incomplete XR traffic mirroring configuration")


def validate(data):
    require(
        isinstance(data, dict)
        and set(data) == {"profile", "session"}
        and data["profile"] == "iosxr"
    )
    require(isinstance(data["session"], list) and data["session"])
    ids, ports = set(), set()
    file_sessions = 0
    for row in data["session"]:
        require(
            isinstance(row, dict)
            and set(row) in ({"name", "destination", "source"}, {"name", "file", "source"})
        )
        name = row["name"]
        require(isinstance(name, str) and re.fullmatch(_NAME, name) and name not in ids)
        ids.add(name)
        if "file" in row:
            file_sessions += 1
            settings = row["file"]
            require(isinstance(settings, dict) and set(settings) <= {"size-kb", "buffer-type"})
            if "size-kb" in settings:
                require(type(settings["size-kb"]) is int and 1 <= settings["size-kb"] <= 1000)
            if "buffer-type" in settings:
                require(settings["buffer-type"] in ("linear", "circular"))
        else:
            require(
                isinstance(row["destination"], str) and re.fullmatch(_TUNNEL, row["destination"])
            )
        require(isinstance(row["source"], list) and row["source"])
        for source in row["source"]:
            require(
                isinstance(source, dict)
                and "interface" in source
                and set(source) <= {"interface", "receive-only", "port-level", "file-direction"}
            )
            interface = source["interface"]
            require(
                isinstance(interface, str)
                and re.fullmatch(_PORT, interface)
                and interface not in ports
            )
            ports.add(interface)
            if "file" in row:
                require(
                    "receive-only" not in source
                    and source.get("file-direction") in ("rx-only", "tx-only", "both")
                )
            else:
                require("file-direction" not in source)
                require(source.get("receive-only") is True or source.get("port-level") is True)
            for field in ("receive-only", "port-level"):
                if field in source:
                    require(source[field] is True)
            if "port-level" in source:
                require("." not in interface and not interface.startswith("Bundle-Ether"))
    if file_sessions:
        require(file_sessions <= 4 and len(ports) <= 100)


class Projection:
    def __init__(self, profile):
        require(profile == "iosxr")
        self.sessions = {}
        self.bindings = []

    def consume(self, statement):
        line, parents = statement.command, statement.parents
        if not parents and (match := re.fullmatch(rf"monitor-session ({_NAME}) ethernet", line)):
            require(match[1] not in self.sessions)
            self.sessions[match[1]] = {"name": match[1], "source": []}
            return True
        if len(parents) == 1 and (
            header := re.fullmatch(rf"monitor-session ({_NAME}) ethernet", parents[0])
        ):
            dest = re.fullmatch(rf"destination interface ({_TUNNEL})", line)
            row = self.sessions.get(header[1])
            require(row is not None and not row.keys() & {"destination", "file"})
            if dest:
                row["destination"] = dest[1]
            else:
                match = re.fullmatch(
                    r"destination file(?: size ([1-9][0-9]{0,3}))?(?: buffer-type (linear|circular))?",
                    line,
                )
                require(match is not None)
                row["file"] = {}
                if match[1]:
                    row["file"]["size-kb"] = int(match[1])
                if match[2]:
                    row["file"]["buffer-type"] = match[2]
            return True
        if (
            len(parents) == 1
            and (port := re.fullmatch(rf"interface ({_PORT})", parents[0]))
            and (
                binding := re.fullmatch(
                    rf"monitor-session ({_NAME}) ethernet(?: direction (rx-only|tx-only|both))?( port-level)?",
                    line,
                )
            )
        ):
            source = {"interface": port[1]}
            if binding[2]:
                source["direction"] = binding[2]
            if binding[3]:
                source["port-level"] = True
            self.bindings.append((binding[1], source))
            return True
        return False

    def data(self):
        if not self.sessions and not self.bindings:
            return None
        sessions = {k: {**v, "source": []} for k, v in self.sessions.items()}
        for name, source in self.bindings:
            require(name in sessions)
            row = dict(source)
            direction = row.pop("direction", None)
            if "file" in sessions[name]:
                row["file-direction"] = direction
            elif direction is not None:
                require(direction == "rx-only")
                row["receive-only"] = True
            sessions[name]["source"].append(row)
        data = {"profile": "iosxr", "session": list(sessions.values())}
        validate(data)
        return data


def render(profile, data):
    require(profile == "iosxr")
    validate(data)
    lines = []
    for row in data["session"]:
        lines.append(f"monitor-session {row['name']} ethernet")
        if "file" in row:
            settings = row["file"]
            command = " destination file"
            if "size-kb" in settings:
                command += f" size {settings['size-kb']}"
            if "buffer-type" in settings:
                command += f" buffer-type {settings['buffer-type']}"
        else:
            command = f" destination interface {row['destination']}"
        lines.extend([command, "!"])
    return "\n".join(lines) + "\n"


def interface_names(data):
    return {source["interface"] for row in data["session"] for source in row["source"]}


def interface_lines(profile, name, data):
    require(profile == "iosxr")
    for row in data["session"]:
        for source in row["source"]:
            if source["interface"] == name:
                suffix = " direction rx-only" if source.get("receive-only") else ""
                if "file-direction" in source:
                    suffix = f" direction {source['file-direction']}"
                if source.get("port-level"):
                    suffix += " port-level"
                return [f"monitor-session {row['name']} ethernet{suffix}"]
    return []
