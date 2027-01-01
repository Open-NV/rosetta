"""Offline reader for VyOS monitor traffic operations on Ethernet interfaces."""

from __future__ import annotations

import json
import re
from copy import deepcopy
from functools import lru_cache
from ipaddress import ip_address
from pathlib import Path

from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from .model import ConfigError

ROOT = "opennv-vyos-monitor-traffic:monitor-traffic"
SAVE_PATH = "/tmp/rosetta-vyos-capture.pcap"


def _require(ok: bool) -> None:
    if not ok:
        raise ConfigError("Invalid VyOS monitor traffic procedure")


@lru_cache(maxsize=1)
def _schema() -> DataModel:
    folder = Path(__file__).with_name("yang")
    return DataModel.from_file(str(folder / "vyos-monitor-traffic-library.json"), [str(folder)])


def validate(candidate: object) -> dict:
    """Validate a single traffic monitor operation without executing it."""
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
    _require(re.fullmatch(r"eth[0-9]+(?:\.[0-9]+){0,2}", data["interface"]) is not None)
    port, *tags = data["interface"].split(".")
    _require(int(port[3:]) <= 65535 and all(1 <= int(tag) <= 4094 for tag in tags))
    if "filter" in data:
        filt = data["filter"]
        try:
            addr = ip_address(filt["peer-address"])
        except ValueError:
            raise ConfigError("Invalid traffic monitor address") from None
        _require("%" not in filt["peer-address"] and str(addr) == filt["peer-address"])
        proto = filt["protocol"]
        _require(
            proto not in {"icmp", "icmp6"} or proto == ("icmp" if addr.version == 4 else "icmp6")
        )
        _require("port" not in filt or (type(filt["port"]) is int and proto in {"tcp", "udp"}))
    else:
        _require(data.get("unfiltered") is True)
    _require(data.get("foreground") is True or "save-path" in data)
    return checked


_COMMAND = re.compile(
    r"monitor traffic interface (?P<interface>eth[0-9.]{1,12})"
    r"(?: save (?P<path>/tmp/[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}\.pcap))?"
    r"(?: filter '(?P<protocol>icmp6?|tcp|udp) and "
    r"(?:(?P<host_direction>src|dst) )?host (?P<address>[0-9a-fA-F:.]{2,45})"
    r"(?: and (?:(?P<port_direction>src|dst) )?port (?P<port>[1-9][0-9]{0,4}))?')?"
)


def parse(text: str) -> dict:
    """Read one operational command, keeping host and port directions distinct."""
    _require(type(text) is str and text.isascii() and 0 < len(text) <= 512)
    match = _COMMAND.fullmatch(text.replace("\r\n", "\n").removesuffix("\n"))
    _require(match is not None)
    data = {"profile": "vyos", "interface": match["interface"]}
    if match["path"]:
        data["save-path"] = match["path"]
    else:
        data["foreground"] = True
    if match["protocol"]:
        try:
            address = str(ip_address(match["address"]))
        except ValueError:
            raise ConfigError("Invalid traffic monitor address") from None
        filt = {"protocol": match["protocol"], "peer-address": address}
        if match["host_direction"]:
            filt["host-direction"] = match["host_direction"]
        if match["port"]:
            filt["port"] = int(match["port"])
        if match["port_direction"]:
            filt["port-direction"] = match["port_direction"]
        data["filter"] = filt
    else:
        data["unfiltered"] = True
    return validate({ROOT: data})


def render(candidate: object) -> str:
    """Render a single command. This module never launches a capture."""
    data = validate(candidate)[ROOT]
    words = ["monitor traffic interface", data["interface"]]
    if "save-path" in data:
        words.extend(("save", data["save-path"]))
    if "filter" in data:
        filt = data["filter"]
        pieces = [filt["protocol"], "and"]
        if "host-direction" in filt:
            pieces.append(filt["host-direction"])
        pieces.extend(("host", filt["peer-address"]))
        if "port" in filt:
            pieces.append("and")
            if "port-direction" in filt:
                pieces.append(filt["port-direction"])
            pieces.extend(("port", str(filt["port"])))
        words.extend(("filter", "'" + " ".join(pieces) + "'"))
    return " ".join(words) + "\n"


def interface_status(candidate, configuration):
    """Resolve Ethernet, VLAN and QinQ parents without returning any input values."""
    from .model import ROOT as DEVICE
    from .parsers import parse as parse_device

    name = validate(candidate)[ROOT]["interface"]
    if configuration is None:
        return "not-checked"
    try:
        device = parse_device("vyos", configuration)[DEVICE]
    except ConfigError:
        raise ConfigError("Invalid VyOS configuration for monitor review") from None
    ports = {p["name"]: p["config"] for p in device.get("interfaces", {}).get("interface", [])}
    physical, *tags = name.split(".")
    parent = ports.get(physical, {})
    scopes = [parent]
    selected = ports.get(name)
    if tags:
        service = next(
            (
                item
                for item in parent.get("vyos-qinq", {}).get("service-vlan", ())
                if item["vlan-id"] == int(tags[0])
            ),
            None,
        )
        if service is not None:
            if len(tags) == 1:
                if selected is not None:
                    return "ambiguous"
                selected = service["outer"]
            else:
                scopes.append(service["outer"])
                selected = next(
                    (
                        item["config"]
                        for item in service["customer-vlan"]
                        if item["vlan-id"] == int(tags[1])
                    ),
                    None,
                )
    if selected is None:
        return "missing"
    if any(scope.get("enabled") is False for scope in [*scopes, selected]):
        return "disabled"
    return "configured"
