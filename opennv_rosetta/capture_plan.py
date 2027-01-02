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
# CLI keyword, model field, minimum, maximum. Packet length and count
# use representation bounds. Each release and line card can impose tighter limits.
_XE_LIMITS = {
    "duration": ("duration-seconds", 1, 1_000_000),
    "every": ("sample-every", 2, 100_000),
    "packet-length": ("packet-length-bytes", 1, 65535),
    "packets": ("packet-count", 1, 4_294_967_295),
    "pps": ("packets-per-second", 1, 1_000_000),
}
_NAME = re.compile(r"[A-Za-z0-9_.-]{1,32}")
_MAC = re.compile(r"[0-9a-f]{4}(?:\.[0-9a-f]{4}){2}")
_ACL_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,31}")
_ACL_RESERVED = {
    "class-map",
    "access-list",
    "buffer",
    "clear",
    "export",
    "interface",
    "limit",
    "match",
    "start",
    "stop",
}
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
        if "%" in raw or address.version != version or str(address) != raw.lower():
            _fail()
        return {"kind": "host", "address": str(address)}, index + 2
    raw = tokens[index]
    try:
        network = ipaddress.ip_network(raw, strict=True)
    except ValueError:
        _fail()
    if "%" in raw or network.version != version or str(network) != raw.lower():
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
        if set(data) == {"profile", "capture"}:
            captures = [data["capture"]]
        elif set(data) == {"profile", "captures"}:
            captures = data["captures"]
            if not isinstance(captures, list) or len(captures) < 2:
                _fail()
            names = []
            for item in captures:
                if not isinstance(item, dict):
                    _fail()
                names.append(_name(item.get("name")))
            if len(set(names)) != len(names):
                _fail()
        else:
            _fail()
        for capture in captures:
            _validate_iosxe_capture(capture)
        return data

    if set(data) != {"profile", "capture"}:
        _fail()
    capture = data["capture"]
    if not isinstance(capture, dict):
        _fail()
    selectors = set(capture) & {"match", "access-list", "class-map"}
    if len(selectors) != 1 or set(capture) - selectors not in (
        {"name"},
        {"name", "interface", "direction"},
    ):
        _fail()
    _name(capture["name"])
    if "interface" in capture:
        _interface(capture["interface"], profile)
        if not isinstance(capture["direction"], str):
            _fail()
        if capture["direction"] not in {"in", "out", "both"}:
            _fail()
    selector = selectors.pop()
    if selector == "match":
        _validate_managed_match(capture[selector])
    else:
        _filter_name(capture[selector])
    return data


def _validate_iosxe_capture(capture: object) -> None:
    required = {"name", "interface", "direction", "buffer"}
    if (
        not isinstance(capture, dict)
        or not required <= set(capture)
        or set(capture)
        - required
        - {field for field, _, _ in _XE_LIMITS.values()}
        - {"match", "access-list"}
        or ("match" in capture) == ("access-list" in capture)
        or not isinstance(capture["direction"], str)
        or capture["direction"] not in {"in", "out", "both"}
    ):
        _fail()
    _name(capture["name"])
    _interface(capture["interface"], "iosxe")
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
    if "match" in capture:
        _validate_xe_match(capture["match"])
    else:
        _filter_name(capture["access-list"])
    for field, low, high in _XE_LIMITS.values():
        if field in capture and (
            type(capture[field]) is not int or not low <= capture[field] <= high
        ):
            _fail()


def _filter_name(name: object) -> None:
    if (
        not isinstance(name, str)
        or not _ACL_NAME.fullmatch(name)
        or name.casefold() in _ACL_RESERVED
    ):
        _fail()


_PORT_OPS = {"eq", "lt", "gt", "neg", "range"}


def _validate_managed_match(match: object) -> None:
    if not isinstance(match, dict):
        _fail()
    basic = match.copy()
    protocol = match.get("protocol")
    if type(protocol) is int:
        if match.get("family") != "ipv6" or not 0 <= protocol <= 255:
            _fail()
        del basic["protocol"]
    for key in ("source-port", "destination-port"):
        if key not in basic:
            continue
        if match.get("family") != "ipv6" or protocol not in ("tcp", "udp", 6, 17):
            _fail()
        test = basic.pop(key)
        if (
            not isinstance(test, dict)
            or not isinstance(test.get("operator"), str)
            or test["operator"] not in _PORT_OPS
        ):
            _fail()
        keys = {"operator", "port"}
        if test["operator"] == "range":
            keys.add("last-port")
        if set(test) != keys or any(
            type(test[k]) is not int or not 0 <= test[k] <= 65535 for k in keys - {"operator"}
        ):
            _fail()
        if "last-port" in test and test["last-port"] < test["port"]:
            _fail()
    _validate_match(basic, {4, 6}, protocol_set={"tcp", "udp"}, allow_bidirectional=True)


