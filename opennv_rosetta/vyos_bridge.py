"""VyOS Ethernet bridge membership, port policy and VLAN-aware forwarding."""

from __future__ import annotations

import re

from .model import ConfigError, ip

NAME = re.compile(r"br(?:0|[1-9][0-9]{0,4})")
PORT = re.compile(r"(?:eth|bond)(?:0|[1-9][0-9]{0,4})(?:\.([1-9][0-9]{0,3}))?")
FLAGS = ("enable-vlan", "stp")
ARP_FLAGS = (
    "enable-arp-accept",
    "enable-arp-announce",
    "enable-arp-ignore",
    "enable-proxy-arp",
    "proxy-arp-pvlan",
)
FAMILIES = {"ip": "ipv4-source-validation", "ipv6": "ipv6-source-validation"}
TIMERS = ("priority", "hello-time", "forwarding-delay", "max-age")
PORT_FLAGS = ("isolated", "bpdu-guard", "root-guard", "disable-learning")
PORT_INTS = ("native-vlan", "cost", "priority")


def require(ok):
    if not ok:
        raise ConfigError("Invalid or conflicting VyOS bridge configuration")


def number(value):
    require(re.fullmatch(r"0|[1-9][0-9]{0,4}", value))
    return int(value)


def aging_time(value):
    require(isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]{0,6}", value))
    parsed = int(value)
    require(parsed == 0 or 10 <= parsed <= 1_000_000)
    return parsed


def add(obj, key, value):
    require(key not in obj)
    obj[key] = value


def inventory(statements):
    """Retain the existing model for standalone IGMP snooping fragments."""
    pure, extended = set(), set()
    for row in statements:
        words = row.fields
        if words[:3] != ("set", "interfaces", "bridge") or len(words) < 4:
            continue
        name, tail = words[3], words[4:]
        if tail == ("igmp", "snooping"):
            pure.add(name)
        elif not (len(tail) == 3 and tail[:2] == ("member", "interface")):
            extended.add(name)
    return pure - extended


def _ip_setting(row, tail):
    match tail:
        case ["ip", flag] if flag in ARP_FLAGS:
            add(row, flag, True)
        case [family, "source-validation", mode] if family in FAMILIES:
            require(mode in ("strict", "loose", "disable"))
            add(row, FAMILIES[family], "disabled" if mode == "disable" else mode)
        case _:
            return False
    return True


def _ip_lines(base, row):
    for flag in ARP_FLAGS:
        if row.get(flag):
            yield f"{base} ip {flag}"
    for family, field in FAMILIES.items():
        if field in row:
            mode = "disable" if row[field] == "disabled" else row[field]
            yield f"{base} {family} source-validation {mode}"


def consume(cfg, tail):
    require(NAME.fullmatch(cfg["name"]))
    bridge = cfg.setdefault("vyos-bridge", {})
    match tail:
        case ["aging", value]:
            add(bridge, "aging", aging_time(value))
        case [flag] if flag in FLAGS:
            add(bridge, flag, True)
        case [field, value] if field in TIMERS:
            add(bridge, field, number(value))
        case ["protocol", value]:
            add(bridge, "protocol", value)
        case ["igmp", ("snooping" | "querier") as key]:
            add(bridge, "igmp-" + key, True)
        case ["ip" | "ipv6", *_]:
            return _ip_setting(bridge, tail)
        case ["vif", vlan, *settings]:
            vid = number(vlan)
            vifs = bridge.setdefault("bridge-vif", [])
            row = next((v for v in vifs if v["vlan-id"] == vid), None)
            if row is None:
                row = {"vlan-id": vid}
                vifs.append(row)
            if len(settings) == 2 and settings[0] == "address":
                address = settings[1]
                require("/" in address)
                row.setdefault("vif-address", []).append(ip(address, "interface"))
            else:
                require(_ip_setting(row, settings))
        case ["member", "interface", name, *params]:
            ports = bridge.setdefault("bridge-member", [])
            port = next((member for member in ports if member["interface"] == name), None)
            if port is None:
                port = {"interface": name}
                ports.append(port)
            match params:
                case []:
                    add(port, "explicit-member", True)
                case [flag] if flag in PORT_FLAGS:
                    add(port, flag, True)
                case [field, value] if field in PORT_INTS:
                    add(port, field, number(value))
                case ["allowed-vlan", value]:
                    port.setdefault("allowed-vlan", []).append(value)
                case _:
                    require(False)
        case _:
            return False
    return True


def check_ranges(ranges):
    intervals = []
    for token in ranges:
        require(re.fullmatch(r"[1-9][0-9]{0,3}(?:-[1-9][0-9]{0,3})?", token))
        lo, sep, hi = token.partition("-")
        low, high = int(lo), int(hi or lo)
        require(high <= 4094 and (not sep or low < high))
        intervals.append((low, high))
    previous = 0
    for low, high in sorted(intervals):
        require(low > previous)
        previous = high


