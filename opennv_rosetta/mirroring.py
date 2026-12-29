"""Typed local SPAN and selected ERSPAN configuration for Cisco and EOS."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError
from .native import Statement

PROFILES = {"ios", "iosxe", "nxos", "eos", "vyos"}
_SESSION = re.compile(r"[1-9][0-9]{0,4}\Z", re.ASCII)
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,62}\Z", re.ASCII)
_CISCO_IF = re.compile(
    r"(?:GigabitEthernet|TenGigabitEthernet|TwentyFiveGigE|FortyGigabitEthernet|HundredGigE|Ethernet)[0-9]+(?:/[0-9]+){0,3}\Z",
    re.ASCII,
)
_EOS_IF = re.compile(r"(?:Ethernet|Port-Channel)[1-9][0-9]{0,4}\Z", re.ASCII)
_VYOS_ETH = re.compile(r"eth(?:0|[1-9][0-9]{0,3})\Z", re.ASCII)


def _fail():
    raise ConfigError("Invalid port mirroring configuration")


def _address(value):
    if not isinstance(value, str):
        _fail()
    try:
        parsed = ipaddress.ip_address(value)
    except ValueError:
        _fail()
    if str(parsed) != value or "%" in value:
        _fail()
    return value


def _ipv4(value):
    value = _address(value)
    if ipaddress.ip_address(value).version != 4:
        _fail()
    return value


def _id(profile, value):
    if profile == "eos":
        if not isinstance(value, str) or not _NAME.fullmatch(value):
            _fail()
        return value
    if not isinstance(value, str) or not _SESSION.fullmatch(value):
        _fail()
    number = int(value)
    maximum = 48 if profile == "nxos" else 66
    if number > maximum:
        _fail()
    return number


def _cisco_interface(value):
    if not isinstance(value, str) or not _CISCO_IF.fullmatch(value):
        _fail()
    return value


def _eos_interface(value):
    if not isinstance(value, str) or not _EOS_IF.fullmatch(value):
        _fail()
    return value


def _source_identity(row):
    return tuple(
        row.get(key, "both" if key == "direction" else None)
        for key in ("kind", "interface", "vlan", "direction", "access-list")
    )


def _session(config, profile, value):
    identifier = _id(profile, value)
    rows = config.setdefault("mirror-session", [])
    for row in rows:
        if row["id"] == identifier:
            return row
    row = {"id": identifier, "mirror-source": []}
    rows.append(row)
    return row


def _add_source(row, source):
    identity = _source_identity(source)
    if any(_source_identity(existing) == identity for existing in row["mirror-source"]):
        _fail()
    row["mirror-source"].append(source)


def _set_once(row, key, value):
    if key in row:
        _fail()
    row[key] = value


class Projection:
    """Consume selected native port-mirroring forms without normalizing syntax."""

    def __init__(self, profile: str, platform: str | None = None):
        if not isinstance(profile, str) or profile not in PROFILES:
            _fail()
        if platform is not None and (
            profile != "iosxe"
            or not isinstance(platform, str)
            or platform not in {"sm-x-16g4m2x", "sm-x-40g8m2x"}
        ):
            _fail()
        self.profile = profile
        self.config = {"profile": profile}
        if platform is not None:
            self.config["platform"] = platform
        self._nxos_shutdown_only = set()

    def _parse_source(self, row, kind, raw, direction=None, acl=None):
        if direction is not None and direction not in {"rx", "tx", "both"}:
            _fail()
        source = {"kind": kind}
        source["sequence"] = len(row["mirror-source"]) + 1
        if direction is not None:
            source["direction"] = direction
        if kind == "interface":
            source["interface"] = (
                _eos_interface(raw) if self.profile == "eos" else _cisco_interface(raw)
            )
        elif kind == "vlan":
            if (
                self.profile not in {"ios", "iosxe", "nxos"}
                or not isinstance(raw, str)
                or not raw.isascii()
                or not raw.isdecimal()
            ):
                _fail()
            number = int(raw)
            if not 1 <= number <= 4094:
                _fail()
            source["vlan"] = number
        else:
            _fail()
        if acl is not None:
            if self.profile != "eos" or not _NAME.fullmatch(acl):
                _fail()
            source["access-list"] = acl
        _add_source(row, source)

    def _ios_flat(self, line):
        match = re.fullmatch(
            r"monitor session ([1-9][0-9]{0,4}) source interface (\S+)(?: (rx|tx|both))?", line
        )
        if match:
            row = _session(self.config, self.profile, match[1])
            if row.get("kind") not in {None, "local"}:
                _fail()
            row["kind"] = "local"
            self._parse_source(row, "interface", match[2], match[3])
            return True
        match = re.fullmatch(
            r"monitor session ([1-9][0-9]{0,4}) source vlan ([0-9]+)(?: (rx|tx|both))?", line
        )
        if match:
            row = _session(self.config, self.profile, match[1])
            if row.get("kind") not in {None, "local"}:
                _fail()
            row["kind"] = "local"
            self._parse_source(row, "vlan", match[2], match[3])
            return True
        match = re.fullmatch(r"monitor session ([1-9][0-9]{0,4}) destination interface (\S+)", line)
        if match:
            row = _session(self.config, self.profile, match[1])
            if row.get("kind") not in {None, "local"}:
                _fail()
            row["kind"] = "local"
            interface = _cisco_interface(match[2])
            _set_once(row, "destination", {"kind": "interface", "interface": interface})
            return True
        match = re.fullmatch(
            r"monitor session ([1-9][0-9]{0,4}) destination interface (\S+) encapsulation (replicate|dot1q)",
            line,
        )
        if match:
            if self.config.get("platform") not in {"sm-x-16g4m2x", "sm-x-40g8m2x"}:
                _fail()
            row = _session(self.config, self.profile, match[1])
            if row.get("kind") not in {None, "local"}:
                _fail()
            row["kind"] = "local"
            interface = _cisco_interface(match[2])
            _set_once(
                row,
                "destination",
                {"kind": "interface", "interface": interface, "encapsulation": match[3]},
            )
            return True
        if line.startswith("monitor session "):
            _fail()
        return False

    def _consume_iosxe(self, statement):
        line, parents = statement.command, statement.parents
        if not parents:
            if match := re.fullmatch(r"monitor session ([1-9][0-9]{0,4}) type erspan-source", line):
                row = _session(self.config, self.profile, match[1])
                if "kind" in row:
                    _fail()
                row["kind"] = "erspan-source"
                return True
            return self._ios_flat(line)

        if len(parents) == 1 and (
            match := re.fullmatch(
                r"monitor session ([1-9][0-9]{0,4}) type erspan-source", parents[0]
            )
        ):
            row = _session(self.config, self.profile, match[1])
            if line == "destination":
                if "destination" in row:
                    _fail()
                row["destination"] = {"kind": "erspan"}
                return True
            source = re.fullmatch(r"source interface (\S+) (rx|tx|both)", line)
            if source:
                self._parse_source(row, "interface", source[1], source[2])
                return True
            _fail()
        if len(parents) == 2 and parents[1] == "destination":
            match = re.fullmatch(
                r"monitor session ([1-9][0-9]{0,4}) type erspan-source", parents[0]
            )
            if not match:
                _fail()
            row = _session(self.config, self.profile, match[1])
            destination = row.get("destination")
            if not isinstance(destination, dict) or destination.get("kind") != "erspan":
                _fail()
            if field := re.fullmatch(r"erspan-id ([1-9][0-9]{0,3})", line):
                value = int(field[1])
                if value > 1023:
                    _fail()
                _set_once(destination, "erspan-id", value)
                return True
            if field := re.fullmatch(r"ip address (\S+)", line):
                _set_once(destination, "address", _ipv4(field[1]))
                return True
            if field := re.fullmatch(r"origin ip address (\S+)", line):
                _set_once(destination, "origin", _ipv4(field[1]))
                return True
            _fail()
        if line.startswith("monitor session "):
            _fail()
        return False

    def _consume_nxos(self, statement):
        line, parents = statement.command, statement.parents
        if not parents:
            origin = re.fullmatch(r"monitor erspan origin ip-address (\S+) global", line)
            if origin:
                if "erspan-origin" in self.config:
                    _fail()
                self.config["erspan-origin"] = _ipv4(origin[1])
                return True
            header = re.fullmatch(
                r"monitor session ([1-9][0-9]{0,4})(?: type erspan-source)?( shut)?", line
            )
            if header:
                identifier = _id(self.profile, header[1])
                row = _session(self.config, self.profile, header[1])
                kind = "erspan-source" if "type erspan-source" in line else "local"
                if "kind" not in row:
                    row["kind"] = kind
                    if header[2]:
                        row["shutdown"] = True
                        self._nxos_shutdown_only.add(identifier)
                    return True
                if identifier in self._nxos_shutdown_only and not header[2] and row["kind"] == kind:
                    self._nxos_shutdown_only.remove(identifier)
                    return True
                _fail()
            if line.startswith("monitor session ") or line.startswith("monitor erspan "):
                _fail()
            return False

        match = (
            re.fullmatch(
                r"monitor session ([1-9][0-9]{0,4})(?: type erspan-source)?(?: shut)?", parents[0]
            )
            if len(parents) == 1
            else None
        )
        if not match:
            if any(parent.startswith("monitor session ") for parent in parents):
                _fail()
            return False
        row = _session(self.config, self.profile, match[1])
        if row["kind"] == "erspan-source":
            if source := re.fullmatch(
                r"source interface ethernet (\S+)(?: (rx|tx|both))?", line, re.I
            ):
                self._parse_source(row, "interface", "Ethernet" + source[1], source[2])
                return True
            if source := re.fullmatch(r"source vlan ([0-9]+)(?: (rx|tx|both))?", line):
                self._parse_source(row, "vlan", source[1], source[2])
                return True
            if field := re.fullmatch(r"erspan-id ([0-9]+)", line):
                number = int(field[1])
                if not 1 <= number <= 1023:
                    _fail()
                _set_once(row, "erspan-id", number)
                return True
            if field := re.fullmatch(r"destination ip (\S+)", line):
                _set_once(row, "destination", {"kind": "erspan", "address": _ipv4(field[1])})
                return True
            _fail()
        if source := re.fullmatch(r"source interface ethernet (\S+)(?: (rx|tx|both))?", line, re.I):
            self._parse_source(row, "interface", "Ethernet" + source[1], source[2])
            return True
        if source := re.fullmatch(r"source vlan ([0-9]+)(?: (rx|tx|both))?", line):
            self._parse_source(row, "vlan", source[1], source[2])
            return True
        if destination := re.fullmatch(r"destination interface ethernet (\S+)", line, re.I):
            _set_once(
                row,
                "destination",
                {"kind": "interface", "interface": "Ethernet" + destination[1]},
            )
            return True
        if destination := re.fullmatch(r"destination interface sup-eth0", line, re.I):
            _set_once(row, "destination", {"kind": "cpu", "interface": "sup-eth0"})
            return True
        _fail()

    def _consume_eos(self, statement):
        if statement.parents:
            return False
        line = statement.command
        match = re.fullmatch(
            r"monitor session (\S+) source (?:(?:ethernet |Ethernet)([1-9][0-9]{0,4})|(?:port-channel |Port-Channel)([1-9][0-9]{0,4}))(?: (rx|tx|both))?(?: ip access-group (\S+))?",
            line,
        )
        if match:
            row = _session(self.config, self.profile, match[1])
            row["kind"] = "local"
            interface = f"Ethernet{match[2]}" if match[2] else f"Port-Channel{match[3]}"
            self._parse_source(row, "interface", interface, match[4] or "both", match[5])
            return True
        match = re.fullmatch(
            r"monitor session (\S+) destination (?:ethernet |Ethernet)([1-9][0-9]{0,4})", line
        )
        if match:
            row = _session(self.config, self.profile, match[1])
            row["kind"] = "local"
            _set_once(row, "destination", {"kind": "interface", "interface": f"Ethernet{match[2]}"})
            return True
        match = re.fullmatch(r"monitor session (\S+) destination cpu", line)
        if match:
            row = _session(self.config, self.profile, match[1])
            row["kind"] = "local"
            _set_once(row, "destination", {"kind": "cpu"})
            return True
        match = re.fullmatch(
            r"monitor session (\S+) destination tunnel mode gre source (\S+) destination (\S+)",
            line,
        )
        if match:
            row = _session(self.config, self.profile, match[1])
            row["kind"] = "erspan-source"
            _set_once(
                row,
                "destination",
                {
                    "kind": "gre",
                    "source-address": _ipv4(match[2]),
                    "destination-address": _ipv4(match[3]),
                },
            )
            return True
        if line.startswith("monitor session "):
            _fail()
        return False

    def _consume_vyos(self, statement: Statement) -> bool:
        fields = statement.fields
        if fields[:3] != ("set", "interfaces", "ethernet"):
            return False
        if len(fields) < 5 or fields[4] != "mirror":
            return False
        if len(fields) != 7 or fields[5] not in {"ingress", "egress"}:
            _fail()
        interface, direction, destination = fields[3], fields[5], fields[6]
        if not _VYOS_ETH.fullmatch(interface) or not _VYOS_ETH.fullmatch(destination):
            _fail()
        if interface == destination:
            _fail()
        rows = self.config.setdefault("port-mirror", [])
        if any(row["interface"] == interface and row["direction"] == direction for row in rows):
            _fail()
        rows.append({"interface": interface, "direction": direction, "destination": destination})
        return True

    def consume(self, statement: Statement) -> bool:
        if not isinstance(statement, Statement):
            return False
        if self.profile == "vyos":
            return self._consume_vyos(statement)
        if self.profile in {"ios", "iosxe"}:
            return (
                self._consume_iosxe(statement)
                if self.profile == "iosxe"
                else (self._ios_flat(statement.command) if not statement.parents else False)
            )
        if self.profile == "nxos":
            return self._consume_nxos(statement)
        return self._consume_eos(statement)

    def data(self):
        if not any(
            key in self.config for key in ("mirror-session", "erspan-origin", "port-mirror")
        ):
            return None
        validate(self.config)
        return self.config


def validate(data):
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("profile"), str)
        or data.get("profile") not in PROFILES
        or set(data) - {"profile", "platform", "mirror-session", "erspan-origin", "port-mirror"}
        or not any(key in data for key in ("mirror-session", "erspan-origin", "port-mirror"))
    ):
        _fail()
    profile = data["profile"]
    platform = data.get("platform")
    if "platform" in data and (
        profile != "iosxe"
        or not isinstance(platform, str)
        or platform not in {"sm-x-16g4m2x", "sm-x-40g8m2x"}
    ):
        _fail()
    if profile == "vyos":
        if set(data) != {"profile", "port-mirror"}:
            _fail()
        rows = data["port-mirror"]
        if not isinstance(rows, list) or not rows:
            _fail()
        keys = set()
        sources = set()
        destinations = set()
        for row in rows:
            if not isinstance(row, dict) or set(row) != {
                "interface",
                "direction",
                "destination",
            }:
                _fail()
            interface = row["interface"]
            direction = row["direction"]
            destination = row["destination"]
            if (
                not isinstance(interface, str)
                or not _VYOS_ETH.fullmatch(interface)
                or not isinstance(destination, str)
                or not _VYOS_ETH.fullmatch(destination)
                or not isinstance(direction, str)
                or direction not in {"ingress", "egress"}
                or interface == destination
            ):
                _fail()
            key = (interface, direction)
            if key in keys:
                _fail()
            keys.add(key)
            sources.add(interface)
            destinations.add(destination)
        if sources & destinations:
            _fail()
        return data
    if "port-mirror" in data:
        _fail()
    if "erspan-origin" in data:
        if profile != "nxos" or _ipv4(data["erspan-origin"]) != data["erspan-origin"]:
            _fail()
    sessions = data.get("mirror-session", [])
    if not isinstance(sessions, list) or ("mirror-session" in data and not sessions):
        _fail()
    seen = set()
    for row in sessions:
        if not isinstance(row, dict) or set(row) - {
            "id",
            "kind",
            "mirror-source",
            "destination",
            "shutdown",
            "erspan-id",
        }:
            _fail()
        identifier = _id(
            profile, str(row.get("id")) if type(row.get("id")) is int else row.get("id")
        )
        if identifier in seen:
            _fail()
        seen.add(identifier)
        if not isinstance(row.get("kind"), str) or row["kind"] not in {"local", "erspan-source"}:
            _fail()
        if platform in {"sm-x-16g4m2x", "sm-x-40g8m2x"} and row["kind"] != "local":
            _fail()
        if profile == "ios" and row["kind"] != "local":
            _fail()
        if "shutdown" in row and (profile != "nxos" or row["shutdown"] is not True):
            _fail()
        sources = row.get("mirror-source")
        if not isinstance(sources, list) or not sources:
            _fail()
        source_seen = set()
        for source_index, source in enumerate(sources, start=1):
            if (
                not isinstance(source, dict)
                or set(source)
                - {"sequence", "kind", "interface", "vlan", "direction", "access-list"}
                or type(source.get("sequence")) is not int
                or source["sequence"] != source_index
            ):
                _fail()
            direction = source.get("direction")
            if "direction" in source and (
                not isinstance(direction, str) or direction not in {"rx", "tx", "both"}
            ):
                _fail()
            if source.get("kind") == "interface":
                interface = source.get("interface")
                _eos_interface(interface) if profile == "eos" else _cisco_interface(interface)
                if "vlan" in source:
                    _fail()
            elif source.get("kind") == "vlan" and profile in {"ios", "iosxe", "nxos"}:
                if (
                    type(source.get("vlan")) is not int
                    or not 1 <= source["vlan"] <= 4094
                    or "interface" in source
                ):
                    _fail()
            else:
                _fail()
            if "access-list" in source:
                if (
                    profile != "eos"
                    or not isinstance(source["access-list"], str)
                    or not _NAME.fullmatch(source["access-list"])
                ):
                    _fail()
            identity = _source_identity(source)
            if identity in source_seen:
                _fail()
            source_seen.add(identity)
        if profile in {"ios", "iosxe"} and len({source["kind"] for source in sources}) > 1:
            _fail()
        destination = row.get("destination")
        if not isinstance(destination, dict) or not isinstance(destination.get("kind"), str):
            _fail()
        if destination["kind"] == "interface":
            if set(destination) not in (
                {"kind", "interface"},
                {"kind", "interface", "encapsulation"},
            ):
                _fail()
            interface = destination["interface"]
            _eos_interface(interface) if profile == "eos" else _cisco_interface(interface)
            if any(source.get("interface") == interface for source in sources):
                _fail()
        elif destination["kind"] == "cpu":
            if profile == "eos" and set(destination) != {"kind"}:
                _fail()
            if profile == "nxos" and (
                set(destination) != {"kind", "interface"}
                or destination.get("interface") != "sup-eth0"
            ):
                _fail()
            if profile not in {"eos", "nxos"}:
                _fail()
        elif destination["kind"] == "erspan":
            if profile == "iosxe":
                if set(destination) != {"kind", "erspan-id", "address", "origin"}:
                    _fail()
                if (
                    type(destination["erspan-id"]) is not int
                    or not 1 <= destination["erspan-id"] <= 1023
                ):
                    _fail()
                _ipv4(destination["address"])
                _ipv4(destination["origin"])
            elif profile == "nxos":
                if set(destination) != {"kind", "address"} or "erspan-id" not in row:
                    _fail()
                _ipv4(destination["address"])
            else:
                _fail()
            if row["kind"] != "erspan-source":
                _fail()
        elif destination["kind"] == "gre":
            if profile != "eos" or set(destination) != {
                "kind",
                "source-address",
                "destination-address",
            }:
                _fail()
            _ipv4(destination["source-address"])
            _ipv4(destination["destination-address"])
            if row["kind"] != "erspan-source":
                _fail()
        else:
            _fail()
        if row["kind"] == "erspan-source":
            if profile == "nxos":
                if (
                    "erspan-id" not in row
                    or destination.get("kind") != "erspan"
                    or "erspan-origin" not in data
                ):
                    _fail()
                if type(row["erspan-id"]) is not int or not 1 <= row["erspan-id"] <= 1023:
                    _fail()
                if _ipv4(destination["address"]) != destination["address"]:
                    _fail()
            elif destination["kind"] not in {"erspan", "gre"}:
                _fail()
        elif "erspan-id" in row:
            _fail()
        if "platform" in row:
            _fail()
        if destination.get("encapsulation") is not None:
            if (
                profile != "iosxe"
                or platform not in {"sm-x-16g4m2x", "sm-x-40g8m2x"}
                or destination.get("kind") != "interface"
                or set(destination) != {"kind", "interface", "encapsulation"}
                or not isinstance(destination["encapsulation"], str)
                or destination["encapsulation"] not in {"replicate", "dot1q"}
            ):
                _fail()
        elif destination.get("kind") == "interface" and set(destination) != {"kind", "interface"}:
            _fail()
    if platform in {"sm-x-16g4m2x", "sm-x-40g8m2x"} and len(sessions) > 8:
        _fail()
    return data


def render(profile, data):
    if (
        not isinstance(profile, str)
        or profile not in PROFILES
        or not isinstance(data, dict)
        or data.get("profile") != profile
    ):
        _fail()
    validate(data)
    if profile == "vyos":
        return "".join(
            f"set interfaces ethernet {row['interface']} mirror {row['direction']} {row['destination']}\n"
            for row in data["port-mirror"]
        )
    lines = []
    if profile == "nxos" and "erspan-origin" in data:
        lines.append(f"monitor erspan origin ip-address {data['erspan-origin']} global")
    for row in data.get("mirror-session", []):
        identifier = row["id"]
        if profile == "eos":
            for source in row["mirror-source"]:
                if source["kind"] != "interface":
                    _fail()
                line = f"monitor session {identifier} source {source['interface'].replace('Ethernet', 'ethernet ').replace('Port-Channel', 'port-channel ')}"
                if "direction" in source:
                    line += f" {source['direction']}"
                if "access-list" in source:
                    line += f" ip access-group {source['access-list']}"
                lines.append(line)
            destination = row["destination"]
            if destination["kind"] == "interface":
                name = (
                    destination["interface"]
                    .replace("Ethernet", "ethernet ")
                    .replace("Port-Channel", "port-channel ")
                )
                lines.append(f"monitor session {identifier} destination {name}")
            elif destination["kind"] == "cpu":
                lines.append(f"monitor session {identifier} destination cpu")
            else:
                lines.append(
                    f"monitor session {identifier} destination tunnel mode gre source {destination['source-address']} destination {destination['destination-address']}"
                )
            continue
        if profile in {"ios", "iosxe"} and row["kind"] == "local":
            for source in row["mirror-source"]:
                if source["kind"] == "interface":
                    line = f"monitor session {identifier} source interface {source['interface']}"
                else:
                    line = f"monitor session {identifier} source vlan {source['vlan']}"
                if "direction" in source:
                    line += f" {source['direction']}"
                lines.append(line)
            destination = row["destination"]
            line = f"monitor session {identifier} destination interface {destination['interface']}"
            if destination.get("encapsulation") in {"replicate", "dot1q"}:
                line += f" encapsulation {destination['encapsulation']}"
            lines.append(line)
            continue
        if profile == "iosxe":
            lines.append(f"monitor session {identifier} type erspan-source")
            for source in row["mirror-source"]:
                lines.append(f" source interface {source['interface']} {source['direction']}")
            destination = row["destination"]
            lines.append(" destination")
            lines.append(f"  erspan-id {destination['erspan-id']}")
            lines.append(f"  ip address {destination['address']}")
            lines.append(f"  origin ip address {destination['origin']}")
            continue
        header = f"monitor session {identifier}"
        if row["kind"] == "erspan-source":
            header += " type erspan-source"
        if row.get("shutdown"):
            header += " shut"
        lines.append(header)
        for source in row["mirror-source"]:
            if source["kind"] == "interface":
                line = f" source interface ethernet {source['interface'][len('Ethernet') :]}"
            else:
                line = f" source vlan {source['vlan']}"
            if "direction" in source:
                line += f" {source['direction']}"
            lines.append(line)
        if row["kind"] == "erspan-source":
            lines.append(f" erspan-id {row['erspan-id']}")
            lines.append(f" destination ip {row['destination']['address']}")
        else:
            destination = row["destination"]
            if destination["kind"] == "cpu":
                lines.append(" destination interface sup-eth0")
            else:
                lines.append(
                    f" destination interface ethernet {destination['interface'][len('Ethernet') :]}"
                )
    return "".join(line + "\n" for line in lines)
