"""Compare isolated classic Cisco Ethernet RIP fragments to a separate agreement."""

from __future__ import annotations

import re
from dataclasses import dataclass
from ipaddress import IPv4Interface, IPv4Network

from .device_check import check_device
from .model import ROOT, ConfigError
from .native import decode_json
from .parsers import parse
from .rip import CLASSIC, major_network

_ETHERNET = re.compile(
    r"(?:Fast|Gigabit|TenGigabit|FortyGigabit|HundredGig)?Ethernet(?:0|[1-9][0-9]*)(?:/(?:0|[1-9][0-9]*)){0,3}"
)
_PROCESS = {
    "id",
    "family",
    "vrf",
    "syntax",
    "rip-interface",
    "version",
    "auto-summary",
    "rip-passive-interface",
    "rip-network",
}
_LINK = {"name", "send-version", "receive-version", "distribute-list-in", "distribute-list-out"}
_UNSUITABLE = tuple(
    IPv4Network(x) for x in ("0.0.0.0/8", "127.0.0.0/8", "169.254.0.0/16", "224.0.0.0/3")
)


@dataclass(frozen=True)
class AgreementCheck:
    passed_agreement_checks: bool
    issues: tuple[str, ...]


@dataclass(frozen=True)
class _Partner:
    platform: str
    interface: str
    address: IPv4Interface
    exports: frozenset[IPv4Network]
    vlan: int | None


def _require(condition):
    if not condition:
        raise ConfigError("Invalid or incomplete standalone RIP fragment or agreement")


def _partner(data):
    keys = {"platform", "interface", "address", "export"}
    _require(isinstance(data, dict) and data.keys() in (keys, keys | {"vlan"}))
    _require(data["platform"] in CLASSIC and isinstance(data["interface"], str))
    physical, _, unit = data["interface"].partition(".")
    _require(_ETHERNET.fullmatch(physical))
    vlan = data.get("vlan")
    if "vlan" in data:
        # The subinterface number is a local identifier, not the on-wire VID.
        _require(type(vlan) is int and 1 <= vlan <= 4094)
        _require(re.fullmatch("[1-9][0-9]{0,4}", unit) and int(unit) <= 65535)
    else:
        _require(physical == data["interface"])
    link = IPv4Interface(data["address"])
    _require(str(link) == data["address"] and link.network.prefixlen in (30, 31))
    _require(
        link.network.prefixlen == 31
        or link.ip not in (link.network.network_address, link.network.broadcast_address)
    )
    values = data["export"]
    _require(isinstance(values, list) and values)
    exports = frozenset(IPv4Network(x) for x in values)
    _require(len(exports) == len(values) and {str(n) for n in exports} == set(values))
    # Each export in this narrow profile has a distinct local Ethernet subnet.
    _require(all(8 <= n.prefixlen <= 31 for n in exports))
    return _Partner(data["platform"], data["interface"], link, exports, vlan)


def _agreement(text):
    data = decode_json(text)
    _require(isinstance(data, dict) and data.keys() == {"left", "right"})
    a, b = _partner(data["left"]), _partner(data["right"])
    _require(a.address.network == b.address.network and a.address.ip != b.address.ip)
    _require(a.vlan == b.vlan)
    # Include excluded ranges so an overlap cannot be hidden by a broad summary.
    networks = sorted([*_UNSUITABLE, a.address.network, *a.exports, *b.exports])
    _require(all(not x.overlaps(y) for x, y in zip(networks, networks[1:])))
    return a, b


