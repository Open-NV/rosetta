"""Strict non-secret management line and serial-console configuration subset."""

from __future__ import annotations

import re
import shlex

from .model import ConfigError

PROFILES = {"ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr", "eos", "vyos", "sonic"}
_UINT = re.compile(r"(?:0|[1-9][0-9]{0,4})\Z")
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,63}\Z")
_SSH_LIMITS = {"ssh-connection-limit": 100, "ssh-per-host-limit": 20}


def _fail():
    raise ConfigError("Unsupported console or management-line configuration")


def _int(value, low, high):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        _fail()
    return value


def _line_name(profile, header):
    if profile == "iosxe_sdwan":
        return {"line console 0": "console:0", "line vty 0 4": "vty:0-4"}.get(header)
    if profile in {"ios", "iosxe"}:
        if header == "line console 0" or (profile == "iosxe" and header == "line con 0"):
            return "console:0"
        if match := re.fullmatch(r"line vty ([0-9]{1,2}) ([0-9]{1,2})", header):
            start, end = int(match[1]), int(match[2])
            if start > end or end > 31:
                _fail()
            return f"vty:{start}-{end}"
    elif profile == "nxos":
        if header == "line console":
            return "console"
        if header == "line vty":
            return "vty"
    elif profile == "iosxr":
        if header in {"line console", "line default"}:
            return header.removeprefix("line ")
    elif profile == "eos":
        if header == "management console":
            return "management-console"
        if header == "management ssh":
            return "management-ssh"
    return None


def _ranges_overlap(a, b):
    if a == b:
        return True
    if a.startswith("vty:") and b.startswith("vty:"):
        a0, a1 = map(int, a[4:].split("-"))
        b0, b1 = map(int, b[4:].split("-"))
        return max(a0, b0) <= min(a1, b1)
    return False


