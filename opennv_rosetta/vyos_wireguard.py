"""VyOS WireGuard templates with external key references only."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError, ip, text_value

PROFILES = {"vyos"}
LINK = re.compile("wg[0-9]{1,13}")
ALIAS = re.compile("[A-Za-z0-9][A-Za-z0-9_-]{0,99}")
HOST = re.compile(
    r"(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
)
KEYS = {"private-key": "PRIVATE_KEY", "public-key": "PUBLIC_KEY", "preshared-key": "PRESHARED_KEY"}
INTERFACE = {
    "port": (1, 65535),
    "fwmark": (0, 4294967295),
    "max-dns-retry": (1, 15),
    "mtu": (68, 16000),
}
PEER = {"port": (1, 65535), "persistent-keepalive": (1, 65535)}


def _need(test):
    if not test:
        raise ConfigError("Invalid or unsupported VyOS WireGuard template")


def _token(value, key):
    # Key values must never be retained in the model or error message.
    _need(
        isinstance(value, str)
        and re.fullmatch(r"LAB_WG_(?:[A-Z0-9]{1,16}_){0,4}" + KEYS[key], value)
    )
    return value


def _put(row, key, value):
    _need(key not in row)
    row[key] = value


class Projection:
    def __init__(self, profile):
        _need(profile == "vyos")
        self.ports = {}
        self.peers = {}

    def consume(self, stmt):
        f = stmt.fields
        if f[:3] != ("set", "interfaces", "wireguard"):
            return False
        _need(len(f) >= 5 and LINK.fullmatch(f[3]))
        name = f[3]
        row = self.ports.setdefault(name, {"name": name})
        peer = f[4] == "peer"
        if peer:
            _need(len(f) >= 7 and ALIAS.fullmatch(f[5]))
            row = self.peers.setdefault(name, {}).setdefault(f[5], {"name": f[5]})
        key, *tail = f[6 if peer else 4 :]
        if key == "disable" or (not peer and key == "per-client-thread"):
            _need(not tail)
            _put(row, key, True)
            return True
        _need(len(tail) == 1)
        value = tail[0]
        if key in KEYS:
            _need(value.startswith("${") and value.endswith("}"))
            _put(row, key + "-reference", _token(value[2:-1], key))
        elif key in (PEER if peer else INTERFACE):
            _need(re.fullmatch("0|[1-9][0-9]{0,9}", value))
            _put(row, key, int(value))
        elif key == ("allowed-ips" if peer else "address"):
            row.setdefault(key, []).append(ip(value, "network" if peer else "interface"))
        elif (
            key == "description"
            or (peer and key in {"address", "host-name"})
            or (not peer and key == "vrf")
        ):
            _put(row, key, ip(value) if key == "address" else value)
        else:
            _need(False)
        return True

    def data(self):
        if not self.ports:
            return None
        for name, peers in self.peers.items():
            self.ports[name]["wireguard-peer"] = [peers[k] for k in sorted(peers)]
        result = {"profile": "vyos", "interface": [self.ports[n] for n in sorted(self.ports)]}
        validate(result)
        return result


def _common(row, additional, ranges):
    _need(isinstance(row, dict) and "name" in row and isinstance(row["name"], str))
    _need(row.keys() <= (additional | ranges.keys() | {"name", "disable", "description"}))
    if "description" in row:
        _need(len(text_value(row["description"])) <= 128)
    for flag in ("disable", "per-client-thread"):
        _need(flag not in row or row[flag] is True)
    for key, (low, high) in ranges.items():
        _need(key not in row or (type(row[key]) is int and low <= row[key] <= high))


def _list(row, key):
    values = row.get(key)
    _need(isinstance(values, list) and values)
    return values


def validate(data):
    _need(
        isinstance(data, dict)
        and data.keys() == {"profile", "interface"}
        and data["profile"] == "vyos"
    )
    names = set()
    for row in _list(data, "interface"):
        _common(
            row,
            {"address", "private-key-reference", "per-client-thread", "wireguard-peer", "vrf"},
            INTERFACE,
        )
        name = row["name"]
        _need(LINK.fullmatch(name) and name not in names)
        names.add(name)
        _token(row.get("private-key-reference"), "private-key")
        if "vrf" in row:
            _need(
                isinstance(row["vrf"], str)
                and re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,14}", row["vrf"])
            )
        addresses = set()
        for addr in _list(row, "address") if "address" in row else []:
            _need(ip(addr, "interface") == addr and addr not in addresses)
            addresses.add(addr)
            obj = ipaddress.ip_interface(addr)
            _need(not obj.ip.is_unspecified and not obj.ip.is_multicast)
            if obj.version == 6:
                _need(row.get("mtu", 1420) >= 1280)
        peers, keys, prefixes = set(), set(), set()
        for peer in _list(row, "wireguard-peer") if "wireguard-peer" in row else []:
            _common(
                peer,
                {
                    "address",
                    "host-name",
                    "public-key-reference",
                    "preshared-key-reference",
                    "allowed-ips",
                },
                PEER,
            )
            _need(ALIAS.fullmatch(peer["name"]) and peer["name"] not in peers)
            peers.add(peer["name"])
            key = _token(peer.get("public-key-reference"), "public-key")
            _need(key not in keys)
            keys.add(key)
            if "preshared-key-reference" in peer:
                _token(peer["preshared-key-reference"], "preshared-key")
            count = len(peer.keys() & {"address", "host-name"})
            _need(count == int("port" in peer))
            if "address" in peer:
                _need(ip(peer["address"]) == peer["address"])
                address = ipaddress.ip_address(peer["address"])
                _need(not address.is_unspecified and not address.is_multicast)
            if "host-name" in peer:
                host = peer["host-name"]
                _need(isinstance(host, str) and len(host) <= 253 and HOST.fullmatch(host))
            for prefix in _list(peer, "allowed-ips"):
                _need(ip(prefix, "network") == prefix and prefix not in prefixes)
                prefixes.add(prefix)


def render(profile, data):
    _need(profile == "vyos")
    validate(data)
    lines = []

    def fields(prefix, row):
        for key, value in row.items():
            if key in {"name", "wireguard-peer"}:
                continue
            if key.endswith("-reference"):
                lines.append(f"{prefix} {key.removesuffix('-reference')} '${{{value}}}'")
            elif key in {"disable", "per-client-thread"}:
                lines.append(f"{prefix} {key}")
            elif key == "description":
                lines.append(f"{prefix} {key} '{value}'")
            else:
                for item in value if isinstance(value, list) else [value]:
                    lines.append(f"{prefix} {key} {item}")

    for row in data["interface"]:
        prefix = "set interfaces wireguard " + row["name"]
        fields(prefix, row)
        for peer in row.get("wireguard-peer", []):
            fields(prefix + " peer " + peer["name"], peer)
    return "\n".join(lines) + "\n"


def review(data):
    issues = {"vyos-wireguard-key-provisioning-and-path-review-required"}
    listeners = set()
    for row in data["interface"]:
        if "port" in row:
            if row["port"] in listeners:
                issues.add("vyos-wireguard-shared-listening-port-review-required")
            listeners.add(row["port"])
        if not any(not peer.get("disable") for peer in row.get("wireguard-peer", [])):
            issues.add("vyos-wireguard-no-active-peer")
        if row.get("disable"):
            issues.add("vyos-wireguard-administratively-disabled")
        if "address" not in row:
            issues.add("vyos-wireguard-addressing-unconfirmed")
        scopes = []
        for index, peer in enumerate(row.get("wireguard-peer", [])):
            if "host-name" in peer:
                issues.add("vyos-wireguard-endpoint-dns-review-required")
            if "port" not in peer:
                issues.add("vyos-wireguard-remote-initiation-required")
            for prefix in peer["allowed-ips"]:
                net = ipaddress.ip_network(prefix)
                if not net.prefixlen:
                    issues.add("vyos-wireguard-default-route-and-recursion-review-required")
                scopes.append(
                    (net.version, int(net.network_address), -int(net.broadcast_address), index)
                )
        # A more specific prefix belonging to another peer changes peer selection.
        # Sorted range endpoints keep this scan bounded for full device exports.
        stack = []
        for family, start, neg_end, idx in sorted(scopes):
            while stack and (stack[-1][0] != family or stack[-1][1] < start):
                stack.pop()
            if stack and stack[-1][2] != idx:
                issues.add("vyos-wireguard-overlapping-peer-prefixes")
            stack.append((family, -neg_end, idx))
    return issues