def _interface_addresses(device, partner, issues):
    local = set()
    handoff = None
    ports = set()
    parent = partner.interface.split(".")[0] if partner.vlan is not None else None
    for port in device["interfaces"]["interface"]:
        name, cfg = port["name"], port["config"]
        _require(name not in ports and (name == partner.interface or _ETHERNET.fullmatch(name)))
        ports.add(name)
        if cfg.get("enabled") is not True:
            issues.add("interface-not-explicitly-enabled")
        allowed = {"name", "description", "enabled"}
        if name == parent:
            _require(cfg.keys() <= allowed)
            continue
        allowed.add("address")
        if name == partner.interface and partner.vlan is not None:
            allowed.add("dot1q")
            if cfg.get("dot1q") != {"outer-id": partner.vlan}:
                issues.add("handoff-vlan-mismatch")
        _require(cfg.keys() <= allowed)
        (address,) = cfg["address"]
        ip = IPv4Interface(address)
        if name == partner.interface:
            handoff = ip
        else:
            if ip.network.prefixlen < 31 and ip.ip in (
                ip.network.network_address,
                ip.network.broadcast_address,
            ):
                issues.add("invalid-local-address")
            if ip.network in local:
                issues.add("duplicate-local-network")
            local.add(ip.network)
    if parent is not None and parent not in ports:
        issues.add("handoff-parent-missing")
    if handoff != partner.address:
        issues.add("handoff-address-or-port-mismatch")
    if local != partner.exports:
        issues.add("connected-export-mismatch")


def _filters(policy, link, partner, peer, issues):
    _require(policy.keys() == {"prefix-list"})
    filters = {p["name"]: p for p in policy["prefix-list"]}
    _require(len(filters) == len(policy["prefix-list"]) == 2)
    for direction, expected in (("in", peer.exports), ("out", partner.exports)):
        name = link["distribute-list-" + direction]
        row = filters[name]
        _require(row["family"] == "ipv4")
        rules = row["rule"]
        actual = {rule["prefix"] for rule in rules}
        if (
            len(rules) != len(actual)
            or actual != {str(prefix) for prefix in expected}
            or any(
                r.keys() != {"sequence", "action", "prefix"} or r["action"] != "permit"
                for r in rules
            )
        ):
            issues.add("import-policy-mismatch" if direction == "in" else "export-policy-mismatch")


def _side(text, partner, peer):
    issues = set()
    report = check_device(partner.platform, text).candidate
    if not report.passed:
        return {"device-check-failed"}
    device = parse(partner.platform, text)[ROOT]
    _require(device.keys() <= {"interfaces", "rip", "routing-policy", "system"})
    _require(device.get("system", {}).keys() <= {"config"})
    _require(device.get("system", {}).get("config", {}).keys() <= {"hostname"})
    _interface_addresses(device, partner, issues)
    (process,) = device["rip"]["rip-process"]
    _require(process.keys() == _PROCESS and process["syntax"] == "classic")
    _require(process["family"] == "ipv4" and process["vrf"] == "default")
    (link,) = process["rip-interface"]
    _require(link.keys() == _LINK)
    if (
        process["version"] != 2
        or process["auto-summary"] is not False
        or link["send-version"] != "2"
        or link["receive-version"] != "2"
    ):
        issues.add("rip-version-or-summary-mismatch")
    passive = {p["name"]: p["passive"] for p in process["rip-passive-interface"]}
    if link["name"] != partner.interface or passive != {"default": True, partner.interface: False}:
        issues.add("rip-partner-interface-mismatch")
    required = {major_network(n.network_address) for n in partner.exports}
    required.add(major_network(partner.address.ip))
    if {n["address"] for n in process["rip-network"]} != required:
        issues.add("rip-network-selection-mismatch")
    _filters(device["routing-policy"], link, partner, peer, issues)
    return issues


def check_extranet(agreement: str, left: str, right: str) -> AgreementCheck:
    """Validate both fragments independently. Return only issue codes, never input values."""
    errors = (
        ConfigError,
        TypeError,
        ValueError,
        KeyError,
        IndexError,
        RecursionError,
        OverflowError,
    )
    try:
        a, b = _agreement(agreement)
    except errors:
        return AgreementCheck(False, ("invalid-agreement",))
    issues = []
    for label, text, local, peer in (("left", left, a, b), ("right", right, b, a)):
        try:
            problems = _side(text, local, peer)
        except errors:
            problems = {"outside-exchange-profile"}
        issues.extend(label + "-" + code for code in sorted(problems))
    return AgreementCheck(not issues, tuple(issues))
