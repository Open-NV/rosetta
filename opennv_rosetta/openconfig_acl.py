"""Ordered IP filters with explicit terminal decisions and Ethernet bindings."""

import re
from ipaddress import IPv4Address, ip_network

from . import acl, openconfig_icmp
from . import openconfig_packet_filters as filters
from .model import ConfigError

ROOT = "openconfig-acl:acl"
TYPES = {"ipv4": "openconfig-acl:ACL_IPV4", "ipv6": "openconfig-acl:ACL_IPV6"}
ACTIONS = {"permit": "openconfig-acl:ACCEPT", "deny": "openconfig-acl:DROP"}
DIRECTIONS = {"in": "ingress", "out": "egress"}
ANY = {"ipv4": "0.0.0.0/0", "ipv6": "::/0"}
PROTOCOLS = {"tcp": 6, "udp": 17}
_BASE_KEYS = {"position", "sequence", "action", "protocol", "source", "destination"}
_PORTS = ("source-port", "destination-port")


def require(ok):
    if not ok:
        raise ConfigError("Outside the portable IP access-list subset")


def _any_protocol(family, platform):
    if family == "ipv6":
        return "ipv6"
    return "ipv4" if platform == "iosxr" else "ip"


def _prefix(address, family):
    if "any" in address:
        return ANY[family]
    if "wildcard" in address:
        # An ACL wildcard has one bits for the ignored bits, including all ones.
        wildcard = int(IPv4Address(address["wildcard"]))
        require(wildcard & (wildcard + 1) == 0)
        value = f"{address['address']}/{32 - wildcard.bit_length()}"
    else:
        value = address.get("prefix", address.get("host"))
    try:
        network = ip_network(value, strict=True)
    except ValueError:
        raise ConfigError("An ACL address is not an aligned prefix") from None
    require(family == f"ipv{network.version}")
    return str(network)


def _address(value, family, platform):
    try:
        network = ip_network(value, strict=True)
    except ValueError:
        raise ConfigError("Invalid OpenConfig ACL prefix") from None
    require(family == f"ipv{network.version}")
    if network.prefixlen == 0:
        return {"any": True}
    if network.num_addresses == 1 and platform not in {"vyos", "sonic"}:
        return {"host": str(network.network_address)}
    if platform in acl.IOS and family == "ipv4":
        return {"address": str(network.network_address), "wildcard": str(network.hostmask)}
    return {"prefix": str(network)}


def _port(match):
    require(match["operator"] in ("eq", "range") and match["first"] > 0)
    if match["operator"] == "range":
        return f"{match['first']}..{match['last']}"
    return match["first"]


def _read_port(value):
    if type(value) is int and 1 <= value <= 65535:
        return {"operator": "eq", "first": value}
    require(isinstance(value, str) and re.fullmatch(r"[1-9]\d{0,4}\.\.[1-9]\d{0,4}", value))
    first, last = map(int, value.split(".."))
    require(first <= last <= 65535)
    return {"operator": "range", "first": first, "last": last}


def _entry(entry, family, platform):
    icmp = family == "ipv6" and entry.get("protocol") in ("icmp", "icmpv6")
    extras = ("icmp-type", "icmp-type-number", "icmp-code") if icmp else _PORTS
    require(_BASE_KEYS <= entry.keys() <= _BASE_KEYS.union(extras))
    number = entry["sequence"]
    require(type(number) is int and 1 <= number <= 65535)
    protocol = entry["protocol"]
    header = {key + "-address": _prefix(entry[key], family) for key in ("source", "destination")}
    if icmp:
        header["protocol"] = 58
    elif protocol != _any_protocol(family, platform):
        require(protocol in PROTOCOLS)
        header["protocol"] = PROTOCOLS[protocol]
    result = {
        "sequence-id": number,
        "config": {"sequence-id": number},
        family: {"config": header},
        "actions": {"config": {"forwarding-action": ACTIONS[entry["action"]]}},
    }
    if icmp:
        result["ipv6"]["icmpv6"] = {"config": openconfig_icmp.export(entry, platform)}
    ports = {key: _port(entry[key]) for key in _PORTS if key in entry}
    if ports:
        require(protocol in PROTOCOLS)
        result["transport"] = {"config": ports}
    return result


def _definition(group, platform):
    family = group["family"]
    name = group["name"]
    require(group["platform"] == platform and group["type"] == "extended")
    require(re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,62}", name) and "numbered" not in group)
    keys = {"name": name, "type": TYPES[family]}
    entries = [_entry(e, family, platform) for e in group["access-entry"]]
    require(entries)
    previous = 0
    for i, entry in enumerate(entries):
        require(previous < entry["sequence-id"])
        previous = entry["sequence-id"]
        catch_all = entry[family]["config"] == {
            "source-address": ANY[family],
            "destination-address": ANY[family],
        }
        # Never infer the last action from a platform's implicit ACL rules.
        require(catch_all == (i == len(entries) - 1))
    return {**keys, "config": dict(keys), "acl-entries": {"acl-entry": entries}}