def validate_interfaces(rows, multicast):
    cfgs = {row["name"]: row["config"] for row in rows}
    occupied = {
        port["interface"]
        for cfg in cfgs.values()
        for port in cfg.get("vyos-bonding", {}).get("bond-member", [])
    }
    for group in multicast.get("snooping-bridge", []):
        if "vyos-bridge" in cfgs.get(group["name"], {}):
            require(False)
        occupied.update(group.get("member-interface", []))
    parents = set()
    for name, cfg in cfgs.items():
        if gateway := cfg.get("vyos-anycast"):
            require(re.fullmatch(r"peth(?:0|[1-9][0-9]{0,4})", name))
            require(
                not set(cfg)
                - {"name", "description", "mtu", "vrf", "enabled", "address", "vyos-anycast"}
            )
            require(gateway["anycast-gateway"] is True and cfg.get("address"))
            mac = gateway["mac"]
            require(int(mac[:2], 16) % 2 == 0 and mac != "00:00:00:00:00:00")
            source = gateway["source-interface"]
            require(source not in parents)
            parents.add(source)
            parent, sep, vid = source.partition(".")
            parent_cfg = cfgs.get(parent, {})
            require("vyos-bridge" in parent_cfg)
            if sep:
                require(1 <= number(vid) <= 4094 and parent_cfg["vyos-bridge"].get("enable-vlan"))
            require(not set(parent_cfg.get("address", [])).intersection(cfg["address"]))
        if "vyos-bridge" not in cfg:
            continue
        require(
            NAME.fullmatch(name)
            and not set(cfg)
            - {"name", "vyos-bridge", "description", "address", "enabled", "mtu", "vrf"}
        )
        bridge = cfg["vyos-bridge"]
        require(bridge or set(cfg) - {"name", "vyos-bridge"})
        require(all(bridge.get(k, True) is True for k in (*FLAGS, "igmp-snooping", "igmp-querier")))
        require(not set(TIMERS).intersection(bridge) or bridge.get("stp"))
        require(bridge.get("priority", 0) % 4096 == 0)
        for port in bridge.get("bridge-member", []):
            member = port["interface"]
            match = PORT.fullmatch(member)
            if re.fullmatch(r"(?:gnv|tun)(?:0|[1-9][0-9]{0,11})", member):
                require("vyos-ethernet-tunnel" in cfgs.get(member, {}))
            else:
                require(match and (match[1] is None or int(match[1]) <= 4094))
            require(
                member not in occupied and not {"address", "vrf"}.intersection(cfgs.get(member, {}))
            )
            occupied.add(member)
            require(
                len(port) > 1
                and all(port.get(k, True) is True for k in (*PORT_FLAGS, "explicit-member"))
            )
            require(
                not {"native-vlan", "allowed-vlan"}.intersection(port) or bridge.get("enable-vlan")
            )
            require(
                not {"bpdu-guard", "root-guard", "priority", "cost"}.intersection(port)
                or bridge.get("stp")
            )
            require(not (port.get("bpdu-guard") and port.get("root-guard")))
            check_ranges(port.get("allowed-vlan", []))
        for vif in bridge.get("bridge-vif", []):
            require(bridge.get("enable-vlan"))
            require(
                vif.get("vif-address") or any(k in vif for k in (*ARP_FLAGS, *FAMILIES.values()))
            )
            for address in vif.get("vif-address", []):
                require("/" in address and ip(address, "interface") == address)


def render(base, bridge):
    output = []
    if "aging" in bridge:
        output.append(f"{base} aging {bridge['aging']}")
    for field in (*FLAGS, *TIMERS, "protocol"):
        if field in bridge:
            output.append(f"{base} {field}" + ("" if field in FLAGS else f" {bridge[field]}"))
    for field in ("snooping", "querier"):
        if bridge.get("igmp-" + field):
            output.append(f"{base} igmp {field}")
    output.extend(_ip_lines(base, bridge))
    for port in bridge.get("bridge-member", []):
        prefix = f"{base} member interface {port['interface']}"
        if port.get("explicit-member"):
            output.append(prefix)
        for field in (*PORT_FLAGS, *PORT_INTS):
            if field in port:
                output.append(
                    f"{prefix} {field}" + ("" if field in PORT_FLAGS else f" {port[field]}")
                )
        output.extend(f"{prefix} allowed-vlan {value}" for value in port.get("allowed-vlan", []))
    for vif in bridge.get("bridge-vif", []):
        prefix = f"{base} vif {vif['vlan-id']}"
        output.extend(f"{prefix} address {value}" for value in vif.get("vif-address", []))
        output.extend(_ip_lines(prefix, vif))
    return output


def review(configs):
    """An isolated bridge member can still communicate through a local IP gateway."""
    issues = set()
    for cfg in configs:
        bridge = cfg.get("vyos-bridge")
        if not bridge:
            continue
        isolated = any(p.get("isolated") for p in bridge.get("bridge-member", []))
        for row in (bridge, *bridge.get("bridge-vif", [])):
            if any(field in row for field in FAMILIES.values()):
                issues.add("urpf-return-path-review-required")
            if row.get("proxy-arp-pvlan"):
                issues.add("vyos-bridge-local-proxy-arp-review-required")
                if isolated:
                    issues.add("vyos-isolated-members-routed-path-review-required")
            if row.get("enable-proxy-arp"):
                issues.add("vyos-bridge-proxy-arp-route-review-required")
    return issues
