"""Review SONiC DHCP pools against enabled VLANs, match precedence and connected subnets."""

from collections import defaultdict
from ipaddress import IPv4Address, IPv4Interface

from . import sonic_dhcp_options
from .dhcp_intervals import has_overlap


def _union(intervals):
    """Merge adjacent or overlapping pools within one binding. Never expand a range."""
    merged = []
    for low, high in sorted(intervals):
        if merged and low <= merged[-1][1] + 1:
            merged[-1] = merged[-1][0], max(merged[-1][1], high)
        else:
            merged.append((low, high))
    return tuple(merged)


def _match_conflicts(predicates):
    # At most one condition of each kind can occur in a validated binding.
    # Different single-condition types can both apply to the same client.
    singles = {key[0][0] for key in predicates if len(key) == 1}
    return len(singles) > 1 or len(predicates) != len(set(predicates))


def _intervals(binding, ranges):
    for item in binding.get("ips", []):
        yield IPv4Address(item), IPv4Address(item)
    for name in binding.get("ranges", []):
        if name in ranges:
            addresses = ranges[name]
            yield IPv4Address(addresses[0]), IPv4Address(addresses[-1])


def _eligible(row, name, conditions, aliases, members, issues):
    if "port" in row:
        if (name, row["port"]) not in members:
            issues.add("sonic-dhcp-port-outside-serving-vlan")
            return None
        return ()
    predicate = []
    for key in row["matches"]:
        if key not in conditions:
            return None
        kind, value = conditions[key]
        if kind == "circuit_id":
            ports = aliases.get(value, [])
            if len(ports) != 1 or (name, ports[0]) not in members:
                issues.add("sonic-dhcp-circuit-outside-serving-vlan")
                return None
        predicate.append((kind, value))
    return tuple(sorted(predicate))


def _scope(row, networks, intervals, issues):
    """Group usable intervals by prefix, counting multiple addresses in one prefix once."""
    result = defaultdict(list)
    for low, high in intervals:
        matches = [net for net in networks if low in net and high in net]
        if not matches:
            issues.add("sonic-dhcp-pool-outside-interface-prefix")
            continue
        if len(matches) > 1:
            issues.add("sonic-dhcp-pool-ambiguous-prefix")
            continue
        net = matches[0]
        if str(net.netmask) != row["netmask"]:
            issues.add("sonic-dhcp-interface-netmask-mismatch")
        if low == net.network_address or high == net.broadcast_address:
            issues.add("sonic-dhcp-pool-reserved-address")
        if any(low <= ip <= high for ip in networks[net]):
            issues.add("sonic-dhcp-pool-includes-interface-address")
        result[net].append((int(low), int(high)))
    return result


def issues(device):
    """Report issue codes only. Keep deliberate disabled scopes out of live selection."""
    cfg = device["sonic-dhcp"]
    servers = {r["name"]: r for r in cfg.get("vlan-server", []) if r["state"] == "enabled"}
    if not servers:
        return set()
    members = {
        (f"Vlan{row['vlan-id']}", row["interface"])
        for row in device.get("vlans", {}).get("member", [])
    }
    aliases = defaultdict(list)
    prefixes = defaultdict(lambda: defaultdict(set))
    for interface in device.get("interfaces", {}).get("interface", []):
        name, port = interface["name"], interface["config"]
        if name.startswith(("Ethernet", "PortChannel")) and "." not in name:
            alias = port.get("alias", name) if name.startswith("Ethernet") else name
            aliases[alias].append(name)
        if name in servers:
            for addr in port.get("address", []):
                if ":" not in addr:
                    address = IPv4Interface(addr)
                    prefixes[name][address.network].add(address.ip)
    ranges = {r["name"]: r["addresses"] for r in cfg.get("range", [])}
    conditions = {r["name"]: (r["type"], r["value"]) for r in cfg.get("match-condition", [])}
    bindings = defaultdict(list)
    for kind in ("port-binding", "match-binding"):
        for binding in cfg.get(kind, []):
            bindings[binding["name"]].append(binding)

    problems = set()
    hostname = device.get("system", {}).get("config", {}).get("hostname")
    for name, server in servers.items():
        problems.update(sonic_dhcp_options.issues(cfg, server))
        networks = prefixes[name]
        if not networks:
            problems.add("sonic-dhcp-server-ipv4-interface-missing")
        predicates = []
        pools = defaultdict(list)
        for binding in bindings[name]:
            condition = _eligible(binding, name, conditions, aliases, members, problems)
            if condition is None or not networks:
                continue
            selected = _scope(server, networks, _intervals(binding, ranges), problems)
            if not selected:
                continue
            if condition:
                for field, value in condition:
                    if (
                        field == "circuit_id"
                        and hostname
                        and len(f"{hostname}:{value}".encode()) > 255
                    ):
                        problems.add("sonic-dhcp-circuit-id-payload-too-long")
                predicates.append(condition)
            for prefix, spans in selected.items():
                pools[prefix].append(_union(spans))
        if not pools:
            problems.add("sonic-dhcp-no-usable-pool")
        if server["mode"] == "MATCH":
            if len(pools) > 1:
                problems.add("sonic-dhcp-match-multiple-prefixes")
            if _match_conflicts(predicates):
                problems.add("sonic-dhcp-match-equal-priority")
        for pool_sets in pools.values():
            if server["mode"] == "MATCH":
                # Kea's generator shares an identical normalized set across classifiers.
                if has_overlap(span for group in set(pool_sets) for span in group):
                    problems.add("sonic-dhcp-match-partial-overlap")
            elif has_overlap(span for group in pool_sets for span in group):
                problems.add("sonic-dhcp-port-overlap-review-required")
    return problems
