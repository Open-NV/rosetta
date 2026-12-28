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
_VYOS_ETHERNET = re.compile(r"eth(?:0|[1-9][0-9]*)")
_VYOS_SUBINTERFACE = re.compile(r"(eth(?:0|[1-9][0-9]*))\.([1-9][0-9]{0,3})")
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
    _require(data["platform"] in CLASSIC | {"vyos"} and isinstance(data["interface"], str))
    physical, _, unit = data["interface"].partition(".")
    vlan = data.get("vlan")
    if "vlan" in data:
        _require(type(vlan) is int and 1 <= vlan <= 4094)
        if data["platform"] == "vyos":
            match = _VYOS_SUBINTERFACE.fullmatch(data["interface"])
            _require(match and int(match[2]) == vlan)
        else:
            _require(_ETHERNET.fullmatch(physical))
            # Cisco's subinterface number is local; encapsulation is the on-wire VID.
            _require(re.fullmatch("[1-9][0-9]{0,4}", unit) and int(unit) <= 65535)
    elif data["platform"] == "vyos":
        _require(_VYOS_ETHERNET.fullmatch(data["interface"]))
    else:
        _require(physical == data["interface"] and _ETHERNET.fullmatch(physical))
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
    if partner.platform == "vyos":
        local = set()
        handoff = None
        ports = set()
        aliases = []
        tagged_parent = partner.interface.split(".", 1)[0] if partner.vlan is not None else None
        for port in device["interfaces"]["interface"]:
            name, cfg = port["name"], port["config"]
            _require(
                name not in ports
                and (_VYOS_ETHERNET.fullmatch(name) or _VYOS_SUBINTERFACE.fullmatch(name))
            )
            ports.add(name)
            _require(cfg.keys() <= {"name", "address", "enabled", "description", "dot1q", "alias"})
            if "alias" in cfg:
                alias = cfg["alias"]
                _require(isinstance(alias, str) and alias.strip() and alias == alias.strip())
                aliases.append(alias)
            if cfg.get("enabled") is False:
                issues.add("interface-not-enabled")
            addresses = cfg.get("address", [])
            _require(isinstance(addresses, list))
            if name == tagged_parent:
                # A tagged handoff lives only on its VIF; the parent cannot also route.
                _require(not addresses and "dot1q" not in cfg)
                continue
            if "." in name:
                _require(name == partner.interface and tagged_parent is not None)
                subif = _VYOS_SUBINTERFACE.fullmatch(name)
                _require(subif is not None)
                expected_dot1q = {"outer-id": int(subif[2])}
                _require(cfg.get("dot1q") == expected_dot1q)
            else:
                _require("dot1q" not in cfg)
            _require(len(addresses) == 1)
            ip = IPv4Interface(addresses[0])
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
        _require(len(set(aliases)) == len(aliases) and not (set(aliases) & ports))
        _require(partner.interface in ports)
        if tagged_parent is not None and tagged_parent not in ports:
            issues.add("handoff-parent-missing")
        if tagged_parent is not None and not any(
            port["name"] == tagged_parent and port["config"].get("enabled") is not False
            for port in device["interfaces"]["interface"]
        ):
            issues.add("handoff-parent-not-enabled")
        if handoff != partner.address:
            issues.add("handoff-address-or-port-mismatch")
        if partner.vlan is not None and local != partner.exports:
            issues.add("connected-export-mismatch")
        elif not partner.exports <= local:
            issues.add("connected-export-mismatch")
        return local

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
    return local


def _filters(policy, link, partner, peer, issues):
    _require(policy.keys() == {"prefix-list"})
    filters = {p["name"]: p for p in policy["prefix-list"]}
    _require(len(filters) == len(policy["prefix-list"]) == 2)
    if partner.platform == "vyos":
        _require(set(filters) == {link["distribute-list-in"], link["distribute-list-out"]})
    for direction, expected in (("in", peer.exports), ("out", partner.exports)):
        name = link["distribute-list-" + direction]
        row = filters[name]
        _require(row["family"] == "ipv4")
        rules = row["rule"]
        actual = {rule["prefix"] for rule in rules}
        if partner.platform == "vyos":
            ordered = sorted(rules, key=lambda rule: rule["sequence"])
            permits = ordered[:-1]
            terminal = ordered[-1] if ordered else {}
            matches = (
                rules == ordered
                and all(rule.keys() == {"sequence", "action", "prefix"} for rule in permits)
                and all(rule["action"] == "permit" for rule in permits)
                and {rule["prefix"] for rule in permits} == {str(prefix) for prefix in expected}
                and len(permits) == len(expected)
                and terminal.keys() == {"sequence", "action", "prefix", "le"}
                and terminal["action"] == "deny"
                and terminal["prefix"] == "0.0.0.0/0"
                and terminal["le"] == 32
                and all(a["sequence"] < b["sequence"] for a, b in zip(ordered, ordered[1:]))
            )
        else:
            matches = (
                len(rules) == len(actual)
                and actual == {str(prefix) for prefix in expected}
                and all(
                    r.keys() == {"sequence", "action", "prefix"} and r["action"] == "permit"
                    for r in rules
                )
            )
        if not matches:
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
    local_networks = _interface_addresses(device, partner, issues)
    (process,) = device["rip"]["rip-process"]
    if partner.platform == "vyos":
        required = {
            "id",
            "family",
            "vrf",
            "syntax",
            "rip-interface",
            "rip-network",
            "rip-passive-interface",
            "update",
            "timeout",
            "garbage-collection",
        }
        _require(required == process.keys())
        # Even denied local networks can shadow a partner route or the handoff.
        routes = sorted([*_UNSUITABLE, partner.address.network, *peer.exports, *local_networks])
        if any(a.overlaps(b) for a, b in zip(routes, routes[1:])):
            issues.add("connected-network-overlap")
        _require(process["syntax"] == "set" and process["id"] == "default")
        for key, low in (("update", 5), ("timeout", 5), ("garbage-collection", 5)):
            _require(type(process[key]) is int and low <= process[key] <= 2147483647)
    else:
        _require(process.keys() == _PROCESS and process["syntax"] == "classic")
    _require(process["family"] == "ipv4" and process["vrf"] == "default")
    (link,) = process["rip-interface"]
    _require(link.keys() == _LINK)
    if partner.platform == "vyos":
        if link["send-version"] != "2" or link["receive-version"] != "2":
            issues.add("rip-version-mismatch")
    else:
        if (
            process["version"] != 2
            or process["auto-summary"] is not False
            or link["send-version"] != "2"
            or link["receive-version"] != "2"
        ):
            issues.add("rip-version-or-summary-mismatch")
    passive = {p["name"]: p["passive"] for p in process["rip-passive-interface"]}
    if partner.platform == "vyos":
        _require(all(value is True for value in passive.values()))
        excluded_interfaces = {partner.interface}
        if partner.vlan is not None:
            excluded_interfaces.add(partner.interface.split(".", 1)[0])
        if link["name"] != partner.interface or set(passive) != {
            name
            for name in {port["name"] for port in device["interfaces"]["interface"]}
            if name not in excluded_interfaces
        }:
            issues.add("rip-partner-interface-mismatch")
    elif link["name"] != partner.interface or passive != {
        "default": True,
        partner.interface: False,
    }:
        issues.add("rip-partner-interface-mismatch")
    if partner.platform == "vyos":
        networks = {str(network) for network in local_networks | {partner.address.network}}
    else:
        networks = {major_network(n.network_address) for n in partner.exports}
        networks.add(major_network(partner.address.ip))
    if {n["address"] for n in process["rip-network"]} != networks:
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
