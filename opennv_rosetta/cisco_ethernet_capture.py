"""Offline, bounded Cisco IOS XE EPC procedure examples.

This module renders reviewed commands; it does not connect to devices or run
captures. It intentionally supports one narrow, documentation-only profile.
"""

from __future__ import annotations

import ipaddress
import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from .model import ConfigError

PROFILE = "iosxe-17-epc"
ROOT = "cisco-ethernet-capture:cisco-ethernet-capture"
_NAME = "DOC-CAP"
_INTERFACES = {"GigabitEthernet0/0/1", "GigabitEthernet0/0/2"}
_DOC_NETS = tuple(
    ipaddress.ip_network(prefix) for prefix in ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24")
)


@dataclass(frozen=True)
class EthernetCapture:
    """A strictly bounded offline EPC procedure description."""

    interface: str
    source: str
    destination: str
    duration_seconds: int = 10
    packet_limit: int = 100
    packet_length: int = 128
    buffer_mb: int = 1


@dataclass(frozen=True)
class ClassicIOSCapture:
    """A classic IOS EPC buffer, ACL filter, and CEF capture-point example."""

    interface: str
    source: str
    destination: str
    duration_seconds: int = 10
    buffer_kib: int = 1024
    packet_length: int = 128


def _invalid() -> None:
    raise ConfigError("Invalid or unsupported bounded Cisco EPC example")


def _interface(value: object) -> str:
    if not isinstance(value, str) or value not in _INTERFACES:
        _invalid()
    return value


def _interface_number(value: str) -> str:
    return value.removeprefix("GigabitEthernet")


def _doc_address(value: object) -> str:
    if not isinstance(value, str):
        _invalid()
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        _invalid()
    if str(address) != value:
        _invalid()
    if address.version != 4 or not any(address in network for network in _DOC_NETS):
        _invalid()
    return str(address)


def parse_capture_plan(value: Any) -> EthernetCapture:
    """Parse a JSON-like object and reject unknown keys and unsafe values."""
    required = {
        "profile",
        "interface",
        "source",
        "destination",
        "duration_seconds",
        "packet_limit",
        "packet_length",
        "buffer_mb",
    }
    if not isinstance(value, dict) or set(value) != required:
        _invalid()
    if value["profile"] != PROFILE:
        _invalid()
    interface = _interface(value["interface"])
    for key, low, high in (
        ("duration_seconds", 1, 60),
        ("packet_limit", 1, 500),
        ("packet_length", 64, 256),
        ("buffer_mb", 1, 10),
    ):
        number = value[key]
        if type(number) is not int or not low <= number <= high:
            _invalid()
    return EthernetCapture(
        interface=interface,
        source=_doc_address(value["source"]),
        destination=_doc_address(value["destination"]),
        duration_seconds=value["duration_seconds"],
        packet_limit=value["packet_limit"],
        packet_length=value["packet_length"],
        buffer_mb=value["buffer_mb"],
    )


def render_capture_plan(value: Any) -> tuple[str, ...]:
    """Render setup, bounded capture, stop, and cleanup commands as text only."""
    plan = parse_capture_plan(value)
    return (
        f"monitor capture {_NAME} interface GigabitEthernet {_interface_number(plan.interface)} both",
        f"monitor capture {_NAME} match ipv4 host {plan.source} host {plan.destination}",
        f"monitor capture {_NAME} limit duration {plan.duration_seconds} packet-length {plan.packet_length} packets {plan.packet_limit}",
        f"monitor capture {_NAME} buffer circular size {plan.buffer_mb}",
        f"monitor capture {_NAME} start",
        f"monitor capture {_NAME} stop",
        f"monitor capture {_NAME} clear",
        f"no monitor capture {_NAME}",
    )


def parse_classic_ios_plan(value: Any) -> ClassicIOSCapture:
    """Parse the classic IOS 12.4(20)T+ EPC shape, separately from XE."""
    required = {
        "profile",
        "interface",
        "source",
        "destination",
        "duration_seconds",
        "buffer_kib",
        "packet_length",
    }
    if not isinstance(value, dict) or set(value) != required:
        _invalid()
    if value["profile"] != "ios-classic-epc":
        _invalid()
    interface = _interface(value["interface"])
    for key, low, high in (
        ("duration_seconds", 1, 60),
        ("buffer_kib", 246, 2048),
        ("packet_length", 68, 256),
    ):
        number = value[key]
        if type(number) is not int or not low <= number <= high:
            _invalid()
    return ClassicIOSCapture(
        interface=interface,
        source=_doc_address(value["source"]),
        destination=_doc_address(value["destination"]),
        duration_seconds=value["duration_seconds"],
        buffer_kib=value["buffer_kib"],
        packet_length=value["packet_length"],
    )


