"""Check configured EOS IPv4 links against two saved operational snapshots."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from ipaddress import IPv4Interface

from .model import ROOT, ConfigError
from .native import decode_json
from .parsers import parse

_PORT = re.compile(r"Ethernet[1-9][0-9]*(?:/[1-9][0-9]*){0,2}")
_LOOP = re.compile(r"Loopback(?:0|[1-9][0-9]*)")


@dataclass(frozen=True)
class VrfCheck:
    checked_interfaces: int
    matched_interfaces: int
    issues: tuple[str, ...]


def _require(condition):
    if not condition:
        raise ConfigError("Unsupported EOS interface or incomplete IPv4 snapshot")


def _links(raw):
    device = parse("eos", raw)[ROOT]
    instances = {
        row["name"]: row["config"]
        for row in device.get("network-instances", {}).get("network-instance", [])
    }
    _require("default" not in instances)
    instances["default"] = device.get("system", {}).get("config", {})
    ports = {row["name"]: row["config"] for row in device["interfaces"]["interface"]}
    links = {}
    networks = set()
    tags = set()
    for name, cfg in ports.items():
        parent, _, unit = name.partition(".")
        _require(cfg.get("enabled") is not False and not cfg.get("address-client"))
        if _PORT.fullmatch(parent):
            _require(ports[parent].get("routed") is True)
            if unit:
                tag = cfg["dot1q"]["outer-id"]
                _require(re.fullmatch("[1-9][0-9]*", unit) and (parent, tag) not in tags)
                _require(set(cfg["dot1q"]) == {"outer-id"})
                tags.add((parent, tag))
            else:
                _require("dot1q" not in cfg)
                if "address" not in cfg:
                    _require(any(child.startswith(name + ".") for child in ports))
                    continue
        else:
            _require(_LOOP.fullmatch(name))
        addresses = [IPv4Interface(ip) for ip in cfg["address"] if ":" not in ip]
        _require(len(addresses) == 1)
        address = addresses[0]
        prefix = str(address.network)
        if _LOOP.fullmatch(name):
            _require(address.network.prefixlen == 32)
        vrf = cfg.get("vrf", "default")
        _require(instances[vrf].get("ipv4-routing") is True)
        _require((vrf, prefix) not in networks)
        networks.add((vrf, prefix))
        links[name] = (vrf, prefix)
    _require(links)
    return links


def _tables(text):
    data = decode_json(text)["vrfs"]
    _require(isinstance(data, dict) and "default" in data)
    _require(all(name and isinstance(row, dict) for name, row in data.items()))
    return data


def _ready(state, table):
    ip = state["protocols"]["ipv4"]
    return (
        state["vrfState"] == "up"
        and ip["supported"] is True
        and ip["protocolState"] == ip["routingState"] == "up"
        and table["routingDisabled"] is False
    )


def _direct(route, name):
    return (
        route["routeType"] == "connected"
        and route["directlyConnected"] is True
        and route["routeLeaked"] is False
        and route["routeAction"] == "forward"
        and route["kernelProgrammed"] is True
        and route["hardwareProgrammed"] is True
        and route["vias"] == [{"interface": name}]
    )


def _compare(links, states, tables):
    _require(states.keys() == tables.keys())
    members = defaultdict(set)
    connected = defaultdict(set)
    # Index once. The same subnet on a different interface in another VRF is legitimate.
    for vrf, state in states.items():
        ports = state["interfacesV4"]
        _require(isinstance(ports, list) and all(isinstance(p, str) and p for p in ports))
        _require(len(ports) == len(set(ports)))
        for port in ports:
            members[port].add(vrf)
        routes = tables[vrf]["routes"]
        _require(isinstance(routes, dict))
        for route in routes.values():
            if route["routeType"] != "connected":
                continue
            vias = route["vias"]
            _require(isinstance(vias, list) and vias)
            for via in vias:
                port = via["interface"]
                _require(isinstance(port, str) and port)
                if port in links:
                    connected[port].add(vrf)

    issues = set()
    matched = 0
    for name, (vrf, prefix) in links.items():
        local = set()
        if vrf not in states:
            local.add("expected-vrf-missing")
        else:
            if not _ready(states[vrf], tables[vrf]):
                local.add("ipv4-routing-not-ready")
            routes = tables[vrf]["routes"]
            if prefix not in routes:
                local.add("connected-route-missing")
            elif not _direct(routes[prefix], name):
                local.add("connected-route-mismatch")
        if vrf not in members[name]:
            local.add("ipv4-member-missing")
        if members[name] - {vrf}:
            local.add("interface-in-other-vrf")
        if connected[name] - {vrf}:
            local.add("connected-route-in-other-vrf")
        if not local:
            matched += 1
        issues.update(local)
    return VrfCheck(len(links), matched, tuple(sorted(issues)))


def check_eos_vrf(raw: str, membership: str, routing: str) -> VrfCheck:
    """Compare an EOS fragment, 'show vrf' and 'show ip route vrf all' JSON offline."""
    try:
        return _compare(_links(raw), _tables(membership), _tables(routing))
    except (KeyError, IndexError, TypeError, ValueError, AttributeError, RecursionError):
        raise ConfigError("Cannot validate EOS configuration or IPv4 snapshots") from None