def _read_definition(row, platform):
    family = {v: k for k, v in TYPES.items()}[row["type"]]
    entries = []
    for pos, entry in enumerate(row["acl-entries"]["acl-entry"], 1):
        header = entry[family]["config"]
        action = entry["actions"]["config"]["forwarding-action"]
        match = {"protocol": _any_protocol(family, platform)}
        if header.get("protocol") == 58:
            require(family == "ipv6")
            match = openconfig_icmp.native(entry[family]["icmpv6"]["config"], platform)
        elif "protocol" in header:
            match["protocol"] = {6: "tcp", 17: "udp"}[header["protocol"]]
        rule = {
            "position": pos,
            "sequence": entry["sequence-id"],
            "action": {v: k for k, v in ACTIONS.items()}[action],
            **match,
        }
        for key in ("source", "destination"):
            rule[key] = _address(header[key + "-address"], family, platform)
        for key, value in entry.get("transport", {}).get("config", {}).items():
            require(key in _PORTS and rule["protocol"] in PROTOCOLS)
            rule[key] = _read_port(value)
        entries.append(rule)
    group = {
        "family": family,
        "type": "extended",
        "name": row["name"],
        "platform": platform,
        "access-entry": entries,
    }
    require(_definition(group, group["platform"]) == row)
    return group


def _port_bindings(name, links, sets, platform, physical):
    require(physical.fullmatch(name) and links)
    row = {"id": name, "config": {"id": name}, "interface-ref": {"config": {"interface": name}}}
    seen = set()
    for item in links:
        require(item.keys() == {"platform", "name", "family", "direction"})
        family, direction = item["family"], item["direction"]
        require(item["platform"] == platform and (family, item["name"]) in sets)
        require((family, direction) not in seen)
        seen.add((family, direction))
        key = DIRECTIONS[direction] + "-acl-set"
        keys = {"set-name": item["name"], "type": TYPES[family]}
        row.setdefault(key + "s", {key: []})[key].append({**keys, "config": dict(keys)})
    return row


def take_native(device, platform, physical):
    """Remove only modeled fields from the caller's private copy."""
    ports = device.get("interfaces", {}).get("interface", [])
    links = {
        row["name"]: row["config"].pop("access-group")
        for row in ports
        if "access-group" in row["config"]
    }
    if not ({"access-lists", "packet-filters"} & device.keys() or links):
        return None
    if "packet-filters" in device:
        require(not links and "access-lists" not in device and platform in {"vyos", "sonic"})
        groups, links = filters.unpack(device.pop("packet-filters"), platform)
        require(links.keys() <= {item["name"] for item in ports})
    else:
        require(platform in acl.PROFILES and "access-lists" in device)
        native = device.pop("access-lists")
        require(native.keys() == {"cli-acl"})
        groups = native["cli-acl"]
    require(groups)
    sets = {(group["family"], group["name"]) for group in groups}
    require(len(sets) == len(groups))
    result = {"acl-sets": {"acl-set": [_definition(group, platform) for group in groups]}}
    if links:
        result["interfaces"] = {
            "interface": [
                _port_bindings(name, rows, sets, platform, physical) for name, rows in links.items()
            ]
        }
    return result


def read(data, device, platform, physical):
    """Create target-native entries. Names still refer to the source ports here."""
    require(platform in acl.PROFILES | {"sonic", "vyos"})
    groups = [_read_definition(row, platform) for row in data["acl-sets"]["acl-set"]]
    require(groups)
    sets = {(group["family"], group["name"]) for group in groups}
    ports = {
        row["name"]: row["config"] for row in device.get("interfaces", {}).get("interface", [])
    }
    links = {}
    for row in data.get("interfaces", {}).get("interface", []):
        name = row["id"]
        require(name in ports and name not in links)
        bindings = []
        for direction, label in DIRECTIONS.items():
            key = label + "-acl-set"
            for entry in row.get(key + "s", {}).get(key, []):
                family = {v: k for k, v in TYPES.items()}[entry["type"]]
                bindings.append(
                    {
                        "family": family,
                        "name": entry["set-name"],
                        "direction": direction,
                        "platform": platform,
                    }
                )
        require(_port_bindings(name, bindings, sets, platform, physical) == row)
        links[name] = bindings
    if platform in {"vyos", "sonic"}:
        device["packet-filters"] = filters.pack(groups, links, platform)
    else:
        device["access-lists"] = {"cli-acl": groups}
        for name, rows in links.items():
            ports[name]["access-group"] = rows


def bind_sonic(device, mapping):
    """SONiC attachments are on the table, outside the renamed interface."""
    for table in device["packet-filters"]["access-list"]:
        table["ports"] = [mapping.get(port, port) for port in table["ports"]]
        require(all(re.fullmatch(r"Ethernet[0-9]+", port) for port in table["ports"]))
