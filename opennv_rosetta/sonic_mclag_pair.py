"""Compare two complete SONiC MCLAG candidates without exposing their values."""

from ipaddress import ip_interface

from .model import ROOT, ConfigError
from .parsers import parse
from .references import check_references
from .sonic_switching import effective_timers

REVIEWS = (
    "sonic-mclag-daemon-and-dual-active-recovery",
    "sonic-mclag-peer-link-and-client-forwarding",
    "sonic-mclag-peer-source-reachability",
    "sonic-mclag-svi-arp-and-neighbor-discovery",
)


def _side(raw, issues):
    model = parse("sonic", raw)
    device = model[ROOT]
    switching = device.get("sonic-switching", {})
    if not switching.get("mclag-domain"):
        raise ConfigError("Expected an MCLAG domain on each SONiC peer")
    if check_references(model):
        issues.add("sonic-mclag-unresolved-references")
    domain = switching["mclag-domain"][0]
    downstream = {row["interface"] for row in switching.get("mclag-member", [])}
    if not downstream:
        issues.add("sonic-mclag-client-portchannel-missing")
    members = {
        (row["vlan-id"], row["interface"], row["tagging-mode"])
        for row in device.get("vlans", {}).get("member", [])
        if row["interface"] in downstream
    }
    interfaces = {
        port["name"]: port["config"] for port in device.get("interfaces", {}).get("interface", [])
    }
    aggregates = downstream | {domain["peer-link"]}
    for name, port in interfaces.items():
        if not name.startswith("Ethernet"):
            continue
        if name == domain["peer-link"] and "aggregate-id" in port:
            issues.add("sonic-mclag-peer-link-in-aggregate")
        if name == domain["peer-link"] or port.get("aggregate-id") in aggregates:
            if "lanes" not in port:
                issues.add("sonic-mclag-port-lane-map-missing")
    unique = {}
    for row in switching.get("mclag-unique-ip", []):
        vid = row["vlan-id"]
        addresses = interfaces.get(f"Vlan{vid}", {}).get("address", [])
        if not addresses:
            issues.add("sonic-mclag-unique-ip-address-missing")
        unique[vid] = {ip_interface(value) for value in addresses}
    return domain, downstream, members, unique


def pair_issues(left, right):
    """Check a symmetric client topology with distinct, on-link peer SVI addresses."""
    issues = set()
    a, clients_a, tags_a, unique_a = _side(left, issues)
    b, clients_b, tags_b, unique_b = _side(right, issues)
    if a["domain-id"] != b["domain-id"]:
        issues.add("sonic-mclag-domain-mismatch")
    if a["source-address"] != b["peer-address"] or b["source-address"] != a["peer-address"]:
        issues.add("sonic-mclag-peer-addresses-not-reciprocal")
    if effective_timers(a) != effective_timers(b):
        issues.add("sonic-mclag-timer-mismatch")
    if clients_a != clients_b:
        issues.add("sonic-mclag-client-portchannel-mismatch")
    if tags_a != tags_b:
        issues.add("sonic-mclag-client-vlan-mismatch")
    if unique_a.keys() != unique_b.keys():
        issues.add("sonic-mclag-unique-ip-vlan-mismatch")
    for vid in unique_a.keys() & unique_b.keys():
        first, second = unique_a[vid], unique_b[vid]
        if {addr.ip for addr in first} & {addr.ip for addr in second}:
            issues.add("sonic-mclag-duplicate-svi-address")
        if {addr.network for addr in first} != {addr.network for addr in second}:
            issues.add("sonic-mclag-svi-prefix-mismatch")
    return tuple(sorted(issues))
