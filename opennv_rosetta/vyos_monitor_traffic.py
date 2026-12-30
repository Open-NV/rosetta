"""Offline typed adapter for a narrow VyOS monitor traffic procedure."""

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

ROOT = "opennv-vyos-monitor-traffic:monitor-traffic"
INTERFACE = "eth0"
PEERS = ("192.0.2.10", "198.51.100.20")
SAVE_PATH = "/tmp/rosetta-vyos-capture.pcap"


def _require(ok: bool) -> None:
    if not ok:
        raise ConfigError("Invalid VyOS monitor traffic procedure")


@lru_cache(maxsize=1)
def _schema() -> DataModel:
    folder = Path(__file__).with_name("yang")
    return DataModel.from_file(str(folder / "vyos-monitor-traffic-library.json"), [str(folder)])


def validate(candidate: object) -> dict:
    """Validate one narrow, synthetic-traffic operational procedure."""
    _require(type(candidate) is dict and set(candidate) == {ROOT})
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
        raise ConfigError("Invalid VyOS monitor traffic YANG data") from None
    data = checked[ROOT]
    _require(data["profile"] == "vyos")
    _require(data["interface"] == INTERFACE)
    _require(data["filter"]["protocol"] == "icmp")
    _require(data["filter"]["peer-address"] in PEERS)
    if "foreground" in data:
        _require(data["foreground"] is True and "save-path" not in data)
    else:
        _require(data.get("save-path") == SAVE_PATH and "foreground" not in data)
    return checked


def parse(text: str) -> dict:
    """Parse exactly one allowlisted foreground or file-save command."""
    _require(type(text) is str and text.isascii() and 0 < len(text) <= 512)
    text = text.replace("\r\n", "\n").removesuffix("\n")
    _require("\n" not in text and re.fullmatch(r"[\x20-\x7e]+", text) is not None)
    match = re.fullmatch(
        r"monitor traffic interface eth0 (?:filter 'icmp and host "
        r"(192\.0\.2\.10|198\.51\.100\.20)'|save "
        r"(/tmp/rosetta-vyos-capture\.pcap) filter 'icmp and host "
        r"(192\.0\.2\.10|198\.51\.100\.20)')",
        text,
    )
    _require(match is not None)
    peer = match[1] or match[3]
    destination = {"save-path": SAVE_PATH} if match[2] is not None else {"foreground": True}
    return validate(
        {
            ROOT: {
                "profile": "vyos",
                "interface": INTERFACE,
                "filter": {"protocol": "icmp", "peer-address": peer},
                **destination,
            }
        }
    )


def render(candidate: object) -> str:
    """Render the canonical operational command without executing it."""
    data = validate(candidate)[ROOT]
    peer = data["filter"]["peer-address"]
    prefix = "monitor traffic interface eth0"
    if data.get("foreground") is True:
        return f"{prefix} filter 'icmp and host {peer}'\n"
    return f"{prefix} save {SAVE_PATH} filter 'icmp and host {peer}'\n"
