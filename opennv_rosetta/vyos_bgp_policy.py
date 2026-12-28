"""Typed VyOS BGP neighbor AF policy bindings and session controls."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError

PROFILES = {"vyos"}
FAMILIES = {"ipv4-unicast", "ipv6-unicast"}
KINDS = {"prefix-list", "route-map"}
DIRECTIONS = {"import", "export"}
NEIGHBOR_KEYS = {"address", "vyos-af-policy", "ttl-security-hops", "graceful-restart"}
POLICY_KEYS = {"family", "kind", "direction", "name"}


def _fail():
    raise ConfigError("Invalid VyOS BGP policy configuration")


def _name(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,64}", value):
        _fail()
    return value


def _peer(value):
    if not isinstance(value, str) or not value or "%" in value:
        _fail()
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        if re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,31}", value):
            return value
        _fail()


def _num(value, low, high):
    if type(value) is not int or not low <= value <= high:
        _fail()
    return value


def _num_str(value, low, high):
    if not isinstance(value, str) or not re.fullmatch(r"[1-9][0-9]{0,2}", value):
        _fail()
    return _num(int(value), low, high)


class Projection:
    """Consume just the typed VyOS BGP attachment and peer-safety leaves."""

    def __init__(self, profile):
        if profile != "vyos":
            _fail()
        self.config = {"profile": profile, "neighbor": []}

    def consume(self, statement):
        fields = getattr(statement, "fields", ())
        if not isinstance(fields, (tuple, list)):
            return False
        fields = tuple(fields)
        if fields[:3] != ("set", "protocols", "bgp"):
            return False
        if len(fields) < 6 or fields[3] != "neighbor":
            return False
        tail = fields[5:]
        if not (
            tail[:1] in (("ttl-security",), ("graceful-restart",))
            or (tail[:1] == ("address-family",) and len(tail) >= 3 and tail[2] in KINDS)
        ):
            return False
        peer = _peer(fields[4])

        if tail[:1] == ("address-family",) and len(tail) >= 3 and tail[2] in KINDS:
            if len(tail) != 5 or tail[1] not in FAMILIES or tail[3] not in DIRECTIONS:
                _fail()
            row = self._neighbor(peer)
            item = {
                "family": tail[1],
                "kind": tail[2],
                "direction": tail[3],
                "name": _name(tail[4]),
            }
            if any(
                existing["family"] == item["family"]
                and existing["kind"] == item["kind"]
                and existing["direction"] == item["direction"]
                for existing in row["vyos-af-policy"]
            ):
                _fail()
            row["vyos-af-policy"].append(item)
            return True

        if len(tail) == 3 and tail[:2] == ("ttl-security", "hops"):
            row = self._neighbor(peer)
            if "ttl-security-hops" in row:
                _fail()
            row["ttl-security-hops"] = _num_str(tail[2], 1, 254)
            return True

        if tail == ("graceful-restart", "enable"):
            row = self._neighbor(peer)
            if "graceful-restart" in row:
                _fail()
            row["graceful-restart"] = True
            return True
        if tail[:1] == ("graceful-restart",):
            _fail()
        return False

    def _neighbor(self, address):
        row = next((item for item in self.config["neighbor"] if item["address"] == address), None)
        if row is None:
            row = {"address": address, "vyos-af-policy": []}
            self.config["neighbor"].append(row)
        return row

    def data(self):
        if not self.config["neighbor"]:
            return None
        self.config["neighbor"].sort(key=lambda item: item["address"])
        for row in self.config["neighbor"]:
            row["vyos-af-policy"].sort(
                key=lambda item: (item["family"], item["kind"], item["direction"])
            )
        validate(self.config)
        return self.config


def validate(data):
    """Validate the closed-world extension shape before any field is used."""
    if (
        not isinstance(data, dict)
        or set(data) != {"profile", "neighbor"}
        or data.get("profile") != "vyos"
        or not isinstance(data.get("neighbor"), list)
        or not data["neighbor"]
    ):
        _fail()

    peers = set()
    for row in data["neighbor"]:
        if not isinstance(row, dict) or set(row) - NEIGHBOR_KEYS or "address" not in row:
            _fail()
        peer = _peer(row["address"])
        if peer != row["address"] or peer in peers:
            _fail()
        peers.add(peer)

        if "ttl-security-hops" in row:
            _num(row["ttl-security-hops"], 1, 254)
        if "graceful-restart" in row and row["graceful-restart"] is not True:
            _fail()
        if "vyos-af-policy" in row and not isinstance(row["vyos-af-policy"], list):
            _fail()
        policy = row.get("vyos-af-policy", [])
        if not policy and "ttl-security-hops" not in row and "graceful-restart" not in row:
            _fail()

        seen = set()
        for item in policy:
            if not isinstance(item, dict) or set(item) != POLICY_KEYS:
                _fail()
            if (
                not isinstance(item["family"], str)
                or not isinstance(item["kind"], str)
                or not isinstance(item["direction"], str)
                or item["family"] not in FAMILIES
                or item["kind"] not in KINDS
                or item["direction"] not in DIRECTIONS
            ):
                _fail()
            _name(item["name"])
            key = (item["family"], item["kind"], item["direction"])
            if key in seen:
                _fail()
            seen.add(key)


def validate_device(device):
    """Reject contradictory peer controls that span the BGP and extension models."""
    policy = device.get("vyos-bgp-policy", {})
    bgp = device.get("routing", {}).get("bgp", {})
    peer_config = {row["address"]: row["config"] for row in bgp.get("neighbor", [])}
    for row in policy.get("neighbor", []):
        config = peer_config.get(row["address"], {})
        if "ttl-security-hops" in row and config.get("ebgp-multihop") is not None:
            _fail()


def render(profile, data):
    validate(data)
    if profile != "vyos":
        _fail()
    out = []
    for row in sorted(data["neighbor"], key=lambda item: item["address"]):
        base = f"set protocols bgp neighbor '{row['address']}'"
        for item in sorted(
            row.get("vyos-af-policy", []),
            key=lambda value: (value["family"], value["kind"], value["direction"]),
        ):
            out.append(
                f"{base} address-family {item['family']} {item['kind']} "
                f"{item['direction']} '{item['name']}'"
            )
        if "ttl-security-hops" in row:
            out.append(f"{base} ttl-security hops '{row['ttl-security-hops']}'")
        if row.get("graceful-restart"):
            out.append(f"{base} graceful-restart 'enable'")
    return out
