"""Evaluate explicit TCP/UDP and ICMPv6 examples against portable IP ACLs."""

from ipaddress import ip_address, ip_network

from .model import ConfigError
from .native import decode_json
from .openconfig_acl import ACTIONS, PROTOCOLS, ROOT, TYPES
from .openconfig_icmp import numbers as icmpv6_numbers
from .parsers import parse

BASE_FIELDS = {
    "acl",
    "direction",
    "protocol",
    "expected",
    "source",
    "destination",
}
PORT_FIELDS = {
    "source-port",
    "destination-port",
}
ICMPV6_FIELDS = {"icmp-type", "icmp-code"}
DECISIONS = {value: key for key, value in ACTIONS.items()}


def _require(ok):
    if not ok:
        raise ConfigError("Invalid ACL flow, rule set or interface binding")


def _addresses(row):
    _require(isinstance(row, dict) and BASE_FIELDS <= row.keys())
    _require(all(isinstance(row[key], str) for key in BASE_FIELDS))
    _require(row["direction"] in ("ingress", "egress"))
    _require(
        isinstance(row["expected"], str)
        and row["expected"] in ACTIONS
        and isinstance(row["protocol"], str)
        and row["protocol"] in {*PROTOCOLS, "icmpv6"}
    )
    if row["protocol"] == "icmpv6":
        _require(row.keys() == BASE_FIELDS | ICMPV6_FIELDS)
        for key in ICMPV6_FIELDS:
            _require(type(row[key]) is int and 0 <= row[key] <= 255)
    else:
        _require(row.keys() == BASE_FIELDS | PORT_FIELDS)
        for key in PORT_FIELDS:
            _require(type(row[key]) is int and 1 <= row[key] <= 65535)
    _require("%" not in row["source"] and "%" not in row["destination"])
    try:
        src, dst = ip_address(row["source"]), ip_address(row["destination"])
    except ValueError:
        raise ConfigError("Expected two IP addresses") from None
    _require(src.version == dst.version)
    _require(row["protocol"] != "icmpv6" or src.version == 6)
    return src, dst


def _port_matches(value, port):
    if isinstance(value, int):
        return value == port
    low, high = map(int, value.split(".."))
    return low <= port <= high


def _decision(entries, family, src, dst, flow):
    protocol = 58 if flow["protocol"] == "icmpv6" else PROTOCOLS[flow["protocol"]]
    for entry in entries:
        header = entry[family]["config"]
        if "protocol" in header and header["protocol"] != protocol:
            continue
        if src not in ip_network(header["source-address"]):
            continue
        if dst not in ip_network(header["destination-address"]):
            continue
        if flow["protocol"] == "icmpv6":
            icmpv6 = entry.get("ipv6", {}).get("icmpv6", {}).get("config")
            if icmpv6 is not None:
                type_number, code_number = icmpv6_numbers(icmpv6)
                if type_number != flow["icmp-type"] or (
                    code_number is not None and code_number != flow["icmp-code"]
                ):
                    continue
        else:
            transport = entry.get("transport", {}).get("config", {})
            if not all(_port_matches(value, flow[key]) for key, value in transport.items()):
                continue
        action = entry["actions"]["config"]["forwarding-action"]
        return DECISIONS[action], entry["sequence-id"]
    raise ConfigError("Missing terminal ACL rule")


def check_acl_flows(platform, configuration, flows, interface=None):
    """Return first-match predictions, without echoing addresses or claiming forwarding."""
    from .openconfig import to_openconfig

    _require(isinstance(configuration, str) and isinstance(flows, str))
    cases = decode_json(flows)
    _require(isinstance(cases, list) and cases)
    data = to_openconfig(parse(platform, configuration), platform=platform)
    _require(ROOT in data)
    policy = data[ROOT]
    definitions = {
        (row["name"], row["type"]): row["acl-entries"]["acl-entry"]
        for row in policy["acl-sets"]["acl-set"]
    }
    bindings = set()
    if interface is not None:
        _require(isinstance(interface, str) and interface)
        for port in policy.get("interfaces", {}).get("interface", []):
            if port["id"] == interface:
                for direction in ("ingress", "egress"):
                    key = direction + "-acl-set"
                    for item in port.get(key + "s", {}).get(key, []):
                        bindings.add((direction, item["set-name"], item["type"]))
    results = []
    for index, flow in enumerate(cases, 1):
        src, dst = _addresses(flow)
        family = f"ipv{src.version}"
        key = flow["acl"], TYPES[family]
        _require(key in definitions)
        if interface is not None:
            _require((flow["direction"], *key) in bindings)
        actual, sequence = _decision(definitions[key], family, src, dst, flow)
        results.append(
            {
                "row": index,
                "expected": flow["expected"],
                "actual": actual,
                "sequence": sequence,
                "matched": actual == flow["expected"],
            }
        )
    return {
        "passed_known_checks": all(row["matched"] for row in results),
        "binding_checked": interface is not None,
        "forwarding_verified": False,
        "results": results,
    }
