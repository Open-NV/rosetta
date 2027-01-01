"""Explicit expectations for the pinned Kea allocator and synthetic relay inputs."""

from ipaddress import IPv4Address
from re import fullmatch

# Expected host numbers in client order. None expects two unanswered discoveries.
# Exact allocation order is a regression check on this build, not a DHCP guarantee.
HOSTS = {
    "port-ips": [51, None],
    "port-ranges": [100],
    "option60-address": [None, 60],
    "and-ranges": [100, None, None, None],
    "circuit-range": [140, 141, None],
    "custom-port": [55, None],
    "port-disabled": [None],
    "match-disabled": [None],
    "no-gateway": [51],
    "one-range": [50],
    "alias": [100, None],
    "fallback": [100, 70],
    "fallback-reversed": [100, 70],
    "shared-pool": [100, 101],
    "independent-classes": [60, 62],
    "two-access-ports": [51, 64],
    "two-circuits": [60, 64],
    "two-vlans": [60, 51],
    "boundary-ranges": [2],
    "multi-address": [51],
    "mask-conflict": [51],
    "subnet-25": [51],
    "short-lease": [51],
    "other-router": [51],
    "dns": [55],
    "dns-inferred": [55],
    "dns-override": [55],
    "dns-invalid": [55],
    "time-server": [55],
    "custom-requested": [55, 56],
    "custom-always": [55, 56],
    "custom-uint16": [55],
    "custom-uint32": [55],
    "unsupported-domain": [55],
    "default-router-option": [55],
    "port-alias": [51, None],
}


def client(name, index, host):
    if host is None:
        return {"offer": None}
    subnet = "198.51.100." if name == "two-vlans" and index == 1 else "192.0.2."
    gateway = subnet + "1"
    options = {
        "address": subnet + str(host),
        "relay": gateway,
        "server": gateway,
        "lifetime": {"subnet-25": 240, "short-lease": 120}.get(name, 3600),
        "mask": "255.255.255.128" if name == "subnet-25" else "255.255.255.0",
    }
    if name != "no-gateway":
        router = "192.0.2.254" if name == "other-router" else gateway
        options["3"] = IPv4Address(router).packed.hex()
    if name in ("dns", "dns-inferred", "dns-override"):
        options["6"] = IPv4Address("203.0.113.53").packed.hex()
    if name == "time-server":
        options["42"] = IPv4Address("203.0.113.123").packed.hex()
    if name == "custom-always" or (name == "custom-requested" and index == 0):
        options["147"] = b"lab-value".hex()
    if name == "custom-uint16":
        options["148"] = (1000).to_bytes(2, "big").hex()
    if name == "custom-uint32":
        options["149"] = (65537).to_bytes(4, "big").hex()
    return {k: dict(options, message=m) for k, m in (("offer", 2), ("ack", 5), ("rebind", 5))}


def expected(name):
    hosts = HOSTS[name]
    clients = [client(name, i, h) for i, h in enumerate(hosts)]
    allocated = sorted([c["ack"]["address"], c["ack"]["lifetime"]] for c in clients if c["offer"])
    release = int(name == "custom-port")
    positive = len(allocated) + release
    counts = {
        "discover-received": positive + 2 * hosts.count(None),
        "offer-sent": positive,
        "ack-sent": 2 * positive,
        "release-received": release,
    }
    result = {"clients": clients, "counts": counts, "last_lifetimes": allocated}
    if release:
        result.update(after_release=client(name, 1, 55), released=True, changed_client=True)
    return result


def mismatches(report):
    if report.get("version") != "2.2.0" or set(report.get("results", {})) != set(HOSTS):
        raise ValueError("Unexpected Kea version or incomplete campaign")
    failed = []
    for name, data in report["results"].items():
        row = dict(data)
        if not fullmatch(r"[a-f0-9]{64}", str(row.pop("config_sha256", ""))):
            raise ValueError("Missing generated configuration digest")
        if row != expected(name):
            failed.append(name)
    return failed
