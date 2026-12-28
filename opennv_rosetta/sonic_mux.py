"""SONiC dual-ToR link probe settings and per-Ethernet MUX host endpoints."""

from __future__ import annotations

import re
from ipaddress import ip_interface

from .model import ConfigError

PROFILES = {"sonic"}
COUNTERS = {
    "interval-v4",
    "interval-v6",
    "positive-signal-count",
    "negative-signal-count",
    "interval-pck-loss-count-update",
}
PROBE_OPTIONS = {"src-mac": {"ToRMac", "VlanMac"}, "use-well-known-mac": {"enabled", "disabled"}}
CABLE_OPTIONS = {
    "cable-type": {"active-active", "active-standby"},
    "prober-type": {"software", "hardware"},
    "neighbor-mode": {"host-route"},
    "state": {"auto", "manual", "active", "standby", "detach"},
}
ENDPOINTS = {"server-ipv4": 4, "server-ipv6": 6, "soc-ipv4": 4, "soc-ipv6": 6}
PORT = re.compile(r"Ethernet(?:0|[1-9][0-9]{0,4})")


def _check(ok):
    if not ok:
        raise ConfigError("Invalid SONiC dual-ToR link probe or MUX cable")


def _host(text, version):
    _check(isinstance(text, str) and "%" not in text)
    try:
        address = ip_interface(text)
    except ValueError:
        raise ConfigError("Invalid SONiC MUX host address") from None
    _check(
        address.version == version
        and str(address) == text
        and address.network.prefixlen == address.max_prefixlen
        and not (
            address.ip.is_multicast
            or address.ip.is_unspecified
            or address.ip.is_loopback
            or address.ip.is_link_local
            or text == "255.255.255.255/32"
        )
    )
    return address.ip


def _decode(fields, allowed):
    _check(isinstance(fields, dict) and fields)
    result = {}
    for raw, value in fields.items():
        _check(isinstance(raw, str) and "-" not in raw and isinstance(value, str))
        field = raw.replace("_", "-")
        _check(field in allowed)
        if field in COUNTERS:
            _check(re.fullmatch("[1-9][0-9]{0,9}", value))
            value = int(value)
        result[field] = value
    return result


class Projection:
    def __init__(self, profile):
        _check(profile == "sonic")
        self.config = {"profile": profile}

    def consume(self, statement):
        if statement.parents == ("MUX_LINKMGR",):
            _check(statement.command == "LINK_PROBER" and "link-prober" not in self.config)
            self.config["link-prober"] = _decode(statement.fields, COUNTERS | set(PROBE_OPTIONS))
        elif statement.parents == ("MUX_CABLE",):
            row = _decode(statement.fields, set(CABLE_OPTIONS) | set(ENDPOINTS))
            self.config.setdefault("cable", []).append({"interface": statement.command, **row})
        else:
            return False
        return True

    def data(self):
        if len(self.config) == 1:
            return None
        if "cable" in self.config:
            self.config["cable"].sort(key=lambda r: r["interface"])
        validate(self.config)
        return self.config


def validate(data):
    _check(isinstance(data, dict) and data.get("profile") == "sonic")
    _check(len(data) > 1 and data.keys() <= {"profile", "link-prober", "cable"})
    if "link-prober" in data:
        probe = data["link-prober"]
        _check(isinstance(probe, dict) and probe)
        for key, value in probe.items():
            if key in COUNTERS:
                _check(type(value) is int and 1 <= value <= 4294967295)
            else:
                _check(
                    key in PROBE_OPTIONS and isinstance(value, str) and value in PROBE_OPTIONS[key]
                )
    cables = data.get("cable", [])
    _check(isinstance(cables, list) and ("cable" not in data or cables))
    seen = set()
    hosts = set()
    for cable in cables:
        _check(
            isinstance(cable, dict) and cable.keys() <= {"interface", *CABLE_OPTIONS, *ENDPOINTS}
        )
        port = cable.get("interface")
        _check(isinstance(port, str) and PORT.fullmatch(port) and port not in seen)
        seen.add(port)
        _check(cable.keys() & {"server-ipv4", "server-ipv6"})
        for option, allowed in CABLE_OPTIONS.items():
            if option in cable:
                _check(isinstance(cable[option], str) and cable[option] in allowed)
        if cable.keys() & {"soc-ipv4", "soc-ipv6"}:
            _check(cable.get("cable-type") == "active-active")
        for field, version in ENDPOINTS.items():
            if field in cable:
                host = _host(cable[field], version)
                _check(host not in hosts)
                hosts.add(host)


def _encode(row):
    return {key.replace("-", "_"): str(value) for key, value in row.items() if key != "interface"}


def config_db(data):
    validate(data)
    result = {}
    if "link-prober" in data:
        result["MUX_LINKMGR"] = {"LINK_PROBER": _encode(data["link-prober"])}
    if "cable" in data:
        result["MUX_CABLE"] = {r["interface"]: _encode(r) for r in data["cable"]}
    return result


def review(data):
    issues = {"sonic-dualtor-topology-and-probe-review-required"}
    if any(row.get("prober-type") == "hardware" for row in data.get("cable", [])):
        issues.add("sonic-mux-hardware-prober-unverified")
    if any(row.get("state", "auto") != "auto" for row in data.get("cable", [])):
        issues.add("sonic-mux-automatic-failover-review-required")
    return issues