def _validate_xe_match(match: object) -> None:
    if not isinstance(match, dict):
        _fail()
    if match == {"family": "any"}:
        return
    if match.get("family") == "mac":
        if set(match) != {"family", "source", "destination"}:
            _fail()
        for side in ("source", "destination"):
            endpoint = match[side]
            if endpoint == {"kind": "any"}:
                continue
            if (
                not isinstance(endpoint, dict)
                or set(endpoint) != {"kind", "address"}
                or endpoint["kind"] != "host"
                or not isinstance(endpoint["address"], str)
                or not _MAC.fullmatch(endpoint["address"])
            ):
                _fail()
        return
    protocols = {"icmp", "tcp", "udp"} if match.get("family") == "ipv4" else {"tcp", "udp"}
    _validate_match(match, {4, 6}, protocol_set=protocols)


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
            if (
                "%" in str(address)
                or address.version != version
                or str(address) != endpoint["address"]
            ):
                _fail()
        else:
            if set(endpoint) != {"kind", "prefix"}:
                _fail()
            try:
                network = ipaddress.ip_network(endpoint["prefix"], strict=True)
            except (TypeError, ValueError):
                _fail()
            if (
                "%" in str(network)
                or network.version != version
                or str(network) != endpoint["prefix"]
            ):
                _fail()
    if "protocol" in match:
        if not isinstance(match["protocol"], str) or match["protocol"] not in protocol_set:
            _fail()
    if "bidirectional" in match and (not allow_bidirectional or match["bidirectional"] is not True):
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


def _unsigned(raw: str, high: int) -> int:
    return 0 if raw == "0" else _decimal(raw, high)


def _port_test(tokens: list[str], index: int) -> tuple[dict | None, int]:
    if index >= len(tokens) or tokens[index].lower() not in _PORT_OPS:
        return None, index
    operator = tokens[index].lower()
    end = index + (3 if operator == "range" else 2)
    if end > len(tokens):
        _fail()
    value = {"operator": operator, "port": _unsigned(tokens[index + 1], 65535)}
    if operator == "range":
        value["last-port"] = _unsigned(tokens[index + 2], 65535)
    return value, end


def _port_text(test: dict) -> str:
    text = f"{test['operator']} {test['port']}"
    if "last-port" in test:
        text += f" {test['last-port']}"
    return text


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
        if bidirectional and version == 6 and protocol.isdecimal():
            protocol = _unsigned(protocol, 255)
        elif protocol not in protocols:
            _fail()
        tokens = tokens[2:]
    source, index = _endpoint(tokens, 0, version)
    source_port = destination_port = None
    if bidirectional and version == 6:
        source_port, index = _port_test(tokens, index)
    destination, index = _endpoint(tokens, index, version)
    if bidirectional and version == 6:
        destination_port, index = _port_test(tokens, index)
    is_bidirectional = False
    if index < len(tokens) and tokens[index].lower() == "bidirectional" and bidirectional:
        is_bidirectional = True
        index += 1
    if index != len(tokens):
        _fail()
    result = {"family": family, "source": source, "destination": destination}
    if protocol is not None:
        result["protocol"] = protocol
    if source_port:
        result["source-port"] = source_port
    if destination_port:
        result["destination-port"] = destination_port
    if is_bidirectional:
        result["bidirectional"] = True
    return result


def _parse_xe_match(tokens: list[str]) -> dict:
    if len(tokens) == 1 and tokens[0].lower() == "any":
        return {"family": "any"}
    if tokens and tokens[0].lower() == "mac":
        match = {"family": "mac"}
        index = 1
        for side in ("source", "destination"):
            if index >= len(tokens):
                _fail()
            if tokens[index].lower() == "any":
                match[side] = {"kind": "any"}
                index += 1
            elif tokens[index].lower() == "host" and index + 1 < len(tokens):
                match[side] = {"kind": "host", "address": tokens[index + 1].lower()}
                index += 2
            else:
                _fail()
        if index != len(tokens):
            _fail()
        return match
    return _parse_match_tokens(
        tokens, allowed_versions={4, 6}, protocols={"icmp", "tcp", "udp"}, bidirectional=False
    )


