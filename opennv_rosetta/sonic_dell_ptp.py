"""Offline typed adapter for the fixture-backed Dell Enterprise SONiC PTP subset."""

from __future__ import annotations

import json
import re
from copy import deepcopy
from functools import lru_cache
from ipaddress import ip_interface
from pathlib import Path

from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from .model import ConfigError

ROOT = "opennv-sonic-dell-ptp:ptp"
_ETH = r"Eth (?:[1-9][0-9]{0,2}/){1,2}[1-9][0-9]{0,2}"
_PORT = re.compile(_ETH + r"\Z")


def _require(ok: bool) -> None:
    if not ok:
        raise ConfigError("Invalid Dell Enterprise SONiC PTP configuration")


@lru_cache(maxsize=1)
def _schema() -> DataModel:
    folder = Path(__file__).with_name("yang")
    return DataModel.from_file(str(folder / "dell-ptp-library.json"), [str(folder)])


def validate(candidate: object) -> dict:
    """Validate the typed Dell boundary-clock subset and cross-field rules."""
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
        raise ConfigError("Invalid Dell Enterprise SONiC PTP YANG data") from None
    data = checked[ROOT]
    _require(data["profile"] == "dell-enterprise")
    ports = [row["name"] for row in data["port"]]
    _require(len(ports) >= 2 and len(ports) == len(set(ports)))
    _require(all(_PORT.fullmatch(name) for name in ports))
    source = data.get("source-interface")
    if data["network-transport"] == "ipv4 multicast":
        _require(source is not None and source["name"] in ports)
        _require(_PORT.fullmatch(source["name"]))
        _require(isinstance(source["address"], str) and "/" in source["address"])
        try:
            parsed = ip_interface(source["address"])
        except ValueError:
            raise ConfigError("Invalid Dell PTP source IPv4 interface") from None
        _require(parsed.version == 4 and str(parsed) == source["address"])
        _require(
            not parsed.ip.is_unspecified
            and not parsed.ip.is_multicast
            and not parsed.ip.is_loopback
            and not parsed.ip.is_reserved
            and (
                parsed.network.prefixlen >= 31
                or parsed.ip
                not in (parsed.network.network_address, parsed.network.broadcast_address)
            )
        )
    else:
        _require(source is None)
    return checked


def parse(text: str) -> dict:
    """Parse only the two documented Dell PTP boundary-clock command forms."""
    _require(isinstance(text, str) and text.isascii() and 0 < len(text) <= 65536)
    text = text.replace("\r\n", "\n")
    _require("\r" not in text and not re.search(r"[^\x0a\x20-\x7e]", text))
    lines = text.splitlines()
    _require(
        lines
        and all(lines)
        and all(
            line == line.strip() or line == " exit" or re.fullmatch(r" ip address \S+", line)
            for line in lines
        )
    )
    prefix = ["ptp mode boundary-clock", "ptp domain-profile default"]
    _require(lines[:2] == prefix)
    _require(not any(line.startswith("ptp mode ") for line in lines[2:]))
    if len(lines) >= 3 and lines[2] == "ptp network-transport l2 multicast":
        _require(len(lines) >= 5 and lines[3].startswith("ptp port add "))
        ports = []
        for line in lines[3:]:
            match = re.fullmatch(r"ptp port add (.+)", line)
            _require(match is not None and _PORT.fullmatch(match[1]) is not None)
            ports.append(match[1])
        return validate(
            {
                ROOT: {
                    "profile": "dell-enterprise",
                    "mode": "boundary-clock",
                    "domain-profile": "default",
                    "network-transport": "l2 multicast",
                    "port": [{"name": p} for p in ports],
                }
            }
        )
    _require(len(lines) >= 9 and lines[2] == "ptp network-transport ipv4 multicast")
    match = re.fullmatch(r"interface (.+)", lines[3])
    _require(match is not None and _PORT.fullmatch(match[1]) is not None)
    source_port = match[1]
    addr_match = re.fullmatch(r" ip address (\S+)", lines[4])
    _require(addr_match is not None and lines[5] == " exit")
    source_match = re.fullmatch(r"ptp source-interface (.+)", lines[6])
    _require(source_match is not None and source_match[1] == source_port)
    ports = []
    for line in lines[7:]:
        port_match = re.fullmatch(r"ptp port add (.+)", line)
        _require(port_match is not None and _PORT.fullmatch(port_match[1]) is not None)
        ports.append(port_match[1])
    return validate(
        {
            ROOT: {
                "profile": "dell-enterprise",
                "mode": "boundary-clock",
                "domain-profile": "default",
                "network-transport": "ipv4 multicast",
                "source-interface": {"name": source_port, "address": addr_match[1]},
                "port": [{"name": p} for p in ports],
            }
        }
    )


def render(candidate: object) -> str:
    """Render validated data in the fixture's canonical command order."""
    data = validate(candidate)[ROOT]
    result = [
        "ptp mode boundary-clock",
        "ptp domain-profile default",
        "ptp network-transport " + data["network-transport"],
    ]
    if data["network-transport"] == "ipv4 multicast":
        source = data["source-interface"]
        result.extend(
            (
                f"interface {source['name']}",
                f" ip address {source['address']}",
                " exit",
                f"ptp source-interface {source['name']}",
            )
        )
    result.extend(f"ptp port add {row['name']}" for row in data["port"])
    return "\n".join(result) + "\n"