class Projection:
    def __init__(self, platform):
        if not isinstance(platform, str) or platform not in PROFILES:
            raise ConfigError("Unsupported console profile")
        self.platform = platform
        self.lines = {}
        self.ports = {}
        self.switch = None

    def _line(self, name):
        for existing in self.lines:
            if _ranges_overlap(existing, name):
                _fail()
        self.lines[name] = {"name": name}

    def consume(self, stmt):
        if self.platform == "sonic":
            return self._sonic(stmt)
        if self.platform == "vyos":
            return self._vyos(stmt)

        header = stmt.parents[0] if stmt.parents else stmt.command
        name = _line_name(self.platform, header)
        if name is None:
            return False
        if len(stmt.parents) > 1:
            _fail()
        if not stmt.parents:
            self._line(name)
            return True
        if name not in self.lines:
            _fail()
        row = self.lines[name]
        line = stmt.command
        if match := re.fullmatch(r"exec-timeout ([0-9]{1,4}) ([0-9]{1,2})", line):
            if self.platform == "eos":
                _fail()
            minutes, seconds = map(int, match.groups())
            if minutes > 1440 or seconds > 59 or minutes * 60 + seconds == 0:
                _fail()
            values = {"exec-timeout-minutes": minutes, "exec-timeout-seconds": seconds}
        elif match := re.fullmatch(r"exec-timeout ([0-9]{1,4})", line):
            if self.platform not in {"nxos", "iosxe_sdwan"}:
                _fail()
            minutes = int(match[1])
            if not 1 <= minutes <= 1440:
                _fail()
            values = {"exec-timeout-minutes": minutes}
        elif self.platform == "eos" and (match := re.fullmatch(r"idle-timeout ([0-9]{1,5})", line)):
            minutes = int(match[1])
            if not 1 <= minutes <= 86400:
                _fail()
            values = {"idle-timeout-minutes": minutes}
        elif self.platform == "nxos" and (
            match := re.fullmatch(r"session-limit ([0-9]{1,2})", line)
        ):
            limit = int(match[1])
            if not 1 <= limit <= 32 or name != "vty":
                _fail()
            values = {"session-limit": limit}
        elif (
            self.platform == "eos"
            and name == "management-ssh"
            and (match := re.fullmatch(r"connection (limit|per-host) ([0-9]{1,3})", line))
        ):
            key = "ssh-connection-limit" if match[1] == "limit" else "ssh-per-host-limit"
            values = {key: _int(int(match[2]), 1, _SSH_LIMITS[key])}
        elif (
            self.platform == "eos"
            and name == "management-ssh"
            and (
                match := re.fullmatch(
                    r"(ip|ipv6) access-group ([A-Za-z0-9][A-Za-z0-9_.-]{0,63}) in", line
                )
            )
        ):
            key = "ssh-ipv4-access-list" if match[1] == "ip" else "ssh-ipv6-access-list"
            values = {key: match[2]}
        elif self.platform == "iosxe_sdwan" and line == "transport output ssh":
            values = {"transport-output": ["ssh"]}
        elif self.platform in {"ios", "iosxe", "iosxe_sdwan"} and line == "transport input ssh":
            if not name.startswith("vty:"):
                _fail()
            values = {"transport-input": ["ssh"]}
        elif self.platform in {"ios", "iosxe"} and (
            match := re.fullmatch(r"access-class ([A-Za-z0-9_.-]{1,64}) in", line)
        ):
            if not name.startswith("vty:"):
                _fail()
            values = {"access-class": match[1], "access-class-direction": "in"}
        else:
            _fail()
        if set(row) & set(values):
            _fail()
        row.update(values)
        return True

    def _vyos(self, stmt):
        if not stmt.command.startswith("set system console device "):
            return False
        words = stmt.fields
        if (
            not isinstance(words, tuple)
            or len(words) != 7
            or words[:4] != ("set", "system", "console", "device")
            or words[5] != "speed"
        ):
            _fail()
        device, speed = words[4], words[6]
        if not re.fullmatch(r"(?:ttyS|ttyAMA)[0-9]{1,2}", device) or speed not in {
            "1200",
            "2400",
            "4800",
            "9600",
            "19200",
            "38400",
            "57600",
            "115200",
        }:
            _fail()
        name = f"serial:{device}"
        if name in self.lines:
            _fail()
        self.lines[name] = {"name": name, "speed": int(speed)}
        return True

    def _sonic(self, stmt):
        if not stmt.parents:
            return False
        table = stmt.parents[0]
        if table == "CONSOLE_PORT":
            if not re.fullmatch(r"[1-9][0-9]{0,4}", stmt.command) or not isinstance(
                stmt.fields, dict
            ):
                _fail()
            name = int(stmt.command)
            if name in self.ports:
                _fail()
            fields = stmt.fields
            allowed = {
                "baud_rate",
                "flow_control",
                "logging_enabled",
                "logrotate_count",
                "logrotate_size",
            }
            if set(fields) - allowed:
                _fail()
            row = {"name": name}
            if "baud_rate" in fields:
                if not isinstance(fields["baud_rate"], str) or not re.fullmatch(
                    r"[1-9][0-9]{2,5}", fields["baud_rate"]
                ):
                    _fail()
                row["baud-rate"] = int(fields["baud_rate"])
            if "flow_control" in fields:
                if fields["flow_control"] not in {"0", "1"}:
                    _fail()
                row["flow-control"] = fields["flow_control"] == "1"
            if "logging_enabled" in fields:
                if fields["logging_enabled"] != "no":
                    _fail()
                row["logging-enabled"] = False
            if "logrotate_count" in fields:
                if not isinstance(fields["logrotate_count"], str) or not re.fullmatch(
                    r"[1-9][0-9]{0,2}", fields["logrotate_count"]
                ):
                    _fail()
                row["logrotate-count"] = int(fields["logrotate_count"])
            if "logrotate_size" in fields:
                if not isinstance(fields["logrotate_size"], str) or not re.fullmatch(
                    r"[1-9][0-9]{0,5}[kKMG]?", fields["logrotate_size"]
                ):
                    _fail()
                row["logrotate-size"] = fields["logrotate_size"]
            self.ports[name] = row
            return True
        if table == "CONSOLE_SWITCH":
            if stmt.command != "console_mgmt" or not isinstance(stmt.fields, dict):
                _fail()
            if (
                set(stmt.fields) - {"enabled"}
                or stmt.fields.get("enabled") != "no"
                or self.switch is not None
            ):
                _fail()
            self.switch = {"enabled": False}
            return True
        return False

    def data(self):
        if not (self.lines or self.ports or self.switch is not None):
            return None
        result = {"profile": self.platform}
        if self.lines:
            result["line"] = list(self.lines.values())
        if self.ports:
            result["remote-console-port"] = list(self.ports.values())
        if self.switch is not None:
            result["console-switch"] = self.switch
        validate(result)
        return result


