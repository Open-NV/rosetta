"""Bounded IOS XR nV satellite declaration and fabric-link projection."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"iosxr"}
_ID = re.compile(r"satellite (0|[1-9][0-9]*)", re.ASCII)
_INTERFACE = re.compile(r"interface (HundredGigE[0-9]+(?:/[0-9]+){3})", re.ASCII)
_TYPE = re.compile(r"type ([A-Z0-9-]+)", re.ASCII)
_SERIAL = re.compile(r"serial-number ([A-Za-z0-9]+)", re.ASCII)
_REMOTE = re.compile(r"remote-ports TenGigE (0/0/[0-9]+)", re.ASCII)
_TYPES = {"8011-4G24Y4H-I", "8011-32Y8L2H2FH"}


def _require(ok, message="Invalid or unsupported IOS XR nV satellite configuration"):
    if not ok:
        raise ConfigError(message)


def _satellite_id(value):
    _require(
        type(value) is int and 100 <= value <= 65534,
        "IOS XR satellite ID must be 100 through 65534",
    )
    return value


def _parse_id(value):
    _require(
        isinstance(value, str) and re.fullmatch(r"(?:0|[1-9][0-9]{0,4})", value, re.ASCII),
        "Invalid IOS XR satellite ID",
    )
    return _satellite_id(int(value))


def _interface(value):
    _require(
        isinstance(value, str)
        and re.fullmatch(r"HundredGigE[0-9]+(?:/[0-9]+){3}", value, re.ASCII),
        "Invalid IOS XR nV fabric interface",
    )
    slots = value.removeprefix("HundredGigE").split("/")
    _require(
        all(slot == "0" or not slot.startswith("0") for slot in slots),
        "IOS XR nV interface slots must not contain leading zeroes",
    )
    return value


def _remote(value):
    _require(
        isinstance(value, str) and re.fullmatch(r"0/0/[0-9]{1,2}", value, re.ASCII),
        "Invalid IOS XR TenGigE remote port",
    )
    number = int(value.rsplit("/", 1)[1])
    _require(
        value == f"0/0/{number}" and 4 <= number <= 43,
        "IOS XR satellite remote port must be TenGigE 0/0/4 through 0/0/43",
    )
    return value


class Projection:
    def __init__(self, platform: str):
        _require(platform in PROFILES, "IOS XR satellite projection supports only IOS XR")
        self.platform = platform
        self.nv_seen = False
        self.satellites: dict[int, dict] = {}
        self.links: dict[str, dict] = {}

    def consume(self, statement) -> bool:
        line, parents = statement.command, statement.parents

        if not parents:
            if line == "nv":
                _require(not self.nv_seen, "Duplicate IOS XR nV root")
                self.nv_seen = True
                return True
            if line.startswith(("satellite ", "no satellite ")):
                raise ConfigError("IOS XR satellite declaration must be under nV")
            return False

        if parents == ("nv",):
            match = _ID.fullmatch(line)
            if match:
                sid = _parse_id(match[1])
                _require(sid not in self.satellites, "Duplicate IOS XR satellite declaration")
                self.satellites[sid] = {"id": sid}
                return True
            if line.startswith(("satellite ", "no satellite ")):
                raise ConfigError("Malformed IOS XR satellite declaration")
            raise ConfigError("Unsupported command in IOS XR nV mode")

        if len(parents) == 2 and parents[0] == "nv":
            match = _ID.fullmatch(parents[1])
            if match:
                sid = _parse_id(match[1])
                _require(
                    sid in self.satellites, "Satellite settings require a matching declaration"
                )
                row = self.satellites[sid]
                if type_match := _TYPE.fullmatch(line):
                    _require("type" not in row, "Duplicate IOS XR satellite type")
                    _require(type_match[1] in _TYPES, "Unsupported IOS XR satellite type")
                    row["type"] = type_match[1]
                    return True
                if serial_match := _SERIAL.fullmatch(line):
                    _require("serial-number" not in row, "Duplicate IOS XR satellite serial number")
                    row["serial-number"] = serial_match[1]
                    return True
                if line.startswith(("type", "serial-number", "no type", "no serial-number")):
                    raise ConfigError("Malformed IOS XR satellite setting")
                raise ConfigError("Unsupported command in IOS XR satellite mode")

        if len(parents) == 1 and (header := _INTERFACE.fullmatch(parents[0])):
            if line == "nv":
                name = _interface(header[1])
                _require(name not in self.links, "Duplicate IOS XR nV interface context")
                self.links[name] = {"name": name}
                return True
            return False

        if (
            len(parents) == 2
            and (header := _INTERFACE.fullmatch(parents[0]))
            and parents[1] == "nv"
        ):
            name = _interface(header[1])
            _require(name in self.links, "Satellite fabric-link requires an nV interface context")
            match = (
                _ID.fullmatch(line.replace("satellite-fabric-link ", "", 1))
                if line.startswith("satellite-fabric-link ")
                else None
            )
            if match:
                sid = _parse_id(match[1])
                row = self.links[name]
                _require("satellite-id" not in row, "Duplicate IOS XR satellite fabric-link")
                row["satellite-id"] = sid
                return True
            if line.startswith(("satellite-fabric-link", "no satellite-fabric-link")):
                raise ConfigError("Malformed IOS XR satellite fabric-link")
            raise ConfigError("Unsupported command in IOS XR nV interface mode")

        if (
            len(parents) == 3
            and (header := _INTERFACE.fullmatch(parents[0]))
            and parents[1] == "nv"
        ):
            name = _interface(header[1])
            link_match = re.fullmatch(
                r"satellite-fabric-link satellite (0|[1-9][0-9]*)", parents[2], re.ASCII
            )
            if link_match:
                sid = _parse_id(link_match[1])
                _require(
                    name in self.links and self.links[name].get("satellite-id") == sid,
                    "Satellite remote port requires its matching fabric-link",
                )
                match = _REMOTE.fullmatch(line)
                _require(match, "Malformed or unsupported IOS XR satellite remote-port command")
                remote = _remote(match[1])
                _require(
                    "remote-port" not in self.links[name], "Duplicate IOS XR satellite remote port"
                )
                self.links[name]["remote-port"] = remote
                return True

        if any(p == "nv" or p.startswith(("satellite ", "satellite-fabric-link")) for p in parents):
            raise ConfigError("Unsupported nested IOS XR nV satellite command")
        return False

    def data(self):
        if not self.nv_seen and not self.satellites and not self.links:
            return None
        _require(self.nv_seen, "IOS XR satellite configuration requires nV")
        result = {
            "profile": "iosxr",
            "satellite": [dict(self.satellites[key]) for key in sorted(self.satellites)],
            "fabric-link": [dict(self.links[key]) for key in sorted(self.links)],
        }
        validate(result)
        return result


def validate(data):
    _require(
        isinstance(data, dict)
        and set(data) == {"profile", "satellite", "fabric-link"}
        and data["profile"] == "iosxr",
        "IOS XR satellite settings require the IOS XR profile",
    )
    _require(
        isinstance(data["satellite"], list) and data["satellite"],
        "IOS XR nV requires satellite declarations",
    )
    by_id, serials = {}, set()
    for row in data["satellite"]:
        _require(
            isinstance(row, dict) and set(row) == {"id", "type", "serial-number"},
            "Incomplete IOS XR satellite declaration",
        )
        sid = _satellite_id(row["id"])
        _require(sid not in by_id, "Duplicate IOS XR satellite ID")
        by_id[sid] = row["type"]
        _require(
            isinstance(row["type"], str) and row["type"] in _TYPES,
            "Unsupported IOS XR satellite type",
        )
        _require(
            isinstance(row["serial-number"], str)
            and re.fullmatch(r"[A-Za-z0-9]+", row["serial-number"], re.ASCII),
            "Invalid IOS XR satellite serial number",
        )
        _require(row["serial-number"] not in serials, "Duplicate IOS XR satellite serial number")
        serials.add(row["serial-number"])

    _require(
        isinstance(data["fabric-link"], list) and data["fabric-link"],
        "IOS XR nV requires at least one fabric link",
    )
    hosts, bound = set(), set()
    for row in data["fabric-link"]:
        _require(
            isinstance(row, dict) and set(row) == {"name", "satellite-id", "remote-port"},
            "Incomplete IOS XR satellite fabric-link",
        )
        name = _interface(row["name"])
        _require(name not in hosts, "Duplicate IOS XR satellite host interface")
        hosts.add(name)
        sid = _satellite_id(row["satellite-id"])
        _require(sid in by_id, "IOS XR fabric-link references an undeclared satellite")
        _require(sid not in bound, "IOS XR satellite has multiple host links")
        bound.add(sid)
        remote = _remote(row["remote-port"])
        satellite_type = by_id[sid]
        port_number = int(remote.rsplit("/", 1)[1])
        maximum = 27 if satellite_type == "8011-4G24Y4H-I" else 43
        _require(
            4 <= port_number <= maximum,
            "IOS XR satellite remote port is outside its type's supported range",
        )
    _require(
        bound == by_id.keys(), "Every IOS XR satellite requires exactly one matching host link"
    )


def validate_device(data, device):
    validate(data)
    interfaces = {}
    links = {binding["name"] for binding in data["fabric-link"]}
    for row in device.get("interfaces", {}).get("interface", []):
        if isinstance(row, dict) and row.get("name") in links:
            _require(
                row["name"] not in interfaces, "Duplicate IOS XR satellite host interface in device"
            )
            interfaces[row["name"]] = row.get("config", {})
    allowed = {"name", "description", "enabled"}
    for binding in data["fabric-link"]:
        config = interfaces.get(binding["name"])
        if not isinstance(config, dict) or set(config) - allowed:
            raise ConfigError(
                "IOS XR satellite host interface permits only name, description, and enabled"
            )


def render_definitions(profile, data):
    validate(data)
    _require(profile == "iosxr", "IOS XR satellite configuration cannot change profiles")
    lines = ["nv"]
    for row in sorted(data["satellite"], key=lambda item: item["id"]):
        lines.extend(
            (
                f" satellite {row['id']}",
                f"  type {row['type']}",
                f"  serial-number {row['serial-number']}",
                " !",
            )
        )
    lines.append("!")
    return "\n".join(lines) + "\n"


def interface_commands(profile, data):
    validate(data)
    _require(profile == "iosxr", "IOS XR satellite configuration cannot change profiles")
    return {
        row["name"]: [
            "nv",
            f" satellite-fabric-link satellite {row['satellite-id']}",
            f"  remote-ports TenGigE {row['remote-port']}",
            " !",
            "!",
        ]
        for row in sorted(data["fabric-link"], key=lambda item: item["name"])
    }


def render(profile, data):
    lines = render_definitions(profile, data).splitlines()
    for name, commands in interface_commands(profile, data).items():
        lines.append("interface " + name)
        lines.extend(" " + command for command in commands)
    return "\n".join(lines) + "\n"
