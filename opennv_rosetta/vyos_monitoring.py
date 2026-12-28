"""VyOS network-event selectors and Prometheus exporter configuration."""

from __future__ import annotations

import re
from ipaddress import ip_address, ip_interface

from .model import ConfigError, ip

PROFILES = {"vyos"}
PREFIX = ("set", "service", "monitoring")
EVENTS = {"route", "link", "addr", "neigh", "rule"}
PORTS = {"node-exporter": 9100, "frr-exporter": 9342, "vpp-exporter": 9482}
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,62}")
BGP = {
    "accept-filtered-prefixes",
    "advertised-prefixes",
    "peer-group",
    "peer-hostname",
    "peer-type",
}
OTHER = {"bgp-l2-vpn", "pim", "detailed-routes"}
STATS = {
    "interfaces",
    "err",
    "buffer-pools",
    "system",
    "workers",
    "nodes",
    "memory",
    "nat44",
    "acl",
}


def _check(ok):
    if not ok:
        raise ConfigError("Invalid or repeated VyOS monitoring setting")


def _put(target, key, value):
    _check(key not in target)
    target[key] = value


def _append(target, key, value):
    values = target.setdefault(key, [])
    _check(value not in values)
    values.append(value)


def _number(value, limit=65535):
    _check(re.fullmatch(r"[1-9][0-9]{0,4}", value) and int(value) <= limit)
    return int(value)


def _name(value):
    _check(isinstance(value, str) and NAME.fullmatch(value))
    return value


class Projection:
    def __init__(self, profile):
        _check(profile == "vyos")
        self.config = {"profile": profile}

    def consume(self, stmt):
        fields = stmt.fields
        if fields[:3] != PREFIX or fields[3:5] == ("prometheus", "blackbox-exporter"):
            return False
        match fields[3:]:
            case ("network-event", "event", event) if event in EVENTS:
                _append(self.config, "network-event", event)
            case ("prometheus", exporter, *args) if exporter in PORTS:
                self._exporter(exporter, args)
            case _:
                return False
        return True

    def _exporter(self, exporter, args):
        row = self.config.setdefault(exporter, {})
        match args:
            case ["listen-address", addr] if exporter != "vpp-exporter":
                _append(row, "listen-address", ip(addr))
            case ["port", value]:
                _put(row, "port", _number(value))
            case ["vrf", vrf]:
                _put(row, "vrf", _name(vrf))
            case ["collectors", "textfile"] if exporter == "node-exporter":
                _put(row, "textfile", True)
            case ["collector", *tail] if exporter == "frr-exporter":
                match tail:
                    case ["bgp", "peer-description", mode] if mode in ("json", "plain-text"):
                        _put(row, "peer-description", mode)
                    case ["bgp", flag] if flag in BGP:
                        _append(row, "bgp-collector", flag)
                    case ["ospf-instance", value]:
                        _append(row, "ospf-instance", _number(value))
                    case [flag] if flag in OTHER:
                        _append(row, "collector", flag)
                    case _:
                        _check(False)
            case ["stat-group", group] if exporter == "vpp-exporter" and group in STATS:
                _append(row, "stat-group", group)
            case _:
                _check(False)

    def data(self):
        if len(self.config) == 1:
            return None
        validate(self.config)
        return self.config


def validate(data):
    """Semantic checks after YANG validation. Do not emit implicit defaults."""
    _check(data["profile"] == "vyos" and len(data) > 1)
    endpoints = {}
    for kind, default in PORTS.items():
        if kind not in data:
            continue
        cfg = data[kind]
        _check(cfg and all(value != [] for value in cfg.values()))
        if "vrf" in cfg:
            _name(cfg["vrf"])
        addresses = cfg.get("listen-address", [])
        for address in addresses:
            _check(ip(address) == address)
        sockets = endpoints.setdefault((cfg.get("vrf"), cfg.get("port", default)), [])
        current = set(addresses)
        for prior in sockets:
            _check(current and prior and current.isdisjoint(prior))
            _check(not any(ip_address(address).is_unspecified for address in current | prior))
        sockets.append(current)


def review(data, device):
    issues = set()
    if "network-event" in data:
        issues.add("vyos-event-volume-and-destination-review-required")
    owned = {
        (row["config"].get("vrf"), str(ip_interface(address).ip))
        for row in device.get("interfaces", {}).get("interface", [])
        for address in row["config"].get("address", [])
    }
    for kind in PORTS.keys() & data.keys():
        cfg = data[kind]
        issues.add("vyos-exporter-access-and-counter-review-required")
        if kind == "vpp-exporter":
            issues.add("vyos-vpp-exporter-runtime-and-stats-review-required")
            continue
        if not cfg.get("listen-address") or any(
            ip_address(a).is_unspecified for a in cfg["listen-address"]
        ):
            issues.add("vyos-exporter-wildcard-listener-review-required")
        for value in cfg.get("listen-address", []):
            if (cfg.get("vrf"), value) not in owned and not (
                "vrf" not in cfg and ip_address(value).is_loopback
            ):
                issues.add("vyos-exporter-listener-ownership-unverified")
    return issues


def render(profile, data):
    _check(profile == data["profile"] == "vyos")
    prefix = " ".join(PREFIX)
    lines = [f"{prefix} network-event event {event}" for event in data.get("network-event", [])]
    for kind in PORTS:
        cfg = data.get(kind, {})
        base = f"{prefix} prometheus {kind}"
        for address in cfg.get("listen-address", []):
            lines.append(f"{base} listen-address {address}")
        for key in ("port", "vrf"):
            if key in cfg:
                lines.append(f"{base} {key} {cfg[key]}")
        if cfg.get("textfile"):
            lines.append(f"{base} collectors textfile")
        for key, command in (
            ("bgp-collector", "collector bgp"),
            ("collector", "collector"),
            ("ospf-instance", "collector ospf-instance"),
            ("stat-group", "stat-group"),
        ):
            lines.extend(f"{base} {command} {v}" for v in cfg.get(key, []))
        if "peer-description" in cfg:
            lines.append(f"{base} collector bgp peer-description {cfg['peer-description']}")
    return "\n".join(lines) + "\n"
