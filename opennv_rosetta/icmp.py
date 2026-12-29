"""Global ICMP controls and explicit IPv4 error generation on Ethernet ports."""

from __future__ import annotations

import re

from . import ethernet
from .model import ConfigError

PROFILES = {"ios", "iosxe", "iosxe_sdwan", "iosxr", "nxos", "eos"}
_RATE_PROFILES = {"ios", "iosxe", "iosxe_sdwan", "iosxr"}
_AUTONOMOUS = {"ios", "iosxe"}
_DISABLE = "no ip icmp rate-limit unreachable"
_UINT = re.compile(r"[1-9][0-9]{0,9}")


def _fail(message: str = "Unsupported or malformed ICMP setting") -> None:
    raise ConfigError(message)


def _profile(profile: str) -> None:
    if not isinstance(profile, str) or profile not in PROFILES:
        _fail("Unsupported ICMP profile")


def _number(value):
    if not _UINT.fullmatch(value) or int(value) > 4294967295:
        _fail("Invalid ICMP threshold or interval")
    return int(value)


def _settings(profile: str, system: dict) -> dict:
    row = system.setdefault("icmp", {"profile": profile})
    if not isinstance(row, dict) or row.get("profile") != profile:
        _fail("ICMP profile mismatch")
    return row


def global_command(profile: str, line: str, system: dict) -> bool:
    """Consume supported global settings; unrelated commands return False."""
    _profile(profile)
    if not isinstance(line, str) or not isinstance(system, dict):
        _fail("Invalid ICMP command input")

    if line == _DISABLE:
        if profile not in _AUTONOMOUS | {"iosxe_sdwan"} or "icmp" in system:
            _fail()
        _settings(profile, system)["unreachable-limit-enabled"] = False
        return True
    if line.startswith(("ip icmp rate-limit", "icmp ipv4 rate-limit", "ipv4 icmp rate-limit")):
        expected = (
            "icmp ipv4 rate-limit unreachable "
            if profile == "iosxr"
            else "ip icmp rate-limit unreachable "
        )
        if profile not in _RATE_PROFILES or not line.startswith(expected):
            _fail("ICMP unreachable-rate syntax is not supported for this profile")
        tokens = line[len(expected) :].split(" ")
        prefix = "unreachable-"
        if tokens[0] == ("DF" if profile == "iosxr" else "df") and profile != "iosxe_sdwan":
            prefix = "unreachable-df-"
            tokens.pop(0)
        values = {}
        if tokens and tokens[0] != "log":
            values[prefix + "rate-ms"] = _number(tokens.pop(0))
        if tokens:
            if profile not in _AUTONOMOUS or tokens[0] != "log" or len(tokens) > 3:
                _fail()
            values[prefix + "logging"] = {
                key: _number(value) for key, value in zip(("packets", "interval-ms"), tokens[1:])
            }
        row = _settings(profile, system)
        if (
            not values
            or "unreachable-limit-enabled" in row
            or {prefix + "rate-ms", prefix + "logging"} & row.keys()
        ):
            _fail("Duplicate or conflicting ICMP setting")
        row.update(values)
        return True

    if line.startswith(("ip tcp path-mtu-discovery", "no ip tcp path-mtu-discovery")):
        if profile != "nxos" or line != "ip tcp path-mtu-discovery":
            _fail("TCP path-MTU discovery setting is NX-OS specific")
        row = _settings(profile, system)
        if set(row) != {"profile"}:
            _fail("Duplicate or conflicting ICMP setting")
        row["tcp-path-mtu-discovery"] = True
        return True

    if line.startswith(("ip icmp redirect", "no ip icmp redirect")):
        if profile != "eos" or line != "no ip icmp redirect":
            _fail("Only EOS global ICMP redirect disablement is supported")
        row = _settings(profile, system)
        if set(row) != {"profile"}:
            _fail("Duplicate or conflicting ICMP setting")
        row["redirects-enabled"] = False
        return True

    return False


# Store explicit native states only. XR disables unreachable messages with
# a positive "disable" command, so its two spellings have reversed polarity.
_IP = {
    "redirects-enabled": ("ip redirects", "no ip redirects"),
    "unreachables-enabled": ("ip unreachables", "no ip unreachables"),
}
_PORT_COMMANDS = {
    "ios": _IP,
    "iosxe": _IP,
    "nxos": _IP,
    "iosxe_sdwan": {"redirects-enabled": _IP["redirects-enabled"]},
    "iosxr": {
        "redirects-enabled": ("ipv4 redirects", "no ipv4 redirects"),
        "unreachables-enabled": ("no ipv4 unreachables disable", "ipv4 unreachables disable"),
    },
}


