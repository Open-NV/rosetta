"""Bounded VyOS read-only TFTP server settings."""

from __future__ import annotations

import re

from .model import ConfigError, ip

_VRF = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}")
_DIRECTORY = re.compile(r"/config/[A-Za-z0-9_-][A-Za-z0-9_.-]*(?:/[A-Za-z0-9_-][A-Za-z0-9_.-]*)*")


def _check(condition):
    if not condition:
        raise ConfigError("Invalid or conflicting VyOS file service setting")


def _put(row, key, value):
    _check(key not in row)
    row[key] = value


def _address(value):
    canonical = ip(value)
    _check(canonical == value)
    return canonical


def validate(settings):
    """Validate explicit configuration only; never infer VyOS defaults."""
    _check(isinstance(settings, dict) and bool(settings) and set(settings) == {"tftp-server"})
    server = settings["tftp-server"]
    _check(
        isinstance(server, dict)
        and bool(server)
        and set(server) <= {"directory", "tftp-listener", "port"}
    )
    if "directory" in server:
        _check(
            isinstance(server["directory"], str)
            and _DIRECTORY.fullmatch(server["directory"]) is not None
        )
    if "tftp-listener" in server:
        listeners = server["tftp-listener"]
        _check(isinstance(listeners, list) and bool(listeners))
        seen_addresses = set()
        for row in listeners:
            _check(
                isinstance(row, dict)
                and set(row) in ({"address"}, {"address", "vrf"})
                and isinstance(row.get("address"), str)
            )
            address = _address(row["address"])
            _check(address not in seen_addresses)
            seen_addresses.add(address)
            if "vrf" in row:
                _check(isinstance(row["vrf"], str) and _VRF.fullmatch(row["vrf"]) is not None)
    if "port" in server:
        _check(type(server["port"]) is int and 1 <= server["port"] <= 65535)
    # When the TFTP service is configured, VyOS requires both fields.
    _check("directory" in server and "tftp-listener" in server)


def consume(settings, fields):
    """Consume one absolute VyOS ``set`` command into the presence container."""
    match fields:
        case ("set", "service", "tftp-server", "directory", value):
            _put(settings.setdefault("tftp-server", {}), "directory", value)
        case ("set", "service", "tftp-server", "listen-address", address):
            row = {"address": _address(address)}
            settings.setdefault("tftp-server", {}).setdefault("tftp-listener", []).append(row)
        case ("set", "service", "tftp-server", "listen-address", address, "vrf", vrf):
            row = {"address": _address(address), "vrf": vrf}
            settings.setdefault("tftp-server", {}).setdefault("tftp-listener", []).append(row)
        case ("set", "service", "tftp-server", "port", value):
            _check(isinstance(value, str) and re.fullmatch(r"[1-9][0-9]{0,4}", value))
            number = int(value)
            _check(number <= 65535)
            _put(settings.setdefault("tftp-server", {}), "port", number)
        case ("set", "service", "tftp-server", *_):
            raise ConfigError("Unmodeled VyOS file service command")
        case _:
            return False
    return True


def lines(settings):
    """Yield canonical VyOS commands for an already validated projection."""
    validate(settings)
    if server := settings.get("tftp-server"):
        if "directory" in server:
            yield f"set service tftp-server directory '{server['directory']}'"
        for row in server["tftp-listener"]:
            command = f"set service tftp-server listen-address '{row['address']}'"
            if "vrf" in row:
                command += f" vrf '{row['vrf']}'"
            yield command
        if "port" in server:
            yield f"set service tftp-server port '{server['port']}'"
