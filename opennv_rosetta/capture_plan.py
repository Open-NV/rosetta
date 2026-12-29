"""Strict offline parser and renderer for declarative Cisco EPC setup plans.

These plans describe capture configuration only. They never start, stop, show,
export, or contain captured packet data.
"""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError
from .native import inspect

PROFILES = {"ios", "iosxe", "iosxe_sdwan"}
_NAME = re.compile(r"[A-Za-z0-9_.-]{1,32}")
_IOS_IFACE = re.compile(
    r"(?:FastEthernet|GigabitEthernet|TenGigabitEthernet|Ethernet|Port-channel)"
    r"[0-9]+(?:/[0-9]+){0,4}(?:\.[0-9]+)?",
    re.IGNORECASE,
)
_SDWAN_IFACE = re.compile(
    r"(?:GigabitEthernet|TenGigabitEthernet|Ethernet) +[0-9]+(?:/[0-9]+){0,4}(?:\.[0-9]+)?",
    re.IGNORECASE,
)


def _fail() -> None:
    raise ConfigError("Invalid or unsupported embedded packet capture plan")


def _name(value: object) -> str:
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        _fail()
    return value


def _decimal(value: str, maximum: int) -> int:
    maximum_text = str(maximum)
    if (
        not isinstance(value, str)
        or not value.isascii()
        or not value.isdecimal()
        or len(value) > len(maximum_text)
    ):
        _fail()
    number = int(value)
    if not 1 <= number <= maximum:
        _fail()
    return number


def _interface(value: object, profile: str) -> str:
    if not isinstance(value, str):
        _fail()
    if profile == "iosxe_sdwan":
        if not _SDWAN_IFACE.fullmatch(value):
            _fail()
        if any(ord(char) < 32 or ord(char) == 127 for char in value):
            _fail()
        kind, number = value.split(maxsplit=1)
        return kind + " " + number
    if re.fullmatch(
        r"(?:FastEthernet|GigabitEthernet|TenGigabitEthernet|Ethernet|Port-channel) "
        r"[0-9]+(?:/[0-9]+){0,4}(?:\.[0-9]+)?",
        value,
        re.IGNORECASE,
    ):
        value = value.replace(" ", "")
    if not _IOS_IFACE.fullmatch(value):
        _fail()
    # Keep interface token spelling but normalize the vendor's common type case.
    match = re.fullmatch(
        r"(FastEthernet|GigabitEthernet|TenGigabitEthernet|Ethernet|Port-channel)(.*)",
        value,
        re.IGNORECASE,
    )
    if not match:
        _fail()
    canonical = {
        "fastethernet": "FastEthernet",
        "gigabitethernet": "GigabitEthernet",
        "tengigabitethernet": "TenGigabitEthernet",
        "ethernet": "Ethernet",
        "port-channel": "Port-channel",
    }[match[1].casefold()]
    return canonical + match[2]


def _endpoint(tokens: list[str], index: int, version: int) -> tuple[dict, int]:
    if index >= len(tokens):
        _fail()
    token = tokens[index].lower()
    if token == "any":
        return {"kind": "any"}, index + 1
    if token == "host":
        if index + 1 >= len(tokens):
            _fail()
        raw = tokens[index + 1]
        try:
            address = ipaddress.ip_address(raw)
        except ValueError:
            _fail()
        if address.version != version or str(address) != raw.lower():
            _fail()
        return {"kind": "host", "address": str(address)}, index + 2
    raw = tokens[index]
    try:
        network = ipaddress.ip_network(raw, strict=True)
    except ValueError:
        _fail()
    if network.version != version or str(network) != raw.lower():
        _fail()
    return {"kind": "prefix", "prefix": str(network)}, index + 1


def _endpoint_text(endpoint: dict) -> str:
    if endpoint["kind"] == "any":
        return "any"
    if endpoint["kind"] == "host":
        return "host " + endpoint["address"]
    return endpoint["prefix"]