def validate(data):
    if not isinstance(data, dict) or set(data) - {
        "profile",
        "line",
        "remote-console-port",
        "console-switch",
    }:
        _fail()
    profile = data.get("profile")
    if not isinstance(profile, str) or profile not in PROFILES:
        _fail()
    if not any(key in data for key in ("line", "remote-console-port", "console-switch")):
        _fail()
    lines = data.get("line", [])
    if not isinstance(lines, list):
        _fail()
    seen = []
    for row in lines:
        if not isinstance(row, dict) or set(row) - {
            "name",
            "exec-timeout-minutes",
            "exec-timeout-seconds",
            "idle-timeout-minutes",
            "transport-input",
            "transport-output",
            "access-class",
            "access-class-direction",
            "session-limit",
            "ssh-connection-limit",
            "ssh-per-host-limit",
            "ssh-ipv4-access-list",
            "ssh-ipv6-access-list",
            "speed",
        }:
            _fail()
        name = row.get("name")
        if not isinstance(name, str) or name in seen:
            _fail()
        if profile != "vyos" and _line_name(profile, _header(profile, name)) != name:
            _fail()
        if profile == "vyos" and not re.fullmatch(r"serial:(?:ttyS|ttyAMA)[0-9]{1,2}", name):
            _fail()
        for previous in seen:
            if _ranges_overlap(previous, name):
                _fail()
        seen.append(name)
        if "exec-timeout-minutes" in row:
            if profile not in {"ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr"}:
                _fail()
            _int(row["exec-timeout-minutes"], 0, 1440)
            seconds = row.get("exec-timeout-seconds", 0)
            _int(seconds, 0, 59)
            if profile == "nxos" and "exec-timeout-seconds" in row:
                _fail()
            if row["exec-timeout-minutes"] * 60 + seconds == 0:
                _fail()
        elif "exec-timeout-seconds" in row:
            _fail()
        if "idle-timeout-minutes" in row:
            if profile != "eos" or name not in {"management-console", "management-ssh"}:
                _fail()
            _int(row["idle-timeout-minutes"], 1, 86400)
        if profile == "iosxe_sdwan" and len(row) == 1:
            _fail()
        if "transport-output" in row:
            if profile != "iosxe_sdwan" or row["transport-output"] != ["ssh"]:
                _fail()
        if "transport-input" in row:
            if (
                profile not in {"ios", "iosxe", "iosxe_sdwan"}
                or not name.startswith("vty:")
                or row["transport-input"] != ["ssh"]
            ):
                _fail()
        if "access-class" in row:
            if (
                profile not in {"ios", "iosxe"}
                or not name.startswith("vty:")
                or row.get("access-class-direction") != "in"
                or not isinstance(row["access-class"], str)
                or not _NAME.fullmatch(row["access-class"])
            ):
                _fail()
        elif "access-class-direction" in row:
            _fail()
        if "session-limit" in row:
            if profile != "nxos" or name != "vty":
                _fail()
            _int(row["session-limit"], 1, 32)
        for key in _SSH_LIMITS:
            if key in row:
                if profile != "eos" or name != "management-ssh":
                    _fail()
                _int(row[key], 1, _SSH_LIMITS[key])
        for key in ("ssh-ipv4-access-list", "ssh-ipv6-access-list"):
            if key in row and (
                profile != "eos"
                or name != "management-ssh"
                or not isinstance(row[key], str)
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", row[key])
            ):
                _fail()
        if "speed" in row:
            if (
                profile != "vyos"
                or not name.startswith("serial:")
                or row["speed"] not in {1200, 2400, 4800, 9600, 19200, 38400, 57600, 115200}
            ):
                _fail()
    ports = data.get("remote-console-port", [])
    if profile != "sonic" and ports:
        _fail()
    if not isinstance(ports, list):
        _fail()
    port_names = set()
    for row in ports:
        if not isinstance(row, dict) or set(row) - {
            "name",
            "baud-rate",
            "flow-control",
            "logging-enabled",
            "logrotate-count",
            "logrotate-size",
        }:
            _fail()
        name = _int(row.get("name"), 1, 65535)
        if name in port_names:
            _fail()
        port_names.add(name)
        if "baud-rate" in row:
            _int(row["baud-rate"], 1200, 115200)
            if row["baud-rate"] not in {1200, 2400, 4800, 9600, 19200, 38400, 57600, 115200}:
                _fail()
        if "flow-control" in row and not isinstance(row["flow-control"], bool):
            _fail()
        if row.get("logging-enabled", False) is not False:
            _fail()
        if "logrotate-count" in row:
            _int(row["logrotate-count"], 1, 100)
        if "logrotate-size" in row and (
            not isinstance(row["logrotate-size"], str)
            or not re.fullmatch(r"[1-9][0-9]{0,5}[kKMG]?", row["logrotate-size"])
        ):
            _fail()
    if "console-switch" in data:
        if profile != "sonic" or data["console-switch"] != {"enabled": False}:
            _fail()
    return True