def render_classic_ios_plan(value: Any) -> tuple[str, ...]:
    """Render a bounded classic IOS EPC procedure, with explicit cleanup."""
    plan = parse_classic_ios_plan(value)
    return (
        "configure terminal",
        "ip access-list extended DOC-CAP-FILTER",
        f"permit ip host {plan.source} host {plan.destination}",
        f"permit ip host {plan.destination} host {plan.source}",
        "exit",
        "end",
        f"monitor capture buffer DOCBUF size {plan.buffer_kib} max-size {plan.packet_length} circular",
        "monitor capture buffer DOCBUF filter access-list DOC-CAP-FILTER",
        f"monitor capture buffer DOCBUF limit duration {plan.duration_seconds}",
        f"monitor capture point ip cef DOCPOINT GigabitEthernet {_interface_number(plan.interface)} both",
        "monitor capture point associate DOCPOINT DOCBUF",
        "monitor capture point start DOCPOINT",
        "monitor capture point stop DOCPOINT",
        "monitor capture buffer DOCBUF clear",
        "monitor capture point disassociate DOCPOINT",
        f"no monitor capture point ip cef DOCPOINT GigabitEthernet {_interface_number(plan.interface)} both",
        "no monitor capture buffer DOCBUF",
        "configure terminal",
        "no ip access-list extended DOC-CAP-FILTER",
        "end",
    )


def parse_classic_ios_commands(text: str) -> ClassicIOSCapture:
    """Parse only the exact classic IOS sequence emitted by its renderer."""
    if not isinstance(text, str) or len(text) > 4096:
        _invalid()
    lines = text.splitlines()
    if (
        not lines
        or text != "\n".join(lines)
        or any(not line or line != line.strip() for line in lines)
    ):
        _invalid()
    if len(lines) != 20 or lines[:2] != [
        "configure terminal",
        "ip access-list extended DOC-CAP-FILTER",
    ]:
        _invalid()
    src_line = re.fullmatch(r"permit ip host ([0-9.]+) host ([0-9.]+)", lines[2])
    dst_line = re.fullmatch(r"permit ip host ([0-9.]+) host ([0-9.]+)", lines[3])
    buffer_line = re.fullmatch(
        r"monitor capture buffer DOCBUF size ([0-9]+) max-size ([0-9]+) circular", lines[6]
    )
    duration_line = re.fullmatch(r"monitor capture buffer DOCBUF limit duration ([0-9]+)", lines[8])
    point_line = re.fullmatch(
        r"monitor capture point ip cef DOCPOINT GigabitEthernet (0/0/[12]) both", lines[9]
    )
    if any(match is None for match in (src_line, dst_line, buffer_line, duration_line, point_line)):
        _invalid()
    source, destination = src_line.groups()
    if dst_line.groups() != (destination, source):
        _invalid()
    expected_middle = [
        f"permit ip host {source} host {destination}",
        f"permit ip host {destination} host {source}",
        "exit",
        "end",
        lines[6],
        "monitor capture buffer DOCBUF filter access-list DOC-CAP-FILTER",
        lines[8],
        lines[9],
        "monitor capture point associate DOCPOINT DOCBUF",
        "monitor capture point start DOCPOINT",
        "monitor capture point stop DOCPOINT",
        "monitor capture buffer DOCBUF clear",
        "monitor capture point disassociate DOCPOINT",
        f"no monitor capture point ip cef DOCPOINT GigabitEthernet {point_line[1]} both",
        "no monitor capture buffer DOCBUF",
        "configure terminal",
        "no ip access-list extended DOC-CAP-FILTER",
        "end",
    ]
    if lines[2:] != expected_middle:
        _invalid()
    value = {
        "profile": "ios-classic-epc",
        "interface": "GigabitEthernet" + point_line[1],
        "source": source,
        "destination": destination,
        "duration_seconds": int(duration_line[1]),
        "buffer_kib": int(buffer_line[1]),
        "packet_length": int(buffer_line[2]),
    }
    parsed = parse_classic_ios_plan(value)
    if tuple(lines) != render_classic_ios_plan(value):
        _invalid()
    return parsed


