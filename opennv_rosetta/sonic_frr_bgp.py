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
        peers = {neighbor["address"] for neighbor in config["neighbor"]}
        lists = set()
        for item in config.get("prefix-list", []):
            family_name = item["family"]
            key = (family_name, item["name"])
            if key in lists:
                raise _bad()
            lists.add(key)
            version = 4 if family_name == "ipv4" else 6
            sequences = set()
            for entry in item["entry"]:
                seq = entry["seq"]
                if isinstance(seq, bool) or seq in sequences:
                    raise _bad()
                sequences.add(seq)
                prefix = entry["prefix"]
                if not isinstance(prefix, str) or "%" in prefix:
                    raise _bad()
                try:
                    network = ip_network(prefix, strict=True)
                except ValueError:
                    raise _bad() from None
                if network.version != version or str(network) != prefix:
                    raise _bad()
                ge, le = entry.get("ge"), entry.get("le")
                if ge is not None and (
                    isinstance(ge, bool) or ge <= network.prefixlen or ge > network.max_prefixlen
                ):
                    raise _bad()
                if le is not None and (
                    isinstance(le, bool) or le < network.prefixlen or le > network.max_prefixlen
                ):
                    raise _bad()
                if ge is not None and le is not None and ge > le:
                    raise _bad()
        if "router-id" in config:
            _address(config["router-id"], router_id=True)
        for neighbor in config["neighbor"]:
            if _address(neighbor["address"]) != neighbor["address"]:
                raise _bad()
        for family in config["afi-safi"]:
            name = family["name"]
            if name in {"ipv4-unicast", "ipv6-unicast"}:
                expected_version = 4 if name == "ipv4-unicast" else 6
                if set(family) - {
                    "name",
                    "activate",
                    "network",
                    "prefix-list-in",
                    "prefix-list-out",
                }:
                    raise _bad()
                if not any(
                    family.get(key)
                    for key in ("activate", "network", "prefix-list-in", "prefix-list-out")
                ):
                    raise _bad()
                version_name = "ipv4" if expected_version == 4 else "ipv6"
                active = set(family.get("activate", []))
                if not active <= peers or len(active) != len(family.get("activate", [])):
                    raise _bad()
                for direction in ("prefix-list-in", "prefix-list-out"):
                    refs = family.get(direction, [])
                    used = set()
                    for ref in refs:
                        address, list_name = ref["neighbor"], ref["name"]
                        if (
                            address not in active
                            or address in used
                            or (version_name, list_name) not in lists
                        ):
                            raise _bad()
                        used.add(address)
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
        case ["neighbor", addr, "prefix-list", name, direction] if family["name"] in {
            "ipv4-unicast",
            "ipv6-unicast",
        } and direction in {"in", "out"}:
            address = _address(addr)
            family.setdefault(f"prefix-list-{direction}", []).append(
                {"neighbor": address, "name": name}
            )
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
    prefix_lists = {}
    family = None
    ended = False
    for line in text.splitlines():
        words = line.split()
        if not words or words == ["!"]:
            continue
        if words[:2] in (["ip", "prefix-list"], ["ipv6", "prefix-list"]):
            if family is not None:
                raise _bad()
            if len(words) not in (7, 9, 11) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", words[2]):
                raise _bad()
            if words[3] != "seq" or not re.fullmatch(r"[1-9][0-9]{0,9}", words[4]):
                raise _bad()
            if words[5] not in {"permit", "deny"}:
                raise _bad()
            version = "ipv4" if words[0] == "ip" else "ipv6"
            entry = {"seq": int(words[4]), "action": words[5], "prefix": words[6]}
            if words[6] == "any":
                if len(words) != 7:
                    raise _bad()
                entry.update(
                    {"prefix": "0.0.0.0/0", "le": 32}
                    if version == "ipv4"
                    else {"prefix": "::/0", "le": 128}
                )
            pos = 7
            while pos < len(words):
                key = words[pos]
                if pos + 1 >= len(words) or key not in {"ge", "le"} or key in entry:
                    raise _bad()
                if not re.fullmatch(r"0|[1-9][0-9]{0,2}", words[pos + 1]):
                    raise _bad()
                entry[key] = int(words[pos + 1])
                pos += 2
            row_key = (version, words[2])
            row = prefix_lists.setdefault(
                row_key, {"family": version, "name": words[2], "entry": []}
            )
            row["entry"].append(entry)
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
    for af in config["afi-safi"]:
        for direction in ("prefix-list-in", "prefix-list-out"):
            if direction in af:
                af[direction].sort(key=lambda ref: ref["neighbor"])
    if prefix_lists:
        config["prefix-list"] = sorted(
            prefix_lists.values(), key=lambda row: (row["family"], row["name"])
        )
        for row in config["prefix-list"]:
            row["entry"].sort(key=lambda entry: entry["seq"])
    candidate = {ROOT: config}
    validate(candidate)
    return candidate


def render(candidate: dict) -> str:
    """Generate FRR file syntax without inferring any omitted settings."""
    validate(candidate)
    config = candidate[ROOT]
    lines = []
    for item in sorted(config.get("prefix-list", []), key=lambda row: (row["family"], row["name"])):
        command = "ip" if item["family"] == "ipv4" else "ipv6"
        for entry in sorted(item["entry"], key=lambda row: row["seq"]):
            line = f"{command} prefix-list {item['name']} seq {entry['seq']} {entry['action']} {entry['prefix']}"
            for bound in ("ge", "le"):
                if bound in entry:
                    line += f" {bound} {entry[bound]}"
            lines.append(line)
    lines.append(f"router bgp {config['local-as']}")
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
        for direction in ("in", "out"):
            refs = family.get(f"prefix-list-{direction}", [])
            for ref in sorted(refs, key=lambda row: row["neighbor"]):
                lines.append(f"  neighbor {ref['neighbor']} prefix-list {ref['name']} {direction}")
        lines.extend(f"  network {prefix}" for prefix in family.get("network", []))
        lines.extend(f"  local-install {port}" for port in family.get("local-install", []))
        lines.append(" exit-address-family")
    lines.append("exit")
    return "\n".join(lines) + "\n"
