"""Compare isolated Ethernet RIPv2 configurations with a separate agreement."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from ipaddress import IPv4Interface, IPv4Network

from .device_check import check_device
from .frr_rip import parse_frr_rip, render_frr_rip
from .model import ROOT, ConfigError
from .native import decode_json
from .parsers import parse
from .rip import CLASSIC, major_network

_ETHERNET = re.compile(
    r"(?:Fast|Gigabit|TenGigabit|FortyGigabit|HundredGig)?Ethernet(?:0|[1-9][0-9]*)(?:/(?:0|[1-9][0-9]*)){0,3}"
)
_EOS_ETHERNET = re.compile(r"Ethernet[1-9][0-9]{0,2}(?:/[1-9][0-9]{0,2}){0,2}")
_EOS_LOOPBACK = re.compile(r"Loopback(0|[1-9][0-9]{0,3})")
_NEXUS_ETHERNET = re.compile(r"Ethernet[1-9][0-9]{0,2}/[1-9][0-9]{0,2}(?:/[1-9][0-9]{0,2})?")
_XR_NUM = r"(?:0|[1-9][0-9]{0,3})"
_XR_ETHERNET = re.compile(
    rf"(?:GigabitEthernet|TenGigE|TwentyFiveGigE|FortyGigE|HundredGigE|FourHundredGigE){_XR_NUM}(?:/{_XR_NUM}){{3}}"
)
_SONIC_ETHERNET = re.compile(r"Ethernet(?:0|[1-9][0-9]{0,5})")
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
class _Timers:
    update: int
    timeout: int


# This profile excludes explicit timers on IOS, autonomous XE, NX-OS and XR.
_CISCO_DEFAULTS = _Timers(30, 180)


@dataclass(frozen=True)
class _Partner:
    platform: str
    interface: str
    address: IPv4Interface
    exports: frozenset[IPv4Network]
    vlan: int | None
    vrf: str | None
    local_only: frozenset[IPv4Network]

    @property
    def connected(self):
        return self.exports | self.local_only


def _require(condition):
    if not condition:
        raise ConfigError("Invalid or incomplete standalone RIP fragment or agreement")


def _physical_pattern(platform):
    return {
        "iosxr": _XR_ETHERNET,
        "nxos": _NEXUS_ETHERNET,
        "eos": _EOS_ETHERNET,
        "sonic": _SONIC_ETHERNET,
    }.get(platform, _ETHERNET)


def _partner(data):
    keys = {"platform", "interface", "address", "export"}
    _require(isinstance(data, dict) and keys <= data.keys() <= keys | {"vlan", "vrf", "local_only"})
    vrf = data.get("vrf")
    if "vrf" in data:
        _require(
            data["platform"] == "eos"
            and isinstance(vrf, str)
            and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,62}", vrf)
            and vrf.lower() != "default"
        )
    _require(
        data["platform"] in CLASSIC | {"vyos", "iosxr", "nxos", "eos", "sonic"}
        and isinstance(data["interface"], str)
    )
    physical, _, unit = data["interface"].partition(".")
    ethernet = _physical_pattern(data["platform"])
    vlan = data.get("vlan")
    if "vlan" in data:
        _require(type(vlan) is int and 1 <= vlan <= 4094)
        if data["platform"] == "sonic":
            _require(ethernet.fullmatch(physical) and unit == str(vlan))
        elif data["platform"] == "vyos":
            match = _VYOS_SUBINTERFACE.fullmatch(data["interface"])
            _require(match and int(match[2]) == vlan)
        else:
            _require(ethernet.fullmatch(physical))
            # The subinterface number is local. Encapsulation selects the on-wire VID.
            _require(re.fullmatch("[1-9][0-9]{0,4}", unit) and int(unit) <= 65535)
            if data["platform"] == "nxos":
                # Nexus 9000 NX-OS 10.7(x) routed physical subinterfaces.
                _require(int(unit) <= 4094 and 2 <= vlan <= 4093)
    elif data["platform"] == "vyos":
        _require(_VYOS_ETHERNET.fullmatch(data["interface"]))
    else:
        _require(physical == data["interface"] and ethernet.fullmatch(physical))
    link = IPv4Interface(data["address"])
    _require(str(link) == data["address"] and link.network.prefixlen in (30, 31))
    _require(
        link.network.prefixlen == 31
        or link.ip not in (link.network.network_address, link.network.broadcast_address)
    )

    def prefixes(values):
        _require(isinstance(values, list) and values)
        networks = frozenset(IPv4Network(x) for x in values)
        _require(len(networks) == len(values) and {str(n) for n in networks} == set(values))
        if data["platform"] == "eos":
            # No other multiaccess link should receive RIP on this profile.
            _require(all(n.prefixlen == 32 for n in networks))
        else:
            _require(all(8 <= n.prefixlen <= 31 for n in networks))
        return networks

    exports = prefixes(data["export"])
    local_only = frozenset()
    if "local_only" in data:
        _require(data["platform"] in {"eos", "sonic"})
        local_only = prefixes(data["local_only"])
        _require(local_only.isdisjoint(exports))
    return _Partner(data["platform"], data["interface"], link, exports, vlan, vrf, local_only)


def _agreement(text):
    data = decode_json(text)
    _require(isinstance(data, dict) and data.keys() == {"left", "right"})
    a, b = _partner(data["left"]), _partner(data["right"])
    _require(a.address.network == b.address.network and a.address.ip != b.address.ip)
    _require(a.vlan == b.vlan)
    # Include excluded ranges so an overlap cannot be hidden by a broad summary.
    networks = sorted([*_UNSUITABLE, a.address.network, *a.connected, *b.connected])
    _require(all(not x.overlaps(y) for x, y in zip(networks, networks[1:])))
    return a, b


def _interface_addresses(device, partner, issues):
    if partner.platform == "eos":
        return _eos_addresses(device, partner, issues)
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
    ethernet = _physical_pattern(partner.platform)
    for port in device["interfaces"]["interface"]:
        name, cfg = port["name"], port["config"]
        _require(name not in ports and (name == partner.interface or ethernet.fullmatch(name)))
        ports.add(name)
        if cfg.get("enabled") is not True:
            issues.add("interface-not-explicitly-enabled")
        allowed = {"name", "description", "enabled"}
        if (
            partner.platform in CLASSIC
            and name == partner.interface
            and cfg.get("ios-ip-split-horizon") is True
        ):
            allowed.add("ios-ip-split-horizon")
        if partner.platform == "nxos" and not (name == partner.interface and parent):
            # no switchport belongs on the physical parent and the LANs.
            allowed.add("routed")
            _require(cfg.get("routed") is True)
        if name == parent:
            _require(cfg.keys() <= allowed)
            continue
        allowed.add("address")
        # SONiC uses the VLAN_SUB_INTERFACE key as its tag. _partner checks its suffix.
        if name == partner.interface and partner.vlan is not None and partner.platform != "sonic":
            allowed.add("dot1q")
            if cfg.get("dot1q") != {"outer-id": partner.vlan}:
                issues.add("handoff-vlan-mismatch")
        _require(cfg.keys() <= allowed)
        addresses = cfg["address"]
        if name == partner.interface:
            (address,) = addresses
            handoff = IPv4Interface(address)
            continue
        # The SONiC lab has two connected subnets on the same passive LAN.
        # A second address must be part of the explicit agreement.
        _require(
            len(addresses) == 1
            or (partner.platform == "sonic" and partner.local_only and addresses)
        )
        for address in addresses:
            ip = IPv4Interface(address)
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
    if local != partner.connected:
        issues.add("connected-export-mismatch")
    return local


def _eos_addresses(device, partner, issues):
    """Only the handoff can exchange updates. All EOS exports are local hosts."""
    local = set()
    handoff = None
    parent = partner.interface.split(".")[0] if partner.vlan is not None else None
    seen = set()
    for port in device["interfaces"]["interface"]:
        name, cfg = port["name"], port["config"]
        _require(name not in seen)
        seen.add(name)
        allowed = {"name", "description", "enabled"}
        if cfg.get("enabled") is not True:
            issues.add("interface-not-explicitly-enabled")
        if name == parent or (name == partner.interface and parent is None):
            allowed.add("routed")
            _require(cfg.get("routed") is True)
        if name == parent:
            _require(cfg.keys() <= allowed)
            continue
        allowed.update({"address", "vrf"})
        if cfg.get("vrf") != partner.vrf:
            issues.add(
                "handoff-vrf-mismatch" if name == partner.interface else "export-vrf-mismatch"
            )
        (address,) = cfg["address"]
        ip = IPv4Interface(address)
        if name == partner.interface:
            handoff = ip
            if parent:
                allowed.add("dot1q")
                if cfg.get("dot1q") != {"outer-id": partner.vlan}:
                    issues.add("handoff-vlan-mismatch")
        else:
            _require(_EOS_LOOPBACK.fullmatch(name) and ip.network.prefixlen == 32)
            _require(ip.network not in local)
            local.add(ip.network)
        _require(cfg.keys() <= allowed)
    if parent and parent not in seen:
        issues.add("handoff-parent-missing")
    if handoff != partner.address:
        issues.add("handoff-address-or-port-mismatch")
    if local != partner.connected:
        issues.add("connected-export-mismatch")
    return local


def _eos_exchange(device, process, partner, peer, issues):
    """Require exactly two process-level maps, each with one exact permit clause."""
    _require(
        process.keys()
        == {
            "id",
            "family",
            "vrf",
            "syntax",
            "enabled",
            "rip-network",
            "update-interval",
            "expiration-time",
            "deletion-time",
            "distribute-route-map-in",
            "distribute-route-map-out",
        }
    )
    _require((process["id"], process["family"], process["syntax"]) == ("default", "ipv4", "eos"))
    if process["vrf"] != (partner.vrf or "default"):
        issues.add("rip-vrf-mismatch")
    _require(process["enabled"] is True)
    expected = {str(p) for p in partner.connected | {partner.address.network}}
    networks = process["rip-network"]
    if len(networks) != len(expected) or {n["address"] for n in networks} != expected:
        issues.add("rip-network-selection-mismatch")
    policy = device["routing-policy"]
    _require(policy.keys() == {"prefix-list", "route-map"})
    maps = {m["name"]: m for m in policy["route-map"]}
    lists = {p["name"]: p for p in policy["prefix-list"]}
    for objects, key in ((maps, "route-map"), (lists, "prefix-list")):
        _require(len(policy[key]) == len({n.casefold() for n in objects}) == 2)
    used_maps = set()
    used_lists = set()
    for direction, prefixes in (("in", peer.exports), ("out", partner.exports)):
        name = process["distribute-route-map-" + direction]
        used_maps.add(name)
        route_map = maps[name]
        _require(route_map.keys() == {"name", "statement"})
        (clause,) = route_map["statement"]
        _require(
            clause.keys() == {"sequence", "action", "match-ipv4-prefix-list"}
            and clause["action"] == "permit"
        )
        ref = clause["match-ipv4-prefix-list"]
        used_lists.add(ref)
        prefix_list = lists[ref]
        _require(
            prefix_list.keys() == {"name", "family", "rule"} and prefix_list["family"] == "ipv4"
        )
        rules = prefix_list["rule"]
        if (
            len(rules) != len(prefixes)
            or any(
                r.keys() != {"sequence", "action", "prefix"} or r["action"] != "permit"
                for r in rules
            )
            or {r["prefix"] for r in rules} != {str(n) for n in prefixes}
        ):
            issues.add("import-policy-mismatch" if direction == "in" else "export-policy-mismatch")
    _require(used_lists == set(lists) and used_maps == set(maps))
    return _Timers(process["update-interval"], process["expiration-time"])


def _nxos_exchange(device, process, partner, peer):
    """Require a closed NX-OS RIP instance with exact Ethernet filter direction."""
    _require(
        process.keys() == {"id", "family", "vrf", "syntax", "rip-interface"}
        and process["id"] != "default"
        and process["family"] == "ipv4"
        and process["vrf"] == "default"
        and process["syntax"] == "nxos"
    )
    # The unnumbered physical parent must have no RIP configuration.
    ports = _local_ports(device, partner) | {partner.interface}
    links = {row["name"]: row for row in process["rip-interface"]}
    _require(len(links) == len(process["rip-interface"]) and set(links) == ports)
    _require(partner.interface in links)

    active = links[partner.interface]
    active_fields = {"name", "enabled", "route-filter-in", "route-filter-out"}
    if active.get("poison-reverse") is False:
        active_fields.add("poison-reverse")
    _require(active.keys() == active_fields)
    _require(active["enabled"] is True)

    filter_names = {}
    for direction in ("in", "out"):
        binding = active["route-filter-" + direction]
        _require(
            isinstance(binding, dict)
            and binding.keys() == {"prefix-list"}
            and isinstance(binding["prefix-list"], str)
        )
        filter_names[direction] = binding["prefix-list"]

    local_links = {name: link for name, link in links.items() if name != partner.interface}
    _require(local_links)
    local_filter_names = set()
    for link in local_links.values():
        _require(link.keys() == {"name", "enabled", "passive", "route-filter-in"})
        _require(link["enabled"] is True and link["passive"] is True)
        binding = link["route-filter-in"]
        _require(
            isinstance(binding, dict)
            and binding.keys() == {"prefix-list"}
            and isinstance(binding["prefix-list"], str)
        )
        local_filter_names.add(binding["prefix-list"])

    all_names = [*filter_names.values(), *local_filter_names]
    _require(len(all_names) == len({name.casefold() for name in all_names}))
    policy = device["routing-policy"]
    _require(policy.keys() == {"prefix-list"})
    rows = policy["prefix-list"]
    prefix_lists = {}
    for row in rows:
        name = row["name"].casefold()
        _require(name not in prefix_lists)
        prefix_lists[name] = row
    _require(set(prefix_lists) == {name.casefold() for name in all_names})

    expected_by_direction = {"in": peer.exports, "out": partner.exports}
    for direction, expected in expected_by_direction.items():
        row = prefix_lists[filter_names[direction].casefold()]
        actual = {entry["prefix"] for entry in row["rule"]}
        _require(
            row["family"] == "ipv4"
            and len(row["rule"]) == len(actual) == len(expected)
            and actual == {str(prefix) for prefix in expected}
            and all(
                entry.keys() == {"sequence", "action", "prefix"} and entry["action"] == "permit"
                for entry in row["rule"]
            )
        )

    for link in local_links.values():
        row = prefix_lists[link["route-filter-in"]["prefix-list"].casefold()]
        _require(
            row["family"] == "ipv4"
            and len(row["rule"]) == 1
            and row["rule"][0].keys() == {"sequence", "action", "prefix", "le"}
            and row["rule"][0]["action"] == "deny"
            and row["rule"][0]["prefix"] == "0.0.0.0/0"
            and row["rule"][0]["le"] == 32
        )


def _local_ports(device, partner):
    ports = {row["name"] for row in device["interfaces"]["interface"]}
    ports.discard(partner.interface)
    if partner.vlan is not None:
        ports.discard(partner.interface.split(".")[0])
    return ports


def _deny_all(rule):
    return (
        rule.keys() == {"sequence", "action", "prefix", "le"}
        and rule["action"] == "deny"
        and rule["prefix"] == "0.0.0.0/0"
        and rule["le"] == 32
    )


def _filters(policy, link, local_links, ports, partner, peer, issues):
    _require(policy.keys() == {"prefix-list"})
    filters = {p["name"]: p for p in policy["prefix-list"]}
    _require(len(filters) == len(policy["prefix-list"]))
    handoff = {link["distribute-list-in"], link["distribute-list-out"]}
    _require(len(handoff) == 2 and handoff <= set(filters))
    # Passive RIP can still listen. Every numbered local port needs an
    # explicit deny-all import list distinct from both handoff policies.
    _require(local_links.keys() <= ports)
    if local_links.keys() != ports:
        issues.add("passive-port-filter-missing")
    block_names = set()
    for local in local_links.values():
        _require(local.keys() == {"name", "distribute-list-in"})
        name = local["distribute-list-in"]
        block_names.add(name)
        row = filters[name]
        if (
            name in handoff
            or row["family"] != "ipv4"
            or len(row["rule"]) != 1
            or not _deny_all(row["rule"][0])
        ):
            issues.add("passive-port-policy-mismatch")
    _require(set(filters) == handoff | block_names)
    for direction, expected in (("in", peer.exports), ("out", partner.exports)):
        name = link["distribute-list-" + direction]
        row = filters[name]
        _require(row["family"] == "ipv4")
        rules = row["rule"]
        actual = {rule["prefix"] for rule in rules}
        if partner.platform == "vyos" or (
            partner.platform == "sonic" and rules and _deny_all(rules[-1])
        ):
            ordered = sorted(rules, key=lambda rule: rule["sequence"])
            permits = ordered[:-1]
            terminal = ordered[-1] if ordered else {}
            matches = (
                rules == ordered
                and all(rule.keys() == {"sequence", "action", "prefix"} for rule in permits)
                and all(rule["action"] == "permit" for rule in permits)
                and {rule["prefix"] for rule in permits} == {str(prefix) for prefix in expected}
                and len(permits) == len(expected)
                and _deny_all(terminal)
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


def _xr_exchange(device, process, partner, peer, issues):
    """Require a closed set of XR RIP attachments and exact per-direction policies."""
    _require(process.keys() == {"id", "family", "vrf", "syntax", "rip-interface"})
    _require(
        (process["id"], process["family"], process["vrf"], process["syntax"])
        == ("default", "ipv4", "default", "xr")
    )
    port_names = _local_ports(device, partner) | {partner.interface}
    links = {r["name"]: r for r in process["rip-interface"]}
    _require(len(links) == len(process["rip-interface"]) and set(links) == port_names)
    base = {"name", "enabled", "route-policy-in", "route-policy-out"}
    active = links[partner.interface]
    expected_fields = base | {"send-version", "receive-version"}
    if active.get("split-horizon") is True:
        expected_fields.add("split-horizon")
    if active.get("poison-reverse") is False:
        expected_fields.add("poison-reverse")
    _require(active.keys() == expected_fields)
    _require(active["enabled"] is True)
    if active["send-version"] != "2" or active["receive-version"] != "2":
        issues.add("rip-version-mismatch")

    policy = device["routing-policy"]
    _require(policy.keys() == {"prefix-set", "route-policy"})
    sets = {s["name"]: s["prefix-entry"] for s in policy["prefix-set"]}
    policies = {r["name"]: r for r in policy["route-policy"]}
    _require(len(sets) == len(policy["prefix-set"]) == 2)
    _require(len(policies) == len(policy["route-policy"]) == 3)
    used = set()
    for direction, expected in (("in", peer.exports), ("out", partner.exports)):
        binding = policies[active["route-policy-" + direction]]
        _require(binding.keys() == {"name", "prefix-set-ref"})
        used.add(binding["prefix-set-ref"])
        prefixes = sets[binding["prefix-set-ref"]]
        if (
            any(r.keys() != {"position", "prefix"} for r in prefixes)
            or len(prefixes) != len(expected)
            or {r["prefix"] for r in prefixes} != {str(net) for net in expected}
        ):
            issues.add("import-policy-mismatch" if direction == "in" else "export-policy-mismatch")
    _require(used == set(sets))

    # XR still receives on passive ports. Require an unconditional drop for
    # both directions on every local export port, independent of the handoff.
    for name, link in links.items():
        if name == partner.interface:
            continue
        _require(link.keys() == base | {"passive"})
        _require(link["enabled"] is True and link["passive"] is True)
        for direction in ("in", "out"):
            block = policies[link["route-policy-" + direction]]
            if block != {"name": block["name"], "drop-all": True}:
                issues.add("passive-port-policy-mismatch")


def _sonic_exchange(device, frr, partner, peer, issues):
    """Match numbered CONFIG_DB ports against a separate FRR file from the same switch."""
    config = parse_frr_rip(frr)
    _require(parse_frr_rip(render_frr_rip(config)) == config)
    (process,) = config.protocols
    _require(process.kind == "rip" and process.version == 2 and process.timers is not None)
    ports = _local_ports(device, partner)
    if any(item.mode == "disabled" for item in process.split_horizon):
        issues.add("rip-split-horizon-disabled")
    if any(
        item.mode in {"poisoned-reverse", "negated-poison-reverse"}
        for item in process.split_horizon
    ):
        issues.add("rip-poison-reverse-peer-review-required")
    if set(process.networks) != ports | {partner.interface}:
        issues.add("rip-network-selection-mismatch")
    if set(process.passive_interfaces) != ports:
        issues.add("rip-partner-interface-mismatch")
    links = {}
    for item in process.filters:
        link = links.setdefault(item.interface, {"name": item.interface})
        link["distribute-list-" + item.direction] = item.prefix_list
    handoff = links.pop(partner.interface, {})
    _require(handoff.keys() == {"name", "distribute-list-in", "distribute-list-out"})
    policy = {
        "prefix-list": [
            {
                "family": group.family,
                "name": group.name,
                "rule": [
                    {k: v for k, v in asdict(rule).items() if v is not None}
                    for rule in group.entries
                ],
            }
            for group in config.prefix_lists
        ]
    }
    _filters(policy, handoff, links, ports, partner, peer, issues)
    update, timeout, _ = process.timers
    return _Timers(update, timeout)


def _side(text, partner, peer, frr=None) -> tuple[set[str], _Timers | None]:
    issues = set()
    if partner.platform == "sonic":
        if not frr:
            return {"sonic-frr-input-required"}, None
        # Preserve the boundary between the two files. A routed subinterface must be
        # configured in its own CONFIG_DB table, never inferred from a PORT description.
        db = decode_json(text)
        _require(
            isinstance(db, dict)
            and db.keys() <= {"PORT", "INTERFACE", "VLAN_SUB_INTERFACE", "DEVICE_METADATA"}
        )
        if partner.vlan is not None:
            _require(partner.interface in db.get("VLAN_SUB_INTERFACE", {}))
        else:
            _require("VLAN_SUB_INTERFACE" not in db)
    elif frr is not None:
        return {"unexpected-frr-input"}, None
    report = check_device(partner.platform, text).candidate
    # A dangerous setting must block even when both partners' allowlists agree.
    risk = set(report.issues) & {
        "rip-split-horizon-disabled",
        "rip-poison-reverse-peer-review-required",
        "xr-rip-poison-reverse-ignored",
    }
    if risk:
        return risk, None
    if partner.platform == "iosxr":
        # Only these two generic review findings are examined by the XR
        # agreement-specific checks below. Keep every other finding blocking.
        reviewed = {
            "xr-rip-import-and-export-policy-review-required",
            "xr-rip-passive-receive-review-required",
        }
        if not report.round_trip or report.unresolved or set(report.issues) != reviewed:
            return {"device-check-failed"}, None
    elif partner.platform == "nxos":
        # Preserve check_device's general NX-OS filter review issue. It is only
        # reviewed here after exact process, attachment, and filter checks pass.
        if (
            not report.round_trip
            or report.unresolved
            or set(report.issues) != {"nxos-rip-route-filter-review-required"}
        ):
            return {"device-check-failed"}, None
    elif partner.platform == "eos":
        # This command compares intended settings only. A named VRF also needs
        # a separate live connected-route check. Never waive interface filter drift.
        reviewed = {"eos-rip-filter-precedence-and-match-review-required"}
        if partner.vrf:
            reviewed.add("eos-rip-vrf-route-readiness-review-required")
        if not report.round_trip or report.unresolved or set(report.issues) != reviewed:
            return {"device-check-failed"}, None
    elif not report.passed:
        return {"device-check-failed"}, None
    device = parse(partner.platform, text)[ROOT]
    sections = {"interfaces", "rip", "routing-policy", "system"}
    if partner.platform == "sonic":
        sections = {"interfaces", "system", "sonic-services"}
        metadata = device.get("sonic-services", {})
        _require(metadata.keys() <= {"docker-routing-config-mode", "frr-mgmt-framework-config"})
        # This profile takes an independently supplied RIP file. A generated
        # running configuration is insufficient evidence of startup intent.
        if metadata.get("docker-routing-config-mode") in {"separated", "unified"}:
            issues.add("sonic-frr-generated-from-config-db")
    if partner.vrf:
        sections.add("network-instances")
        expected = {"name": partner.vrf, "config": {"name": partner.vrf, "ipv4-routing": True}}
        if device.get("network-instances") != {"network-instance": [expected]}:
            issues.add("vrf-routing-mismatch")
    _require(device.keys() <= sections)
    _require(device.get("system", {}).keys() <= {"config"})
    system_config = device.get("system", {}).get("config", {})
    if partner.platform == "nxos":
        _require(system_config.keys() <= {"hostname", "nxos-feature"})
        _require(system_config.get("nxos-feature") == ["rip"])
    elif partner.platform == "eos":
        _require(
            system_config.keys() <= {"hostname", "ipv4-routing"}
            and system_config.get("ipv4-routing", partner.vrf is not None) is True
        )
    else:
        _require(system_config.keys() <= {"hostname"})
    local_networks = _interface_addresses(device, partner, issues)
    if partner.platform == "sonic":
        return issues, _sonic_exchange(device, frr, partner, peer, issues)
    (process,) = device["rip"]["rip-process"]
    if partner.platform == "eos":
        return issues, _eos_exchange(device, process, partner, peer, issues)
    if partner.platform == "nxos":
        _nxos_exchange(device, process, partner, peer)
        return issues, _CISCO_DEFAULTS
    if partner.platform == "iosxr":
        _xr_exchange(device, process, partner, peer, issues)
        return issues, _CISCO_DEFAULTS
    timers = _CISCO_DEFAULTS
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
        routes = sorted([*_UNSUITABLE, partner.address.network, *peer.connected, *local_networks])
        if any(a.overlaps(b) for a, b in zip(routes, routes[1:])):
            issues.add("connected-network-overlap")
        _require(process["syntax"] == "set" and process["id"] == "default")
        for key, low in (("update", 5), ("timeout", 5), ("garbage-collection", 5)):
            _require(type(process[key]) is int and low <= process[key] <= 2147483647)
        timers = _Timers(process["update"], process["timeout"])
    else:
        _require(process.keys() == _PROCESS and process["syntax"] == "classic")
    _require(process["family"] == "ipv4" and process["vrf"] == "default")
    links = {r["name"]: r for r in process["rip-interface"]}
    _require(len(links) == len(process["rip-interface"]))
    link = links.pop(partner.interface)
    _require(link.keys() == _LINK)
    ports = _local_ports(device, partner)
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
        if set(passive) != ports:
            issues.add("rip-partner-interface-mismatch")
    elif passive != {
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
    _filters(device["routing-policy"], link, links, ports, partner, peer, issues)
    return issues, timers


def _timer_issues(left: _Timers, right: _Timers) -> list[str]:
    issues = []
    if left != right:
        issues.append("rip-peer-timer-mismatch")
    # The receiver must tolerate its peer's update interval in each direction.
    if left.timeout < 3 * right.update:
        issues.append("left-rip-timeout-too-short")
    if right.timeout < 3 * left.update:
        issues.append("right-rip-timeout-too-short")
    return issues


def check_extranet(
    agreement: str,
    left: str,
    right: str,
    *,
    left_frr: str | None = None,
    right_frr: str | None = None,
) -> AgreementCheck:
    """Check both fragments and peer timing. Return only issue codes, never input values."""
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
    timers = {}
    for label, text, local, peer, frr in (
        ("left", left, a, b, left_frr),
        ("right", right, b, a, right_frr),
    ):
        try:
            problems, timing = _side(text, local, peer, frr)
            if timing is not None:
                timers[label] = timing
        except errors:
            problems = {"outside-exchange-profile"}
        issues.extend(label + "-" + code for code in sorted(problems))
    if len(timers) == 2:
        issues.extend(_timer_issues(timers["left"], timers["right"]))
    return AgreementCheck(not issues, tuple(issues))
