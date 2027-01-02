"""Offline adapter for a standalone FRR unicast, FlowSpec and BGP-LS routing file."""

from __future__ import annotations

import json
import re
from copy import deepcopy
from functools import lru_cache
from ipaddress import ip_address, ip_network
from pathlib import Path

from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from .model import ConfigError

ROOT = "opennv-sonic-frr-bgp:bgp-config"
_FAMILIES = {
    "ipv4-unicast": "ipv4 unicast",
    "ipv6-unicast": "ipv6 unicast",
    "ipv4-flowspec": "ipv4 flowspec",
    "ipv6-flowspec": "ipv6 flowspec",
    "link-state": "link-state link-state",
}
_NAMES = {v: k for k, v in _FAMILIES.items()}
_NAMES["link-state"] = "link-state"


def _bad():
    return ConfigError("Invalid or unsupported standalone FRR BGP configuration")


@lru_cache(maxsize=1)
def _schema():
    folder = Path(__file__).with_name("yang")
    return DataModel.from_file(str(folder / "frr-bgp-library.json"), [str(folder)])


def _address(text, *, router_id=False):
    if not isinstance(text, str) or "%" in text:
        raise _bad()
    try:
        value = ip_address(text)
    except ValueError:
        raise _bad() from None
    if value.is_multicast or value.is_unspecified or str(value) == "255.255.255.255":
        raise _bad()
    if router_id and value.version != 4:
        raise _bad()
    return str(value)


def validate(candidate: object) -> None:
    """Check types, uniqueness, family scope and references before emitting commands."""
    if not isinstance(candidate, dict) or set(candidate) != {ROOT}:
        raise _bad()
    try:
        node = _schema().from_raw(deepcopy(candidate))
        node.validate(ctype=ContentType.config)
        if json.dumps(node.raw_value(), sort_keys=True) != json.dumps(candidate, sort_keys=True):
            raise _bad()
        config = candidate[ROOT]
        if "router-id" in config:
            _address(config["router-id"], router_id=True)
        for neighbor in config["neighbor"]:
            if _address(neighbor["address"]) != neighbor["address"]:
                raise _bad()
        for family in config["afi-safi"]:
            name = family["name"]
            if name in {"ipv4-unicast", "ipv6-unicast"}:
                expected_version = 4 if name == "ipv4-unicast" else 6
                if set(family) - {"name", "activate", "network"}:
                    raise _bad()
                if not family.get("activate") and not family.get("network"):
                    raise _bad()
                networks = family.get("network", [])
                if len(networks) != len(set(networks)):
                    raise _bad()
                for prefix in networks:
                    if not isinstance(prefix, str) or "%" in prefix:
                        raise _bad()
                    try:
                        network = ip_network(prefix, strict=True)
                    except ValueError:
                        raise _bad() from None
                    if network.version != expected_version or str(network) != prefix:
                        raise _bad()
            if "local-install" in family:
                ports = family["local-install"]
                if not ports or ("any" in ports and len(ports) != 1):
                    raise _bad()
    except (
        YangsonException,
        TypeError,
        AttributeError,
        KeyError,
        ValueError,
        OverflowError,
        RecursionError,
        IndexError,
    ):
        raise _bad() from None


def _once(row, key, value):
    if key in row:
        raise _bad()
    row[key] = value


def _asn(text):
    if not re.fullmatch(r"[1-9][0-9]{0,9}", text):
        raise _bad()
    return int(text)


def _family_line(family, words):
    match words:
        case ["neighbor", addr, "activate"]:
            family["activate"].append(_address(addr))
        case ["network", prefix] if family["name"] in {"ipv4-unicast", "ipv6-unicast"}:
            family.setdefault("network", []).append(prefix)
        case ["local-install", port] if family["name"] in {"ipv4-flowspec", "ipv6-flowspec"}:
            family.setdefault("local-install", []).append(port)
        case ["distribute", "bgp-fabric-link-state"] if family["name"] == "link-state":
            _once(family, "fabric", {})
        case ["distribute", "bgp-fabric-link-state", "instance-id", ident] if (
            family["name"] == "link-state"
        ):
            _once(family, "fabric", {"instance-id": ident})
        case _:
            raise _bad()


def parse(text: str) -> dict:
    """Read a single router block or its selected running configuration lines."""
    if not isinstance(text, str) or len(text) > 65536 or re.search(r"[^\x20-\x7e\t\r\n]", text):
        raise _bad()
    config = {}
    neighbors = {}
    family = None
    ended = False
    for line in text.splitlines():
        words = line.split()
        if not words or words == ["!"]:
            continue
        if ended:
            raise _bad()
        if not config:
            if len(words) != 3 or words[:2] != ["router", "bgp"]:
                raise _bad()
            config = {"local-as": _asn(words[2]), "afi-safi": []}
        elif family is not None:
            if words == ["exit-address-family"]:
                family = None
            else:
                _family_line(family, words)
        elif words == ["exit"]:
            ended = True
        elif words[0] == "address-family":
            name = _NAMES.get(" ".join(words[1:]))
            if not name:
                raise _bad()
            family = {"name": name, "activate": []}
            config["afi-safi"].append(family)
        else:
            match words:
                case ["bgp", "router-id", addr]:
                    _once(config, "router-id", _address(addr, router_id=True))
                case ["bgp", "default", "ipv4-unicast"] | ["no", "bgp", "default", "ipv4-unicast"]:
                    _once(config, "default-ipv4-unicast", words[0] != "no")
                case ["neighbor", addr, "remote-as", asn]:
                    address = _address(addr)
                    _once(neighbors, address, {"address": address, "remote-as": _asn(asn)})
                case ["neighbor", addr, "passive"] | ["no", "neighbor", addr, "passive"]:
                    address = _address(addr)
                    if address not in neighbors:
                        raise _bad()
                    _once(neighbors[address], "passive", words[0] != "no")
                case _:
                    raise _bad()
    if not config or family is not None:
        raise _bad()
    config["neighbor"] = list(neighbors.values())
    candidate = {ROOT: config}
    validate(candidate)
    return candidate


def render(candidate: dict) -> str:
    """Generate FRR file syntax without inferring any omitted settings."""
    validate(candidate)
    config = candidate[ROOT]
    lines = [f"router bgp {config['local-as']}"]
    if "router-id" in config:
        lines.append(f" bgp router-id {config['router-id']}")
    if "default-ipv4-unicast" in config:
        prefix = "" if config["default-ipv4-unicast"] else "no "
        lines.append(f" {prefix}bgp default ipv4-unicast")
    for peer in config["neighbor"]:
        address = peer["address"]
        lines.append(f" neighbor {address} remote-as {peer['remote-as']}")
        if "passive" in peer:
            prefix = "" if peer["passive"] else "no "
            lines.append(f" {prefix}neighbor {address} passive")
    for family in config["afi-safi"]:
        lines.append(f" address-family {_FAMILIES[family['name']]}")
        if "fabric" in family:
            command = "  distribute bgp-fabric-link-state"
            if "instance-id" in family["fabric"]:
                command += f" instance-id {family['fabric']['instance-id']}"
            lines.append(command)
        lines.extend(f"  neighbor {addr} activate" for addr in family.get("activate", []))
        lines.extend(f"  network {prefix}" for prefix in family.get("network", []))
        lines.extend(f"  local-install {port}" for port in family.get("local-install", []))
        lines.append(" exit-address-family")
    lines.append("exit")
    return "\n".join(lines) + "\n"