def _parse_iosxe(statements) -> dict:
    captures = {}
    for statement in statements:
        if statement.parents:
            _fail()
        tokens = statement.command.split()
        if len(tokens) < 3 or tokens[:2] != ["monitor", "capture"]:
            _fail()
        name = _name(tokens[2])
        if name not in captures:
            captures[name] = {"name": name}
        capture = captures[name]
        tail = tokens[3:]
        if tail and tail[0].lower() == "interface":
            if "interface" in capture or len(tail) < 3:
                _fail()
            end = 3 if tail[2].lower() in {"in", "out", "both"} else 4
            if len(tail) < end:
                _fail()
            iface = " ".join(tail[1 : end - 1])
            iface = re.sub(r"(?i)^gi(?=[0-9])", "GigabitEthernet", iface)
            capture["interface"] = _interface(iface, "iosxe")
            capture["direction"] = tail[end - 1].lower()
            tail = tail[end:]
            if not tail:
                continue
            if tail[0].lower() != "match":
                _fail()
        if tail and tail[0].lower() == "match":
            if "match" in capture or "access-list" in capture:
                _fail()
            capture["match"] = _parse_xe_match(tail[1:])
            continue
        if tail and tail[0].lower() == "access-list" and len(tail) == 2:
            if "match" in capture or "access-list" in capture:
                _fail()
            capture["access-list"] = tail[1]
            continue
        if len(tail) == 4 and tail[0].lower() == "buffer":
            if "buffer" in capture:
                _fail()
            # The autonomous 8000V reports the mode after the size in
            # show monitor capture parameter, even if it was sent first.
            if tail[1].lower() == "size":
                raw, mode = tail[2], tail[3].lower()
            elif tail[2].lower() == "size":
                mode, raw = tail[1].lower(), tail[3]
            else:
                _fail()
            capture["buffer"] = {"mode": mode, "size-mb": _decimal(raw, 100)}
            continue
        if len(tail) >= 3 and len(tail) % 2 == 1 and tail[0].lower() == "limit":
            for keyword, raw in zip(tail[1::2], tail[2::2], strict=True):
                bounds = _XE_LIMITS.get(keyword.lower())
                if bounds is None:
                    _fail()
                field, low, high = bounds
                if field in capture:
                    _fail()
                capture[field] = _decimal(raw, high)
                if capture[field] < low:
                    _fail()
            continue
        _fail()
    if not captures:
        _fail()
    parsed = list(captures.values())
    result = (
        {"profile": "iosxe", "capture": parsed[0]}
        if len(parsed) == 1
        else {"profile": "iosxe", "captures": parsed}
    )
    _validate(result)
    return result


def _parse_sdwan(statements) -> dict:
    capture = {}
    for statement in statements:
        tokens = statement.command.split()
        if statement.parents or len(tokens) < 5 or tokens[:2] != ["monitor", "capture"]:
            _fail()
        name = _name(tokens[2])
        if capture.setdefault("name", name) != name:
            _fail()
        tail = tokens[3:]
        if tail[0].lower() == "interface":
            if "interface" in capture or len(tail) < 4:
                _fail()
            capture["interface"] = _interface(" ".join(tail[1:3]), "iosxe_sdwan")
            capture["direction"] = tail[3].lower()
            tail = tail[4:]
            if not tail:
                continue
            if tail[0].lower() != "match":
                _fail()
        if {"match", "access-list", "class-map"}.intersection(capture):
            _fail()
        selector = tail[0].lower()
        if selector == "match":
            capture[selector] = _parse_match_tokens(
                tail[1:], allowed_versions={4, 6}, protocols={"tcp", "udp"}, bidirectional=True
            )
        elif selector in {"access-list", "class-map"} and len(tail) == 2:
            capture[selector] = tail[1]
        else:
            _fail()
    result = {"profile": "iosxe_sdwan", "capture": capture}
    _validate(result)
    return result


def parse_capture_plan(profile: str, native: str) -> dict:
    """Parse a complete declarative capture setup; never accepts activation or data."""
    if not isinstance(profile, str) or profile not in PROFILES:
        _fail()
    if (
        not isinstance(native, str)
        or not native.isascii()
        or any(ord(char) < 32 and char not in "\r\n" or ord(char) == 127 for char in native)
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
    if profile == "iosxe":
        captures = data.get("captures", [data.get("capture")])
        rendered = []
        for item in captures:
            rendered.append(
                f"monitor capture {item['name']} interface {item['interface']} {item['direction']}"
            )
            if "match" in item:
                match = item["match"]
                selector = match["family"]
                if "protocol" in match:
                    selector += f" protocol {match['protocol']}"
                if match["family"] != "any":
                    selector += (
                        f" {_endpoint_text(match['source'])} {_endpoint_text(match['destination'])}"
                    )
                rendered.append(f"monitor capture {item['name']} match {selector}")
            else:
                rendered.append(f"monitor capture {item['name']} access-list {item['access-list']}")
            rendered.append(
                f"monitor capture {item['name']} buffer {item['buffer']['mode']} size {item['buffer']['size-mb']}"
            )
            limits = [
                f"{keyword} {item[field]}"
                for keyword, (field, _, _) in _XE_LIMITS.items()
                if field in item
            ]
            if limits:
                rendered.append(f"monitor capture {item['name']} limit {' '.join(limits)}")
        return "\n".join(rendered) + "\n"
    capture = data["capture"]
    prefix = ["monitor", "capture", capture["name"]]
    pieces = prefix.copy()
    if "interface" in capture:
        pieces.extend(("interface", capture["interface"], capture["direction"]))
    if "match" not in capture:
        selector = "access-list" if "access-list" in capture else "class-map"
        attachment = " ".join(pieces) + "\n" if "interface" in capture else ""
        return attachment + " ".join([*prefix, selector, capture[selector]]) + "\n"
    match = capture["match"]
    pieces.extend(("match", match["family"]))
    if "protocol" in match:
        pieces.extend(("protocol", str(match["protocol"])))
    for side in ("source", "destination"):
        pieces.append(_endpoint_text(match[side]))
        if side + "-port" in match:
            pieces.append(_port_text(match[side + "-port"]))
    if match.get("bidirectional"):
        pieces.append("bidirectional")
    return " ".join(pieces) + "\n"