def _header(profile, name):
    if profile in {"ios", "iosxe", "iosxe_sdwan"}:
        if name == "console:0":
            return "line console 0"
        if match := re.fullmatch(r"vty:([0-9]+)-([0-9]+)", name):
            return f"line vty {match[1]} {match[2]}"
    if profile == "nxos":
        return {"console": "line console", "vty": "line vty"}.get(name, "")
    if profile == "iosxr":
        return f"line {name}" if name in {"console", "default"} else ""
    if profile == "eos":
        return {"management-console": "management console", "management-ssh": "management ssh"}.get(
            name, ""
        )
    return ""


def config_db(data):
    validate(data)
    if data["profile"] != "sonic":
        _fail()
    result = {}
    if data.get("remote-console-port"):
        result["CONSOLE_PORT"] = {}
        for row in data["remote-console-port"]:
            values = {}
            for key, native in (
                ("baud-rate", "baud_rate"),
                ("flow-control", "flow_control"),
                ("logging-enabled", "logging_enabled"),
                ("logrotate-count", "logrotate_count"),
                ("logrotate-size", "logrotate_size"),
            ):
                if key in row:
                    value = row[key]
                    if key == "flow-control":
                        value = "1" if value else "0"
                    if key == "logging-enabled":
                        value = "yes" if value else "no"
                    values[native] = str(value)
            result["CONSOLE_PORT"][str(row["name"])] = values
    if "console-switch" in data:
        result["CONSOLE_SWITCH"] = {"console_mgmt": {"enabled": "no"}}
    return result


def render(platform, data):
    validate(data)
    if data["profile"] != platform:
        _fail()
    if platform == "sonic":
        import json

        return json.dumps(config_db(data), indent=2, sort_keys=True) + "\n"
    lines = []
    for row in sorted(data.get("line", []), key=lambda item: item["name"]):
        name = row["name"]
        if platform == "vyos":
            device = name.removeprefix("serial:")
            lines.append(f"set system console device {shlex.quote(device)} speed {row['speed']}")
            continue
        lines.append(_header(platform, name))
        if "exec-timeout-minutes" in row:
            timeout = str(row["exec-timeout-minutes"])
            if platform != "nxos" and (platform != "iosxe_sdwan" or "exec-timeout-seconds" in row):
                timeout += " " + str(row.get("exec-timeout-seconds", 0))
            lines.append(f" exec-timeout {timeout}")
        if "idle-timeout-minutes" in row:
            lines.append(f" idle-timeout {row['idle-timeout-minutes']}")
        if "session-limit" in row:
            lines.append(f" session-limit {row['session-limit']}")
        for key, keyword in (("ssh-connection-limit", "limit"), ("ssh-per-host-limit", "per-host")):
            if key in row:
                lines.append(f" connection {keyword} {row[key]}")
        for key, keyword in (("ssh-ipv4-access-list", "ip"), ("ssh-ipv6-access-list", "ipv6")):
            if key in row:
                lines.append(f" {keyword} access-group {row[key]} in")
        if "transport-input" in row:
            lines.append(" transport input ssh")
        if "transport-output" in row:
            lines.append(" transport output ssh")
        if "access-class" in row:
            lines.append(f" access-class {row['access-class']} in")
    return "\n".join(lines) + ("\n" if lines else "")
