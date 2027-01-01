"""Offline translation of Dell Enterprise SONiC OSPFv3 running configuration."""

from __future__ import annotations

import json
import re
from copy import deepcopy
from functools import lru_cache
from ipaddress import IPv4Address
from pathlib import Path

from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from . import sonic_frr_routing as frr
from .model import ConfigError

ROOT = "opennv-sonic-dell-ospfv3:ospfv3"
PROFILE = "dell-enterprise"
_INTERVALS = ("hello-interval", "dead-interval", "retransmit-interval", "transmit-delay")
_NUMBERS = ("cost", "priority", *_INTERVALS)
_FLAGS = ("bfd", "mtu-ignore", "passive")
_DISTANCES = ("intra-area", "inter-area", "external")
_SPF = ("delay", "initial-hold", "maximum-hold")
_METRICS = ("metric", "metric-type", "route-map")
_SHARED = {"name", "area", "network", "cost", "hello-interval", "dead-interval", "passive"}
_MAX_INPUT = 1 << 20


def _require(ok, reason="Invalid Dell Enterprise SONiC OSPFv3 configuration"):
    if not ok:
        raise ConfigError(reason)


@lru_cache(maxsize=1)
def _schema():
    folder = Path(__file__).with_name("yang")
    return DataModel.from_file(str(folder / "dell-ospfv3-library.json"), [str(folder)])


def _unique(rows, key):
    _require(len({row[key] for row in rows}) == len(rows), "Duplicate OSPFv3 list key")


def validate(candidate):
    """Keep omitted fields distinct from zero, disabled or an empty command."""
    _require(isinstance(candidate, dict) and candidate.keys() == {ROOT})
    try:
        tree = _schema().from_raw(deepcopy(candidate))
        tree.validate(ctype=ContentType.config)
        checked = tree.raw_value()
        _require(json.dumps(checked, sort_keys=True) == json.dumps(candidate, sort_keys=True))
        body = checked[ROOT]
        for name, key in (("router", "vrf"), ("interface", "name")):
            if name in body:
                _require(body[name])
                _unique(body[name], key)
        for router in body.get("router", []):
            if "router-id" in router:
                rid = router["router-id"]
                _require(str(IPv4Address(rid)) == rid and rid != "0.0.0.0")
            if "redistribute" in router:
                _require(router["redistribute"])
                _unique(router["redistribute"], "protocol")
        for port in body.get("interface", []):
            _require(port.keys() - {"name"}, "Interface has no OSPFv3 settings")
            if "area" in port:
                _require(str(IPv4Address(port["area"])) == port["area"])
    except ConfigError:
        raise
    except (
        YangsonException,
        TypeError,
        ValueError,
        KeyError,
        IndexError,
        AttributeError,
        RecursionError,
        OverflowError,
    ):
        raise ConfigError("Invalid Dell Enterprise SONiC OSPFv3 YANG data") from None
    return checked


def _number(value):
    _require(re.fullmatch(r"0|[1-9][0-9]{0,7}", value))
    return int(value)


def _set(row, key, value):
    _require(key not in row, "Duplicate OSPFv3 setting")
    row[key] = value


def _router(row, words):
    match words:
        case ["ospfv3", "router-id", address]:
            _set(row, "router-id", address)
        case ["distance", value]:
            _set(row.setdefault("distance", {}), "all", _number(value))
        case ["distance", "ospfv3", *pairs]:
            _require(pairs and len(pairs) % 2 == 0)
            for kind, value in zip(pairs[::2], pairs[1::2], strict=True):
                _require(kind in _DISTANCES)
                _set(row.setdefault("distance", {}), kind, _number(value))
        case ["write-multiplier", value]:
            _set(row, "write-multiplier", _number(value))
        case ["timers", "throttle", "spf", first, initial, maximum]:
            _set(row, "spf", dict(zip(_SPF, map(_number, (first, initial, maximum)), strict=True)))
        case ["redistribute", proto, *pairs]:
            _require(len(pairs) % 2 == 0)
            route = {"protocol": proto}
            for key, value in zip(pairs[::2], pairs[1::2], strict=True):
                _require(key in _METRICS)
                _set(route, key, value if key == "route-map" else _number(value))
            row.setdefault("redistribute", []).append(route)
        case _:
            raise ConfigError("Unsupported OSPFv3 router command")


def _interface(row, words):
    _require(words[:2] == ["ipv6", "ospfv3"])
    match words[2:]:
        case [key, value] if key in _NUMBERS:
            _set(row, key, _number(value))
        case [key] if key in _FLAGS:
            _set(row, key, True)
        case ["advertise", "prefix-list", name]:
            _set(row, "advertise", name)
        case ["bfd", "profile", name]:
            _set(row, "bfd-profile", name)
        case [key, value] if key in {"area", "network"}:
            _set(row, key, value)
        case _:
            raise ConfigError("Unsupported OSPFv3 interface command")


