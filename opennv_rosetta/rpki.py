"""Typed RPKI-to-Router cache connection settings for documented CLI profiles.

This module covers cache endpoints and refresh/selection settings only. It does
not configure RPKI validation policy, BGP route policy, or transport secrets.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from ipaddress import ip_address

from .model import ConfigError

PROFILES = {"ios", "iosxe", "iosxr", "nxos", "eos", "vyos"}
CLI_PROFILES = PROFILES - {"vyos"}
ASN = re.compile(r"(?:[1-9][0-9]{0,9})")
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,62}")
NUMBER = re.compile(r"[1-9][0-9]{0,4}")
DESCRIPTION = re.compile(r"[A-Za-z0-9][A-Za-z0-9_. -]{0,79}")
INTERFACE = re.compile(r"[A-Za-z][A-Za-z0-9_.:/-]{0,63}")


def _require(ok: bool, message: str = "Invalid RPKI cache configuration") -> None:
    if not ok:
        raise ConfigError(message)


def _port(raw: str) -> int:
    _require(isinstance(raw, str) and NUMBER.fullmatch(raw) is not None)
    value = int(raw)
    _require(1 <= value <= 65535)
    return value


def _seconds(raw: str, maximum: int = 4294967295) -> int:
    _require(isinstance(raw, str) and re.fullmatch(r"[1-9][0-9]{0,9}", raw) is not None)
    value = int(raw)
    _require(1 <= value <= maximum)
    return value


def _host(raw: str) -> str:
    try:
        _require(isinstance(raw, str) and "%" not in raw)
        address = ip_address(raw)
    except (ValueError, TypeError):
        raise ConfigError("Expected a literal RPKI cache address") from None
    _require(
        not (address.is_multicast or address.is_unspecified or str(address) == "255.255.255.255")
    )
    return str(address)


def _router_header(raw: str) -> bool:
    return re.fullmatch(r"router bgp " + ASN.pattern, raw) is not None


def _once(row: dict, key: str, value) -> None:
    _require(key not in row, "Duplicate RPKI cache setting")
    row[key] = value


def _validate_rows(data: dict) -> None:
    _require(isinstance(data, dict) and set(data) <= {"profile", "cache", "polling-period"})
    profile = data.get("profile")
    _require(isinstance(profile, str) and profile in PROFILES)
    rows = data.get("cache")
    _require(isinstance(rows, list) and bool(rows))
    seen_ids = set()
    seen_addresses = set()
    preferences = set()
    expected = {
        "ios": {"id", "address", "port", "refresh"},
        "iosxe": {"id", "address", "port", "refresh"},
        "iosxr": {"id", "address", "port", "transport"},
        "nxos": {"id", "address"},
        "eos": {"id", "address"},
        "vyos": {"id", "address", "port", "preference"},
    }[profile]
    allowed = {
        "ios": expected,
        "iosxe": expected,
        "iosxr": expected | {"preference", "bind-source"},
        "nxos": expected
        | {"description", "port", "refresh-interval", "retry-interval", "expiry-interval", "vrf"},
        "eos": expected,
        "vyos": expected,
    }[profile]
    for row in rows:
        _require(isinstance(row, dict) and set(row) <= allowed and expected <= set(row))
        ident, address = row["id"], _host(row["address"])
        _require(isinstance(ident, str) and ident and ident not in seen_ids)
        _require(address == row["address"] and address not in seen_addresses)
        if profile == "eos":
            _require(NAME.fullmatch(ident) is not None)
        else:
            _require(ident == address)
        seen_ids.add(ident)
        seen_addresses.add(address)
        if "port" in row:
            _require(type(row["port"]) is int and 1 <= row["port"] <= 65535)
        if "refresh" in row:
            _require(
                type(row["refresh"]) is int
                and 1 <= row["refresh"] <= (65535 if profile == "ios" else 86400)
            )
        if "transport" in row:
            _require(row["transport"] == "tcp")
        if "preference" in row:
            value = row["preference"]
            upper = 10 if profile == "iosxr" else 255
            _require(type(value) is int and 1 <= value <= upper)
            _require(value not in preferences, "Duplicate RPKI cache preference")
            preferences.add(value)
        if "description" in row:
            _require(
                isinstance(row["description"], str) and DESCRIPTION.fullmatch(row["description"])
            )
        for key in ("refresh-interval", "retry-interval", "expiry-interval"):
            if key in row:
                value = row[key]
                _require(type(value) is int and 1 <= value <= 4294967295)
        if "vrf" in row:
            _require(isinstance(row["vrf"], str) and NAME.fullmatch(row["vrf"]))
        if "bind-source" in row:
            _require(
                isinstance(row["bind-source"], str) and INTERFACE.fullmatch(row["bind-source"])
            )
    if "polling-period" in data:
        _require(
            profile == "vyos"
            and type(data["polling-period"]) is int
            and 1 <= data["polling-period"] <= 86400
        )


@dataclass
class Projection:
    """Collect RPKI cache settings from exact BGP ancestry or VyOS set paths."""

    profile: str
    config: dict = field(init=False)
    _headers: set[str] = field(default_factory=set)

    def __post_init__(self):
        _require(
            isinstance(self.profile, str) and self.profile in PROFILES, "Unsupported RPKI profile"
        )
        self.config = {"profile": self.profile}

    def _row(self, ident: str, address: str | None = None) -> dict:
        rows = self.config.setdefault("cache", [])
        for row in rows:
            if row["id"] == ident:
                return row
        row = {"id": ident}
        if address is not None:
            row["address"] = address
        rows.append(row)
        return row

    def _vyos(self, statement) -> bool:
        words = statement.fields
        if not isinstance(words, tuple) or len(words) < 3 or words[0] not in {"set", "delete"}:
            return False
        if words[0] == "delete" and words[1:3] == ("protocols", "rpki"):
            raise ConfigError("RPKI deletion syntax is not represented")
        if words[0] != "set" or words[1:3] != ("protocols", "rpki"):
            return False
        path = words[3:]
        if path[:1] == ("polling-period",):
            _require(len(path) == 2)
            _once(self.config, "polling-period", _seconds(path[1]))
            return True
        if len(path) >= 2 and path[0] == "cache":
            address = _host(path[1])
            row = self._row(address, address)
            if len(path) == 4 and path[2] == "port":
                _once(row, "port", _port(path[3]))
                return True
            if len(path) == 4 and path[2] == "preference":
                value = _seconds(path[3], 255)
                _once(row, "preference", value)
                return True
        raise ConfigError("Unsupported VyOS RPKI setting")

    def consume(self, statement) -> bool:
        if self.profile == "vyos":
            return self._vyos(statement)
        parents, line = statement.parents, statement.command
        if self.profile in {"ios", "iosxe"}:
            if line.startswith("bgp rpki server"):
                _require(len(parents) == 1 and _router_header(parents[0]))
                match = re.fullmatch(
                    r"bgp rpki server tcp (\S+) port ([0-9]+) refresh ([0-9]+)", line
                )
                _require(match is not None)
                address = _host(match[1])
                port, refresh = _port(match[2]), _seconds(match[3])
                row = self._row(address, address)
                _require("port" not in row and "refresh" not in row, "Duplicate BGP RPKI cache")
                _once(row, "port", port)
                _once(row, "refresh", refresh)
                return True
            return False
        if len(parents) < 1 or not _router_header(parents[0]):
            if line.startswith(("rpki cache ", "rpki server ")):
                raise ConfigError("RPKI cache command is outside router BGP")
            return False
        if self.profile == "iosxr":
            if len(parents) == 1 and line.startswith("rpki server "):
                match = re.fullmatch(r"rpki server (\S+)", line)
                _require(match is not None)
                address = _host(match[1])
                _require(address not in self._headers, "Duplicate IOS XR RPKI cache header")
                self._headers.add(address)
                self._row(address, address)
                return True
            if len(parents) == 2 and (match := re.fullmatch(r"rpki server (\S+)", parents[1])):
                address = _host(match[1])
                row = self._row(address, address)
                if transport := re.fullmatch(r"transport (tcp|ssh) port ([0-9]+)", line):
                    _require(transport[1] == "tcp", "SSH RPKI transport is not modeled")
                    _once(row, "transport", "tcp")
                    _once(row, "port", _port(transport[2]))
                    return True
                if preference := re.fullmatch(r"preference ([0-9]+)", line):
                    _once(row, "preference", _seconds(preference[1], 255))
                    return True
                if source := re.fullmatch(r"bind-source interface (\S+)", line):
                    _once(row, "bind-source", source[1])
                    return True
                if line.startswith(
                    ("transport ", "preference ", "bind-source ", "username ", "password ")
                ):
                    raise ConfigError("Unsupported IOS XR RPKI cache setting")
            if line.startswith("rpki server "):
                raise ConfigError("Unsupported IOS XR RPKI cache scope")
            return False
        if self.profile == "nxos":
            if len(parents) == 1 and line.startswith("rpki cache "):
                match = re.fullmatch(r"rpki cache (\S+)", line)
                _require(match is not None)
                address = _host(match[1])
                _require(address not in self._headers, "Duplicate NX-OS RPKI cache header")
                self._headers.add(address)
                self._row(address, address)
                return True
            if len(parents) == 2 and (match := re.fullmatch(r"rpki cache (\S+)", parents[1])):
                address = _host(match[1])
                row = self._row(address, address)
                if line.startswith("description "):
                    desc = line.removeprefix("description ")
                    _require(DESCRIPTION.fullmatch(desc) is not None)
                    _once(row, "description", desc)
                    return True
                if match := re.fullmatch(r"transport tcp port ([0-9]+)", line):
                    _once(row, "port", _port(match[1]))
                    return True
                for command, key, maximum in (
                    ("refresh-interval", "refresh-interval", 4294967295),
                    ("retry-interval", "retry-interval", 4294967295),
                    ("expiry-interval", "expiry-interval", 4294967295),
                ):
                    if match := re.fullmatch(command + r" ([0-9]+)", line):
                        _once(row, key, _seconds(match[1], maximum))
                        return True
                if match := re.fullmatch(r"vrf (\S+)", line):
                    _once(row, "vrf", match[1])
                    return True
                if line.startswith(
                    (
                        "description ",
                        "transport ",
                        "refresh-interval ",
                        "retry-interval ",
                        "expiry-interval ",
                        "vrf ",
                        "shutdown",
                    )
                ):
                    raise ConfigError("Unsupported NX-OS RPKI cache setting")
            if line.startswith("rpki cache "):
                raise ConfigError("Unsupported NX-OS RPKI cache scope")
            return False
        if self.profile == "eos":
            if len(parents) == 1 and line.startswith("rpki cache "):
                match = re.fullmatch(r"rpki cache (\S+)", line)
                _require(match is not None and NAME.fullmatch(match[1]) is not None)
                _require(match[1] not in self._headers, "Duplicate EOS RPKI cache header")
                self._headers.add(match[1])
                self._row(match[1])
                return True
            if len(parents) == 2 and (match := re.fullmatch(r"rpki cache (\S+)", parents[1])):
                row = self._row(match[1])
                if line.startswith("host "):
                    _once(row, "address", _host(line[5:]))
                    return True
                if line.startswith(("host ", "port ", "transport ")):
                    raise ConfigError("Unsupported EOS RPKI cache setting")
            if line.startswith("rpki cache "):
                raise ConfigError("Unsupported EOS RPKI cache scope")
            return False
        return False

    def data(self) -> dict | None:
        if not self.config.get("cache"):
            if set(self.config) == {"profile"}:
                return None
        result = self.config
        validate(result)
        return result


def validate(data: dict) -> None:
    _validate_rows(data)


def render(profile: str, data: dict) -> str:
    """Render cache settings as a standalone RPKI fragment.

    CLI RPKI lines are indented relative to an existing `router bgp` context;
    the BGP header is owned by the main BGP projection. VyOS lines are complete.
    """
    _require(
        isinstance(profile, str)
        and profile in PROFILES
        and isinstance(data, dict)
        and data.get("profile") == profile
    )
    validate(data)
    out = []
    for row in data["cache"]:
        if profile in {"ios", "iosxe"}:
            out.append(
                f"bgp rpki server tcp {row['address']} port {row['port']} refresh {row['refresh']}"
            )
        elif profile == "iosxr":
            out.extend((f"rpki server {row['address']}", f" transport tcp port {row['port']}"))
            if "preference" in row:
                out.append(f" preference {row['preference']}")
            if "bind-source" in row:
                out.append(f" bind-source interface {row['bind-source']}")
        elif profile == "nxos":
            out.append(f"rpki cache {row['address']}")
            if "description" in row:
                out.append(f" description {row['description']}")
            if "port" in row:
                out.append(f" transport tcp port {row['port']}")
            for key in ("vrf", "refresh-interval", "retry-interval", "expiry-interval"):
                if key in row:
                    out.append(f" {key} {row[key]}")
        elif profile == "eos":
            out.extend((f"rpki cache {row['id']}", f" host {row['address']}"))
    if profile == "vyos":
        for row in data["cache"]:
            out.append(f"set protocols rpki cache '{row['address']}' port '{row['port']}'")
            out.append(
                f"set protocols rpki cache '{row['address']}' preference '{row['preference']}'"
            )
        if "polling-period" in data:
            out.append(f"set protocols rpki polling-period '{data['polling-period']}'")
    return "\n".join(out) + "\n"