def _validate(data: object) -> dict:
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("profile"), str)
        or data.get("profile") not in PROFILES
    ):
        _fail()
    profile = data["profile"]
    if profile == "ios":
        if set(data) != {"profile", "buffer", "point", "association"}:
            _fail()
        buffer = data["buffer"]
        point = data["point"]
        association = data["association"]
        if (
            not isinstance(buffer, dict)
            or set(buffer) != {"name", "size-kib", "max-size-bytes", "mode"}
            or type(buffer["size-kib"]) is not int
            or not 246 <= buffer["size-kib"] <= 102400
            or type(buffer["max-size-bytes"]) is not int
            or not 68 <= buffer["max-size-bytes"] <= 9500
            or not isinstance(buffer["mode"], str)
            or buffer["mode"] not in {"circular", "linear"}
        ):
            _fail()
        _name(buffer["name"])
        if (
            not isinstance(point, dict)
            or set(point) != {"name", "family", "switch-path", "interface", "direction"}
            or not isinstance(point["family"], str)
            or point["family"] not in {"ipv4", "ipv6"}
            or not isinstance(point["direction"], str)
            or point["switch-path"] != "cef"
            or point["direction"] not in {"in", "out", "both"}
        ):
            _fail()
        _name(point["name"])
        _interface(point["interface"], profile)
        if (
            not isinstance(association, dict)
            or set(association) != {"point", "buffer"}
            or association != {"point": point["name"], "buffer": buffer["name"]}
        ):
            _fail()
        return data
    if profile == "iosxe":
        if set(data) != {"profile", "capture"}:
            _fail()
        capture = data["capture"]
        if (
            not isinstance(capture, dict)
            or set(capture) != {"name", "interface", "direction", "match", "buffer"}
            or not isinstance(capture["direction"], str)
            or capture["direction"] not in {"in", "out", "both"}
        ):
            _fail()
        _name(capture["name"])
        _interface(capture["interface"], profile)
        buffer = capture["buffer"]
        if (
            not isinstance(buffer, dict)
            or set(buffer) != {"mode", "size-mb"}
            or not isinstance(buffer["mode"], str)
            or buffer["mode"] not in {"circular", "linear"}
            or type(buffer["size-mb"]) is not int
            or not 1 <= buffer["size-mb"] <= 100
        ):
            _fail()
        _validate_match(capture["match"], {4}, protocol_set={"icmp", "tcp", "udp"})
        return data
    if set(data) != {"profile", "capture"}:
        _fail()
    capture = data["capture"]
    if not isinstance(capture, dict) or set(capture) not in (
        {"name", "match"},
        {"name", "interface", "direction", "match"},
    ):
        _fail()
    _name(capture["name"])
    if "interface" in capture:
        _interface(capture["interface"], profile)
        if not isinstance(capture["direction"], str):
            _fail()
        if capture["direction"] not in {"in", "out", "both"}:
            _fail()
    _validate_match(capture["match"], {4, 6}, protocol_set={"tcp", "udp"}, allow_bidirectional=True)
    return data


def _validate_match(
    match: object, versions: set[int], *, protocol_set: set[str], allow_bidirectional: bool = False
) -> None:
    if not isinstance(match, dict):
        _fail()
    required = {"family", "source", "destination"}
    optional = {"protocol", "bidirectional"} if allow_bidirectional else {"protocol"}
    if set(match) - required - optional or not required <= set(match):
        _fail()
    family = match["family"]
    if not isinstance(family, str):
        _fail()
    version = {"ipv4": 4, "ipv6": 6}.get(family)
    if version not in versions:
        _fail()
    for key in ("source", "destination"):
        endpoint = match[key]
        if (
            not isinstance(endpoint, dict)
            or not isinstance(endpoint.get("kind"), str)
            or endpoint.get("kind") not in {"any", "host", "prefix"}
        ):
            _fail()
        if endpoint["kind"] == "any":
            if set(endpoint) != {"kind"}:
                _fail()
        elif endpoint["kind"] == "host":
            if set(endpoint) != {"kind", "address"}:
                _fail()
            try:
                address = ipaddress.ip_address(endpoint["address"])
            except (TypeError, ValueError):
                _fail()
            if address.version != version or str(address) != endpoint["address"]:
                _fail()
        else:
            if set(endpoint) != {"kind", "prefix"}:
                _fail()
            try:
                network = ipaddress.ip_network(endpoint["prefix"], strict=True)
            except (TypeError, ValueError):
                _fail()
            if network.version != version or str(network) != endpoint["prefix"]:
                _fail()
    if "protocol" in match:
        if not isinstance(match["protocol"], str) or match["protocol"] not in protocol_set:
            _fail()
    if "bidirectional" in match and (
        not allow_bidirectional or type(match["bidirectional"]) is not bool
    ):
        _fail()