def parse_capture_commands(text: str) -> EthernetCapture:
    """Parse only the exact documented command grammar and complete sequence."""
    if not isinstance(text, str) or len(text) > 2048:
        _invalid()
    lines = text.splitlines()
    if (
        not lines
        or text != "\n".join(lines)
        or any(not line or line != line.strip() for line in lines)
    ):
        _invalid()
    patterns = (
        re.compile(r"monitor capture DOC-CAP interface GigabitEthernet (0/0/[12]) both"),
        re.compile(r"monitor capture DOC-CAP match ipv4 host ([0-9.]+) host ([0-9.]+)"),
        re.compile(
            r"monitor capture DOC-CAP limit duration ([0-9]+) packet-length ([0-9]+) packets ([0-9]+)"
        ),
        re.compile(r"monitor capture DOC-CAP buffer circular size ([0-9]+)"),
    )
    if len(lines) != 8:
        _invalid()
    matches = [pattern.fullmatch(lines[index]) for index, pattern in enumerate(patterns)]
    if any(match is None for match in matches):
        _invalid()
    if lines[4:] != [
        "monitor capture DOC-CAP start",
        "monitor capture DOC-CAP stop",
        "monitor capture DOC-CAP clear",
        "no monitor capture DOC-CAP",
    ]:
        _invalid()
    interface = "GigabitEthernet" + matches[0][1]
    source, destination = matches[1].groups()
    duration, packet_length, packet_limit = map(int, matches[2].groups())
    buffer_mb = int(matches[3][1])
    value = {
        "profile": PROFILE,
        "interface": interface,
        "source": source,
        "destination": destination,
        "duration_seconds": duration,
        "packet_limit": packet_limit,
        "packet_length": packet_length,
        "buffer_mb": buffer_mb,
    }
    parsed = parse_capture_plan(value)
    if tuple(lines) != render_capture_plan(value):
        _invalid()
    return parsed


@lru_cache(maxsize=1)
def _yang_schema() -> DataModel:
    folder = Path(__file__).with_name("yang")
    library_data = {
        "ietf-yang-library:modules-state": {
            "module-set-id": "cisco-ethernet-capture-offline",
            "module": [
                {
                    "name": "cisco-ethernet-capture",
                    "revision": "2026-12-29",
                    "conformance-type": "implement",
                }
            ],
        }
    }
    return DataModel(json.dumps(library_data), [str(folder)])


def _validate_yang_plan(value: object) -> dict:
    if not isinstance(value, dict) or set(value) != {ROOT}:
        _invalid()
    try:
        supplied = json.dumps(value, sort_keys=True)
        node = _yang_schema().from_raw(value)
        node.validate(ctype=ContentType.config)
        checked = node.raw_value()
        if json.dumps(checked, sort_keys=True) != supplied:
            _invalid()
        return checked
    except (
        YangsonException,
        TypeError,
        AttributeError,
        KeyError,
        ValueError,
        IndexError,
        OverflowError,
        RecursionError,
    ):
        _invalid()


def model_to_plan(model: object) -> dict:
    """Wrap either strict flat JSON model in the dedicated YANG envelope.

    Input is the IOS XE or classic IOS fixture shape. The returned object is
    validated against ``cisco-ethernet-capture.yang`` before it is returned.
    """
    if not isinstance(model, dict):
        _invalid()
    profile = model.get("profile")
    if not isinstance(profile, str):
        _invalid()
    if profile == PROFILE:
        parsed = parse_capture_plan(model)
        body = {
            "profile": PROFILE,
            "interface": parsed.interface,
            "source": parsed.source,
            "destination": parsed.destination,
            "duration-seconds": parsed.duration_seconds,
            "packet-limit": parsed.packet_limit,
            "packet-length": parsed.packet_length,
            "buffer-mb": parsed.buffer_mb,
        }
        case = "autonomous-iosxe"
    elif profile == "ios-classic-epc":
        parsed = parse_classic_ios_plan(model)
        body = {
            "profile": "ios-classic-epc",
            "interface": parsed.interface,
            "source": parsed.source,
            "destination": parsed.destination,
            "duration-seconds": parsed.duration_seconds,
            "buffer-kib": parsed.buffer_kib,
            "packet-length": parsed.packet_length,
        }
        case = "classic-ios"
    else:
        _invalid()
    return _validate_yang_plan({ROOT: {case: body}})


def plan_to_model(plan: object) -> dict:
    """Unwrap a validated YANG envelope to the strict fixture/model shape."""
    checked = _validate_yang_plan(plan)
    body = checked[ROOT]
    if set(body) == {"autonomous-iosxe"}:
        row = body["autonomous-iosxe"]
        model = {
            "profile": PROFILE,
            "interface": row["interface"],
            "source": row["source"],
            "destination": row["destination"],
            "duration_seconds": row["duration-seconds"],
            "packet_limit": row["packet-limit"],
            "packet_length": row["packet-length"],
            "buffer_mb": row["buffer-mb"],
        }
        parse_capture_plan(model)
        return model
    if set(body) == {"classic-ios"}:
        row = body["classic-ios"]
        model = {
            "profile": "ios-classic-epc",
            "interface": row["interface"],
            "source": row["source"],
            "destination": row["destination"],
            "duration_seconds": row["duration-seconds"],
            "buffer_kib": row["buffer-kib"],
            "packet_length": row["packet-length"],
        }
        parse_classic_ios_plan(model)
        return model
    _invalid()