def parse(text: str) -> dict:
    """Accept printed sections with or without indentation, including adjacent sections."""
    _require(isinstance(text, str) and 0 < len(text) <= _MAX_INPUT)
    text = text.replace("\r\n", "\n")
    _require(not re.search(r"[^\n\x20-\x7e]", text))
    body = {"profile": PROFILE}
    row = None
    for raw in text.splitlines():
        words = raw.split()
        if not words:
            continue
        if words == ["!"]:
            row = None
        elif words == ["router", "ospfv3"] or (
            len(words) == 4 and words[:3] == ["router", "ospfv3", "vrf"]
        ):
            _require(not raw.startswith(" "))
            row = {"vrf": "default" if len(words) == 2 else words[3]}
            body.setdefault("router", []).append(row)
        elif len(words) == 2 and words[0] == "interface":
            _require(not raw.startswith(" "))
            row = {"name": words[1]}
            body.setdefault("interface", []).append(row)
        else:
            _require(row is not None, "OSPFv3 setting outside a router or interface")
            if "vrf" in row:
                _router(row, words)
            else:
                _interface(row, words)
    return validate({ROOT: body})


def _router_lines(row):
    yield "router ospfv3" + ("" if row["vrf"] == "default" else " vrf " + row["vrf"])
    if "router-id" in row:
        yield " ospfv3 router-id " + row["router-id"]
    if "distance" in row:
        distance = row["distance"]
        if "all" in distance:
            yield f" distance {distance['all']}"
        kinds = [f"{k} {distance[k]}" for k in _DISTANCES if k in distance]
        if kinds:
            yield " distance ospfv3 " + " ".join(kinds)
    if "spf" in row:
        yield " timers throttle spf " + " ".join(str(row["spf"][k]) for k in _SPF)
    if "write-multiplier" in row:
        yield f" write-multiplier {row['write-multiplier']}"
    for route in row.get("redistribute", []):
        options = "".join(f" {k} {route[k]}" for k in _METRICS if k in route)
        yield f" redistribute {route['protocol']}{options}"
    yield "!"


def _interface_lines(row):
    yield "interface " + row["name"]
    for key in (
        "area",
        "network",
        *_NUMBERS,
        "bfd",
        "bfd-profile",
        "passive",
        "mtu-ignore",
        "advertise",
    ):
        if key not in row:
            continue
        word = {"advertise": "advertise prefix-list", "bfd-profile": "bfd profile"}.get(key, key)
        yield " ipv6 ospfv3 " + word + ("" if key in _FLAGS else f" {row[key]}")
    yield "!"


def render(candidate: dict) -> str:
    body = validate(candidate)[ROOT]
    lines = []
    for router in body.get("router", []):
        lines.extend(_router_lines(router))
    for port in body.get("interface", []):
        lines.extend(_interface_lines(port))
    result = "\n".join(lines) + "\n"
    _require(parse(result) == candidate, "Dell OSPFv3 rendering would lose settings")
    return result


def _mapped(rows, mapping):
    """Require an explicit, one-to-one assignment, even for an unchanged loopback."""
    _require(
        isinstance(mapping, dict) and mapping.keys() == {row["name"] for row in rows},
        "Map every OSPFv3 interface exactly once",
    )
    _require(all(isinstance(name, str) for name in mapping.values()))
    _require(len(set(mapping.values())) == len(rows), "Several interfaces map to one destination")
    result = []
    for row in rows:
        name = mapping[row["name"]]
        _require(row.keys() <= _SHARED, "Interface setting has no matching target field")
        _require(
            row["name"].startswith("Loopback") == name.startswith("Loopback"),
            "Cannot exchange Ethernet and loopback roles",
        )
        result.append({**row, "name": name})
    return result


def to_frr(text: str, *, interface_map: dict) -> str:
    """Translate a complete, default-instance Dell fragment for the split FRR adapter."""
    body = parse(text)[ROOT]
    routers = body.get("router", [])
    _require(
        len(routers) == 1
        and routers[0]["vrf"] == "default"
        and routers[0].keys() == {"vrf", "router-id"},
        "FRR conversion needs one default instance with only a router ID",
    )
    ports = _mapped(body.get("interface", []), interface_map)
    _require(
        all(re.fullmatch(r"(?:Ethernet|Loopback)[0-9]+", p["name"]) for p in ports),
        "Use explicit FRR Ethernet and Loopback names",
    )
    data = {"ospf6-router": {"router-id": routers[0]["router-id"]}}
    if ports:
        data["ospf6-interface"] = ports
    return frr.render({frr.ROOT: data})


def from_frr(text: str, *, interface_map: dict) -> str:
    """Translate only a complete FRR OSPF6 instance with no unrelated routing sections."""
    body = frr.parse(text)[frr.ROOT]
    _require(
        "ospf6-router" in body and body.keys() <= {"ospf6-router", "ospf6-interface"},
        "Expected an isolated FRR OSPFv3 instance",
    )
    rows = body.get("ospf6-interface", [])
    _require(all(re.fullmatch(r"(?:Ethernet|Loopback)[0-9]+", p["name"]) for p in rows))
    ports = _mapped(rows, interface_map)
    data = {"profile": PROFILE, "router": [{"vrf": "default", **body["ospf6-router"]}]}
    if ports:
        data["interface"] = ports
    return render({ROOT: data})