def _parse_ios(statements) -> dict:
    buffer = point = association = None
    for statement in statements:
        if statement.parents:
            _fail()
        line = statement.command
        match = re.fullmatch(
            r"monitor capture buffer ([A-Za-z0-9_.-]{1,32}) "
            r"(?:size ([0-9]{1,6}) max-size ([0-9]{1,5})|(max-size ([0-9]{1,5}) size ([0-9]{1,6}))) "
            r"(circular|linear)",
            line,
            re.IGNORECASE,
        )
        if match:
            if buffer is not None:
                _fail()
            if match[2] is not None:
                size_raw, max_raw, mode = match[2], match[3], match[7]
            else:
                max_raw, size_raw, mode = match[5], match[6], match[7]
            buffer = {
                "name": match[1],
                "size-kib": _decimal(size_raw, 102400),
                "max-size-bytes": _decimal(max_raw, 9500),
                "mode": mode.lower(),
            }
            continue
        match = re.fullmatch(
            r"monitor capture point (ip|ipv6) cef ([A-Za-z0-9_.-]{1,32}) "
            r"((?:FastEthernet|GigabitEthernet|TenGigabitEthernet|Ethernet|Port-channel)"
            r"[0-9]+(?:/[0-9]+){0,4}(?:\.[0-9]+)?|(?:FastEthernet|GigabitEthernet|TenGigabitEthernet|Ethernet|Port-channel)"
            r" [0-9]+(?:/[0-9]+){0,4}(?:\.[0-9]+)?) (in|out|both)",
            line,
            re.IGNORECASE,
        )
        if match:
            if point is not None:
                _fail()
            point = {
                "name": match[2],
                "family": "ipv4" if match[1].lower() == "ip" else "ipv6",
                "switch-path": "cef",
                "interface": _interface(match[3], "ios"),
                "direction": match[4].lower(),
            }
            continue
        match = re.fullmatch(
            r"monitor capture point associate ([A-Za-z0-9_.-]{1,32}) ([A-Za-z0-9_.-]{1,32})",
            line,
            re.IGNORECASE,
        )
        if match:
            if association is not None:
                _fail()
            association = {"point": match[1], "buffer": match[2]}
            continue
        _fail()
    if buffer is None or point is None or association is None:
        _fail()
    result = {"profile": "ios", "buffer": buffer, "point": point, "association": association}
    _validate(result)
    return result


def _parse_match_tokens(
    tokens: list[str], *, allowed_versions: set[int], protocols: set[str], bidirectional: bool
) -> dict:
    if not tokens:
        _fail()
    family_token = tokens.pop(0).lower()
    family = {"ipv4": "ipv4", "ipv6": "ipv6"}.get(family_token)
    version = {"ipv4": 4, "ipv6": 6}.get(family)
    if version not in allowed_versions:
        _fail()
    protocol = None
    if tokens and tokens[0].lower() == "protocol":
        if len(tokens) < 4:
            _fail()
        protocol = tokens[1].lower()
        if protocol not in protocols:
            _fail()
        tokens = tokens[2:]
    source, index = _endpoint(tokens, 0, version)
    destination, index = _endpoint(tokens, index, version)
    is_bidirectional = False
    if index < len(tokens) and tokens[index].lower() == "bidirectional" and bidirectional:
        is_bidirectional = True
        index += 1
    if index != len(tokens):
        _fail()
    result = {"family": family, "source": source, "destination": destination}
    if protocol is not None:
        result["protocol"] = protocol
    if is_bidirectional:
        result["bidirectional"] = True
    return result


def _parse_iosxe(statements) -> dict:
    capture_name = None
    capture = {"interface": None, "direction": None, "match": None, "buffer": None}
    for statement in statements:
        if statement.parents:
            _fail()
        tokens = statement.command.split()
        if len(tokens) < 3 or tokens[:2] != ["monitor", "capture"]:
            _fail()
        name = _name(tokens[2])
        if capture_name is None:
            capture_name = name
        elif capture_name != name:
            _fail()
        tail = tokens[3:]
        if tail and tail[0].lower() == "interface" and len(tail) in {3, 4}:
            if capture["interface"] is not None:
                _fail()
            if len(tail) == 3:
                iface, direction = tail[1], tail[2].lower()
            else:
                iface, direction = tail[1] + " " + tail[2], tail[3].lower()
            capture["interface"] = _interface(iface, "iosxe")
            capture["direction"] = direction
            continue
        if tail and tail[0].lower() == "match":
            if capture["match"] is not None:
                _fail()
            capture["match"] = _parse_match_tokens(
                tail[1:],
                allowed_versions={4},
                protocols={"icmp", "tcp", "udp"},
                bidirectional=False,
            )
            continue
        if (
            len(tail) == 4
            and tail[0].lower() == "buffer"
            and tail[1].lower() in {"circular", "linear"}
            and tail[2].lower() == "size"
        ):
            if capture["buffer"] is not None:
                _fail()
            size = _decimal(tail[3], 100)
            capture["buffer"] = {"mode": tail[1].lower(), "size-mb": size}
            continue
        _fail()
    if capture_name is None or any(value is None for value in capture.values()):
        _fail()
    result = {"profile": "iosxe", "capture": {"name": capture_name, **capture}}
    _validate(result)
    return result


