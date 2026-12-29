"""Bounded IOS XR NCS 540 non-secret IKEv2 and IPsec policy declarations."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError
from .native import Statement

PROFILES = {"iosxr"}
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,63}")
_IKE_ENCRYPTION = {
    "aes-cbc-128",
    "aes-cbc-192",
    "aes-cbc-256",
}
_IKE_HASH = {"sha-1", "sha-256", "sha-384", "sha-512"}
_IKE_DH = {19, 20, 21}
_ESP_ENCRYPTION = {"esp-192-aes", "esp-256-aes"}
_ESP_INTEGRITY = {
    "esp-hmac-sha1",
    "esp-hmac-sha-256",
    "esp-hmac-sha-384",
    "esp-hmac-sha-512",
}


def _fail(message="Invalid or unsupported IOS XR IKE/IPsec policy"):
    raise ConfigError(message)


def _name(value, label="policy name"):
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        _fail(f"Invalid IOS XR {label}")
    return value


def _address(value):
    try:
        parsed = ipaddress.ip_address(value)
    except (TypeError, ValueError):
        _fail("Invalid IOS XR IKEv2 local address")
    if (
        parsed.version != 4
        or str(parsed) != value
        or parsed.is_multicast
        or parsed.is_unspecified
        or value == "255.255.255.255"
    ):
        _fail("IOS XR NCS 540 IPsec policy supports canonical IPv4 local addresses")
    return value


def _tokens(value, allowed, label):
    if not isinstance(value, list) or not value:
        _fail(f"IOS XR {label} must be a non-empty ordered list")
    if any(not isinstance(token, str) for token in value):
        _fail(f"Unsupported IOS XR {label} algorithm")
    if any(token not in allowed for token in value):
        _fail(f"Unsupported IOS XR {label} algorithm")
    if len(value) != len(set(value)):
        _fail(f"Duplicate IOS XR {label} algorithm")
    return value


def validate(data):
    required = {"profile", "ikev2-proposal", "ikev2-policy", "transform-set"}
    if not isinstance(data, dict) or set(data) != required or data.get("profile") != "iosxr":
        _fail("Expected IOS XR non-secret IKEv2/IPsec policy data")
    proposals = data["ikev2-proposal"]
    policies = data["ikev2-policy"]
    transforms = data["transform-set"]
    if not all(isinstance(rows, list) and rows for rows in (proposals, policies, transforms)):
        _fail("IOS XR IKE/IPsec requires proposal, policy, and transform-set declarations")

    proposal_names = set()
    for row in proposals:
        if not isinstance(row, dict) or set(row) != {
            "name",
            "prf",
            "dh-group",
            "integrity",
            "encryption",
        }:
            _fail("An IOS XR IKEv2 proposal needs exactly the documented four algorithm fields")
        name = _name(row["name"], "IKEv2 proposal name")
        if name in proposal_names:
            _fail("Duplicate IOS XR IKEv2 proposal")
        proposal_names.add(name)
        _tokens(row["prf"], _IKE_HASH, "IKEv2 PRF")
        groups = row["dh-group"]
        if (
            not isinstance(groups, list)
            or not groups
            or any(type(group) is not int or group not in _IKE_DH for group in groups)
            or len(groups) != len(set(groups))
        ):
            _fail("Unsupported or duplicate IOS XR IKEv2 DH group")
        _tokens(row["integrity"], _IKE_HASH, "IKEv2 integrity")
        _tokens(row["encryption"], _IKE_ENCRYPTION, "IKEv2 encryption")

    referenced = set()
    policy_names = set()
    for row in policies:
        if not isinstance(row, dict) or set(row) != {"name", "local-address", "fvrf", "proposal"}:
            _fail("An IOS XR IKEv2 policy needs local address, FVRF, and proposal references")
        name = _name(row["name"], "IKEv2 policy name")
        if name in policy_names:
            _fail("Duplicate IOS XR IKEv2 policy")
        policy_names.add(name)
        _address(row["local-address"])
        if row["fvrf"] != "any":
            _fail("Only the documented NCS 540 `match fvrf any` policy is modeled")
        refs = row["proposal"]
        if not isinstance(refs, list) or not refs or any(not isinstance(ref, str) for ref in refs):
            _fail("IOS XR IKEv2 policy requires proposal references")
        if len(refs) != len(set(refs)):
            _fail("Duplicate IOS XR IKEv2 proposal reference")
        for ref in refs:
            _name(ref, "IKEv2 proposal reference")
            if ref not in proposal_names and ref not in {p["name"] for p in proposals}:
                _fail("IOS XR IKEv2 policy references an undefined proposal")
            referenced.add(ref)
    if referenced != proposal_names:
        _fail("Every IOS XR IKEv2 proposal must be referenced by a policy")

    transform_names = set()
    for row in transforms:
        if not isinstance(row, dict) or set(row) != {"name", "mode", "transform"}:
            _fail("An IOS XR IPsec transform set needs a name, mode, and transform pair")
        name = _name(row["name"], "IPsec transform-set name")
        if name in transform_names:
            _fail("Duplicate IOS XR IPsec transform set")
        transform_names.add(name)
        if row["mode"] != "tunnel":
            _fail("Only the documented IOS XR tunnel transform mode is modeled")
        values = row["transform"]
        if (
            not isinstance(values, list)
            or len(values) != 2
            or any(not isinstance(value, str) for value in values)
        ):
            _fail("IOS XR transform set requires one encryption and one integrity algorithm")
        if (
            sum(value in _ESP_ENCRYPTION for value in values) != 1
            or sum(value in _ESP_INTEGRITY for value in values) != 1
        ):
            _fail("Unsupported IOS XR ESP transform pair")
        if len(set(values)) != 2:
            _fail("Invalid IOS XR ESP transform pair")


def _csv(value, allowed, label):
    values = value.split(",")
    if any(not token for token in values):
        _fail(f"Malformed IOS XR {label} alternatives")
    _tokens(values, allowed, label)
    return values


class Projection:
    """Parse source-documented NCS 540 global IKE/IPsec policy statements only."""

    def __init__(self, profile):
        if profile not in PROFILES:
            _fail("Only IOS XR NCS 540 policy syntax is modeled")
        self.profile = profile
        self.proposals = {}
        self.policies = {}
        self.transforms = {}

    def consume(self, statement):
        if not isinstance(statement, Statement) or statement.parents:
            return False
        line = statement.command
        if line.startswith("ikev2 proposal "):
            parts = line.split()
            if len(parts) != 5 or parts[0:2] != ["ikev2", "proposal"]:
                _fail("Malformed IOS XR IKEv2 proposal command")
            name = _name(parts[2], "IKEv2 proposal name")
            field, value = parts[3], parts[4]
            row = self.proposals.setdefault(name, {"name": name})
            if field == "prf":
                key, parsed = "prf", _csv(value, _IKE_HASH, "IKEv2 PRF")
            elif field == "dh-group":
                values = value.split(",")
                if not all(re.fullmatch("[1-9][0-9]?", item) for item in values):
                    _fail("Malformed IOS XR IKEv2 DH group")
                try:
                    parsed = [int(item) for item in values]
                except ValueError:
                    _fail("Malformed IOS XR IKEv2 DH group")
                if (
                    not parsed
                    or any(group not in _IKE_DH for group in parsed)
                    or len(parsed) != len(set(parsed))
                ):
                    _fail("Unsupported or duplicate IOS XR IKEv2 DH group")
                key = "dh-group"
            elif field == "integrity":
                key, parsed = "integrity", _csv(value, _IKE_HASH, "IKEv2 integrity")
            elif field == "encryption":
                key, parsed = "encryption", _csv(value, _IKE_ENCRYPTION, "IKEv2 encryption")
            else:
                _fail("Unsupported IOS XR IKEv2 proposal field")
            self._put(row, key, parsed)
            return True
        if line.startswith("ikev2 policy "):
            parts = line.split()
            if len(parts) < 4 or parts[:2] != ["ikev2", "policy"]:
                _fail("Malformed IOS XR IKEv2 policy command")
            name = _name(parts[2], "IKEv2 policy name")
            row = self.policies.setdefault(name, {"name": name})
            path = parts[3:]
            if path[:2] == ["match", "address"] and len(path) == 4 and path[2] == "local":
                self._put(row, "local-address", _address(path[3]))
            elif path == ["match", "fvrf", "any"]:
                self._put(row, "fvrf", "any")
            elif len(path) == 2 and path[0] == "proposal":
                ref = _name(path[1], "IKEv2 proposal reference")
                refs = row.setdefault("proposal", [])
                if ref in refs:
                    _fail("Duplicate IOS XR IKEv2 proposal reference")
                refs.append(ref)
            else:
                _fail("Unsupported IOS XR IKEv2 policy field")
            return True
        if line.startswith("ipsec transform-set "):
            parts = line.split()
            if len(parts) < 4 or parts[:2] != ["ipsec", "transform-set"]:
                _fail("Malformed IOS XR transform-set command")
            name = _name(parts[2], "IPsec transform-set name")
            row = self.transforms.setdefault(name, {"name": name})
            path = parts[3:]
            if path == ["mode", "tunnel"]:
                self._put(row, "mode", "tunnel")
            elif len(path) == 3 and path[0] == "transform":
                values = path[1:]
                if (
                    sum(value in _ESP_ENCRYPTION for value in values) != 1
                    or sum(value in _ESP_INTEGRITY for value in values) != 1
                ):
                    _fail("Unsupported IOS XR ESP transform pair")
                self._put(row, "transform", values)
            else:
                _fail("Unsupported IOS XR IPsec transform-set field")
            return True
        # Keep the historical IOS-like `crypto ipsec transform-set` unsupported.
        return False

    @staticmethod
    def _put(row, key, value):
        if key in row:
            _fail("Duplicate IOS XR IKE/IPsec policy setting")
        row[key] = value

    def data(self):
        if not (self.proposals or self.policies or self.transforms):
            return None
        data = {
            "profile": self.profile,
            "ikev2-proposal": list(self.proposals.values()),
            "ikev2-policy": list(self.policies.values()),
            "transform-set": list(self.transforms.values()),
        }
        validate(data)
        return data


def render(profile, data):
    if profile != "iosxr":
        _fail("IOS XR IKE/IPsec data requires the iosxr profile")
    validate(data)
    lines = []
    for row in data["ikev2-proposal"]:
        name = row["name"]
        for field in ("prf", "dh-group", "integrity", "encryption"):
            values = row[field]
            rendered = ",".join(str(value) for value in values)
            lines.append(f"ikev2 proposal {name} {field} {rendered}\n")
    for row in data["ikev2-policy"]:
        name = row["name"]
        lines.extend(
            [
                f"ikev2 policy {name} match address local {row['local-address']}\n",
                f"ikev2 policy {name} match fvrf {row['fvrf']}\n",
            ]
        )
        for proposal in row["proposal"]:
            lines.append(f"ikev2 policy {name} proposal {proposal}\n")
    for row in data["transform-set"]:
        name = row["name"]
        lines.append(f"ipsec transform-set {name} mode {row['mode']}\n")
        lines.append(f"ipsec transform-set {name} transform {' '.join(row['transform'])}\n")
    return "".join(lines)
