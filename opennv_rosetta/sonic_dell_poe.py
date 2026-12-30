"""Offline typed adapter for a narrow Dell Enterprise SONiC PoE CLI subset.

This is a vendor distribution model. It is not community SONiC CONFIG_DB and
does not claim that any particular hardware port is PoE capable.
"""

from __future__ import annotations

import json
import re
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from .model import ConfigError

ROOT = "opennv-sonic-dell-poe:poe"
_PORT_RE = re.compile(r"Eth (?:[1-9][0-9]{0,2}/){1,2}[1-9][0-9]{0,2}\Z")
_PORT_LINE = re.compile(r"interface (Eth (?:[1-9][0-9]{0,2}/){1,2}[1-9][0-9]{0,2})\Z")
_MAX_TEXT = 16384
_MAX_PORTS = 64  # Input/model safety cap; not a hardware port-count assertion.


def _require(ok: bool) -> None:
    if not ok:
        raise ConfigError("Invalid Dell Enterprise SONiC PoE configuration")


@lru_cache(maxsize=1)
def _schema() -> DataModel:
    folder = Path(__file__).with_name("yang")
    return DataModel.from_file(str(folder / "dell-poe-library.json"), [str(folder)])


def validate(candidate: object) -> dict:
    """Validate typed Dell PoE controls and strict field representation."""
    _require(isinstance(candidate, dict) and set(candidate) == {ROOT})
    try:
        node = _schema().from_raw(deepcopy(candidate))
        node.validate(ctype=ContentType.config)
        checked = node.raw_value()
        _require(json.dumps(checked, sort_keys=True) == json.dumps(candidate, sort_keys=True))
    except (
        YangsonException,
        TypeError,
        AttributeError,
        ValueError,
        KeyError,
        IndexError,
        RecursionError,
    ):
        raise ConfigError("Invalid Dell Enterprise SONiC PoE YANG data") from None
    data = checked[ROOT]
    _require(data["profile"] == "dell-enterprise")
    ports = [row["name"] for row in data.get("port", [])]
    _require(len(ports) <= _MAX_PORTS and len(ports) == len(set(ports)))
    _require(all(_PORT_RE.fullmatch(name) for name in ports))
    _require("power-management" in data or bool(ports))
    _require("port" not in data or bool(ports))
    _require(
        all(
            any(field in row for field in ("enabled", "detection", "priority"))
            for row in data.get("port", [])
        )
    )
    return checked


def parse(text: str) -> dict:
    """Parse only documented Dell PoE global and interface command forms."""
    _require(isinstance(text, str) and text.isascii() and 0 < len(text) <= _MAX_TEXT)
    text = text.replace("\r\n", "\n")
    _require("\r" not in text and not re.search(r"[^\x0a\x20-\x7e]", text))
    lines = text.splitlines()
    _require(lines and all(lines))

    data: dict = {"profile": "dell-enterprise"}
    seen_global = False
    current: dict | None = None
    seen_ports: set[str] = set()
    for line in lines:
        if current is None:
            if line == "poe power management class":
                _require("power-management" not in data and not seen_global)
                data["power-management"] = "class"
                seen_global = True
                continue
            if line == "poe power management dynamic":
                _require("power-management" not in data and not seen_global)
                data["power-management"] = "dynamic"
                seen_global = True
                continue
            match = _PORT_LINE.fullmatch(line)
            _require(match is not None)
            name = match[1]
            _require(name not in seen_ports and len(seen_ports) < _MAX_PORTS)
            seen_ports.add(name)
            current = {"name": name}
            data.setdefault("port", []).append(current)
            continue

        if line == " exit":
            _require(len(current) > 1)
            current = None
            continue
        if line == " poe disable":
            _require(
                "enabled" not in current
                and "detection" not in current
                and "priority" not in current
            )
            current["enabled"] = False
        elif line == " no poe disable":
            _require(
                "enabled" not in current
                and "detection" not in current
                and "priority" not in current
            )
            current["enabled"] = True
        elif line in (" poe detection dot3bt", " poe detection dot3bt+legacy"):
            _require("detection" not in current and current.get("enabled", True))
            current["detection"] = line.removeprefix(" poe detection ")
        elif re.fullmatch(r" poe priority (critical|high|medium|low)", line):
            _require("priority" not in current and current.get("enabled", True))
            current["priority"] = line.removeprefix(" poe priority ")
        else:
            _require(False)
    _require(current is None)
    return validate({ROOT: data})


def render(candidate: object) -> str:
    """Render validated data in canonical CLI order with explicit enable state."""
    data = validate(candidate)[ROOT]
    result = []
    if "power-management" in data:
        result.append(f"poe power management {data['power-management']}")
    for port in data.get("port", []):
        result.append(f"interface {port['name']}")
        if "enabled" in port:
            result.append(" no poe disable" if port["enabled"] else " poe disable")
        if "detection" in port:
            result.append(f" poe detection {port['detection']}")
        if "priority" in port:
            result.append(f" poe priority {port['priority']}")
        result.append(" exit")
    return "\n".join(result) + "\n"