def _validate_port(name, options):
    if not isinstance(options, dict) or len(options) < 2:
        _fail("Missing interface ICMP control")
    profile = options.get("profile")
    _profile(profile)
    if profile not in _PORT_COMMANDS or not re.fullmatch(
        ethernet.PORTS.get(profile, ethernet.CATALYST), name, re.IGNORECASE
    ):
        _fail("ICMP generation requires a physical Ethernet port on this profile")
    for key, value in options.items():
        if key != "profile" and (key not in _PORT_COMMANDS[profile] or type(value) is not bool):
            _fail("Invalid interface ICMP control")


def consume(profile: str, name: str, line: str, config: dict) -> bool:
    for key, forms in _PORT_COMMANDS.get(profile, {}).items():
        if line in forms:
            options = config.get("ipv4-icmp", {"profile": profile})
            if key in options or options["profile"] != profile:
                _fail("Repeated or conflicting interface ICMP control")
            updated = {**options, key: line == forms[0]}
            _validate_port(name, updated)
            config["ipv4-icmp"] = updated
            return True
    return False


def validate(system: dict, interfaces: list) -> None:
    """Validate the ICMP subtree without making interface-state claims."""
    if not isinstance(system, dict) or not isinstance(interfaces, list):
        _fail("Invalid ICMP validation input")
    for port in interfaces:
        if "ipv4-icmp" in port.get("config", {}):
            _validate_port(port["name"], port["config"]["ipv4-icmp"])
    if "icmp" not in system:
        return
    row = system["icmp"]
    if not isinstance(row, dict):
        _fail()
    profile = row.get("profile")
    _profile(profile)
    keys = set(row)
    if profile in _RATE_PROFILES:
        if "unreachable-limit-enabled" in row:
            if profile == "iosxr" or row["unreachable-limit-enabled"] is not False or len(row) != 2:
                _fail()
            return
        timers = keys - {"profile"}
        allowed = {"unreachable-rate-ms"}
        if profile != "iosxe_sdwan":
            allowed.add("unreachable-df-rate-ms")
        if profile in _AUTONOMOUS:
            allowed.update({"unreachable-logging", "unreachable-df-logging"})
        if not timers or timers - allowed:
            _fail("Invalid ICMP rate-limit shape")
        for key in timers:
            value = row[key]
            if key.endswith("-logging"):
                if not isinstance(value, dict) or set(value) not in (
                    set(),
                    {"packets"},
                    {"packets", "interval-ms"},
                ):
                    _fail()
                items = value.values()
            else:
                items = [value]
            if any(type(item) is not int or not 1 <= item <= 4294967295 for item in items):
                _fail("Invalid ICMP threshold or interval")
    elif profile == "nxos":
        if (
            keys != {"profile", "tcp-path-mtu-discovery"}
            or row["tcp-path-mtu-discovery"] is not True
        ):
            _fail("Invalid NX-OS path-MTU discovery shape")
    elif profile == "eos":
        if keys != {"profile", "redirects-enabled"} or row["redirects-enabled"] is not False:
            _fail("Invalid EOS redirect-control shape")
    else:
        _fail("Unsupported ICMP profile")


def global_lines(profile: str, system: dict) -> list[str]:
    """Render supported global settings as unindented CLI lines."""
    _profile(profile)
    if not isinstance(system, dict) or "icmp" not in system:
        return []
    row = system["icmp"]
    validate(system, [])
    if row["profile"] != profile:
        _fail("ICMP render profile mismatch")
    if "unreachable-limit-enabled" in row:
        return [_DISABLE]
    if profile in _RATE_PROFILES:
        commands = []
        base = (
            "icmp ipv4 rate-limit unreachable"
            if profile == "iosxr"
            else "ip icmp rate-limit unreachable"
        )
        for tag in ("", "df-"):
            prefix = "unreachable-" + tag
            tokens = [base]
            if not {prefix + "rate-ms", prefix + "logging"} & row.keys():
                continue
            if tag:
                tokens.append("DF" if profile == "iosxr" else "df")
            if prefix + "rate-ms" in row:
                tokens.append(str(row[prefix + "rate-ms"]))
            if prefix + "logging" in row:
                log = row[prefix + "logging"]
                tokens.append("log")
                tokens.extend(str(log[k]) for k in ("packets", "interval-ms") if k in log)
            commands.append(" ".join(tokens))
        return commands
    if profile == "nxos":
        return ["ip tcp path-mtu-discovery"]
    if profile == "eos":
        return ["no ip icmp redirect"]
    _fail()


def lines(profile: str, name: str, config: dict) -> list[str]:
    if "ipv4-icmp" not in config:
        return []
    row = config["ipv4-icmp"]
    _validate_port(name, row)
    if row["profile"] != profile:
        _fail("Interface ICMP settings require their original platform")
    return [
        forms[0] if row[key] else forms[1]
        for key, forms in _PORT_COMMANDS[profile].items()
        if key in row
    ]