def _parse_sdwan(statements) -> dict:
    if len(statements) != 1 or statements[0].parents:
        _fail()
    tokens = statements[0].command.split()
    if len(tokens) < 5 or tokens[:2] != ["monitor", "capture"]:
        _fail()
    name = _name(tokens[2])
    tail = tokens[3:]
    capture = {"name": name}
    if tail and tail[0].lower() == "interface":
        if len(tail) < 5:
            _fail()
        if re.fullmatch(
            r"(?:GigabitEthernet|TenGigabitEthernet|Ethernet)[0-9].*", tail[1], re.IGNORECASE
        ):
            interface, direction, marker, tail = tail[1], tail[2].lower(), tail[3].lower(), tail[4:]
        else:
            if len(tail) < 6:
                _fail()
            interface, direction, marker, tail = (
                tail[1] + " " + tail[2],
                tail[3].lower(),
                tail[4].lower(),
                tail[5:],
            )
        capture["interface"] = _interface(interface, "iosxe_sdwan")
        capture["direction"] = direction
        if marker != "match":
            _fail()
    elif tail and tail[0].lower() == "match":
        tail = tail[1:]
    else:
        _fail()
    capture["match"] = _parse_match_tokens(
        tail, allowed_versions={4, 6}, protocols={"tcp", "udp"}, bidirectional=True
    )
    result = {"profile": "iosxe_sdwan", "capture": capture}
    _validate(result)
    return result


def parse_capture_plan(profile: str, native: str) -> dict:
    """Parse a complete declarative capture setup; never accepts activation or data."""
    if not isinstance(profile, str) or profile not in PROFILES:
        _fail()
    if not isinstance(native, str) or any(
        ord(char) < 32 and char not in "\r\n" or ord(char) == 127 for char in native
    ):
        _fail()
    if any(
        line.strip() in {"end", "exit", "commit"} or line.strip().startswith("!")
        for line in native.splitlines()
    ):
        _fail()
    snapshot = inspect(profile, native)
    if profile == "ios":
        return _parse_ios(snapshot.statements)
    if profile == "iosxe":
        return _parse_iosxe(snapshot.statements)
    return _parse_sdwan(snapshot.statements)


def render_capture_plan(profile: str, data: dict) -> str:
    """Render only the explicitly modeled capture setup commands."""
    _validate(data)
    if profile != data["profile"]:
        _fail()
    if profile == "ios":
        buffer, point = data["buffer"], data["point"]
        return (
            f"monitor capture buffer {buffer['name']} size {buffer['size-kib']} "
            f"max-size {buffer['max-size-bytes']} {buffer['mode']}\n"
            f"monitor capture point {point['family'].replace('ipv4', 'ip')} cef {point['name']} "
            f"{point['interface']} {point['direction']}\n"
            f"monitor capture point associate {point['name']} {buffer['name']}\n"
        )
    capture = data["capture"]
    if profile == "iosxe":
        match = capture["match"]
        proto = f" protocol {match['protocol']}" if "protocol" in match else ""
        return (
            f"monitor capture {capture['name']} interface {capture['interface']} {capture['direction']}\n"
            f"monitor capture {capture['name']} match {match['family']}{proto} "
            f"{_endpoint_text(match['source'])} {_endpoint_text(match['destination'])}\n"
            f"monitor capture {capture['name']} buffer {capture['buffer']['mode']} size {capture['buffer']['size-mb']}\n"
        )
    match = capture["match"]
    pieces = ["monitor", "capture", capture["name"]]
    if "interface" in capture:
        pieces.extend(("interface", capture["interface"], capture["direction"]))
    pieces.extend(("match", match["family"]))
    if "protocol" in match:
        pieces.extend(("protocol", match["protocol"]))
    pieces.extend((_endpoint_text(match["source"]), _endpoint_text(match["destination"])))
    if match.get("bidirectional"):
        pieces.append("bidirectional")
    return " ".join(pieces) + "\n"
