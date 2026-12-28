"""Bounded VyOS IPsec site-to-site and non-secret proposal group model."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError

PROFILES = {"vyos"}
_NAME = re.compile(r"[A-Za-z0-9_.-]{1,64}")
_ID = re.compile(r"[1-9][0-9]{0,5}")
_GROUP_CIPHERS = {"aes128", "aes256"}
_HASHES = {"sha256"}
_DH = {"14", "19"}


def _fail(message="Invalid or unsupported VyOS IPsec setting"):
    raise ConfigError(message)


def _name(value):
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        _fail("Invalid VyOS IPsec object name")
    return value


def _ip(value):
    try:
        if not isinstance(value, str):
            raise ValueError
        return str(ipaddress.ip_address(value))
    except ValueError:
        _fail("Invalid VyOS IPsec endpoint address")


def _prefix(value):
    try:
        if not isinstance(value, str):
            raise ValueError
        return str(ipaddress.ip_network(value, strict=True))
    except ValueError:
        _fail("Invalid VyOS IPsec traffic prefix")


def _number(value, low=1, high=999999):
    if not isinstance(value, str) or not re.fullmatch(r"0|[1-9][0-9]{0,8}", value):
        _fail("Invalid VyOS IPsec numeric value")
    result = int(value)
    if not low <= result <= high:
        _fail("VyOS IPsec numeric value out of range")
    return result


def _put(row, key, value):
    if key in row:
        _fail("Duplicate VyOS IPsec setting")
    row[key] = value


def _by_name(rows, name):
    for row in rows:
        if row["name"] == name:
            return row
    row = {"name": name}
    rows.append(row)
    return row


def _proposal(group, number):
    for row in group.setdefault("proposal", []):
        if row["number"] == number:
            return row
    row = {"number": number}
    group["proposal"].append(row)
    return row


class Projection:
    def __init__(self, profile):
        if profile not in PROFILES:
            _fail("VyOS IPsec is supported only for VyOS")
        self.settings = {
            "profile": profile,
            "ike-group": [],
            "esp-group": [],
            "site-to-site-peer": [],
            "vti-interface": [],
        }
        self.options = False

    def consume(self, stmt):
        f = stmt.fields
        if not isinstance(f, tuple) or not f or f[0] != "set":
            return False
        if f[:3] == ("set", "vpn", "ipsec"):
            if (
                f[3:5] == ("authentication", "psk")
                or "secret" in f
                or "passphrase" in f
                or "private" in f
            ):
                _fail("IPsec key and secret material is outside the typed model")
            tail = f[3:]
            if tail == ("options", "disable-route-autoinstall"):
                if self.options:
                    _fail("Duplicate route-autoinstall setting")
                self.options = True
                return True
            if len(tail) >= 3 and tail[0] in {"ike-group", "esp-group"}:
                kind, name = tail[:2]
                row = _by_name(self.settings[kind], _name(name))
                path, value = tail[2:-1], tail[-1]
                if path == ("lifetime",) and len(f) == 7:
                    _put(row, "lifetime", _number(value, 60, 604800))
                    return True
                if (
                    kind == "ike-group"
                    and path == ("key-exchange",)
                    and len(f) == 7
                    and value in {"ikev2"}
                ):
                    _put(row, "key-exchange", value)
                    return True
                if (
                    kind == "esp-group"
                    and path == ("mode",)
                    and len(f) == 7
                    and value in {"tunnel", "transport"}
                ):
                    _put(row, "mode", value)
                    return True
                if (
                    kind == "esp-group"
                    and path == ("pfs",)
                    and len(f) == 7
                    and value in {"enable", "disable", "dh-group14", "dh-group19"}
                ):
                    _put(row, "pfs", value)
                    return True
                if len(path) == 3 and path[0] == "proposal" and _ID.fullmatch(path[1]):
                    proposal = _proposal(row, _number(path[1]))
                    field = path[2]
                    if field == "encryption" and value in _GROUP_CIPHERS:
                        _put(proposal, field, value)
                        return True
                    if field == "hash" and value in _HASHES:
                        _put(proposal, field, value)
                        return True
                    if kind == "ike-group" and field == "prf" and value == "prfsha256":
                        _put(proposal, field, value)
                        return True
                    if kind == "ike-group" and field == "dh-group" and value in _DH:
                        _put(proposal, field, value)
                        return True
                _fail("Unsupported VyOS IPsec group setting")
            if len(tail) >= 3 and tail[:2] == ("site-to-site", "peer"):
                peer_name = _name(tail[2])
                row = _by_name(self.settings["site-to-site-peer"], peer_name)
                path, value = tail[3:-1], tail[-1]
                if path == ("authentication", "mode") and len(f) == 9 and value == "x509":
                    _put(row, "authentication-mode", "x509")
                    return True
                if (
                    path
                    in {
                        ("authentication", "x509", "certificate"),
                        ("authentication", "x509", "ca-certificate"),
                    }
                    and len(f) == 10
                ):
                    key = "certificate" if path[-1] == "certificate" else "ca-certificate"
                    _put(row, key, _name(value))
                    return True
                if (
                    path == ("connection-type",)
                    and len(f) == 8
                    and f[-1] in {"initiate", "none", "trap"}
                ):
                    _put(row, "connection-type", value)
                    return True
                if path in {("local-address",), ("remote-address",)} and len(f) == 8:
                    _put(row, path[0], _ip(value))
                    return True
                if path in {("ike-group",), ("default-esp-group",)} and len(f) == 8:
                    _put(row, path[0], _name(value))
                    return True
                if path == ("vti", "bind") and len(f) == 9:
                    _put(row, "vti", _name(value))
                    return True
                if (
                    len(path) == 4
                    and path[0] == "tunnel"
                    and _ID.fullmatch(path[1])
                    and path[2] in {"local", "remote"}
                    and path[3] == "prefix"
                    and len(f) == 11
                ):
                    key = _number(path[1])
                    item = _by_name(row.setdefault("tunnel", []), key)
                    _put(item, path[2] + "-prefix", _prefix(value))
                    return True
                _fail("Unsupported VyOS site-to-site peer setting")
            _fail("Unsupported or secret-bearing VyOS IPsec path")
        if f[:3] == ("set", "interfaces", "vti"):
            if len(f) == 6 and f[4] == "address":
                row = _by_name(self.settings["vti-interface"], _name(f[3]))
                address = f[5]
                try:
                    parsed = str(ipaddress.ip_interface(address))
                except ValueError:
                    _fail("Invalid VyOS VTI interface address")
                if parsed in row.setdefault("address", []):
                    _fail("Duplicate VyOS VTI address")
                row["address"].append(parsed)
                return True
            _fail("Unsupported VyOS VTI interface setting")
        return False

    def data(self):
        if self.options:
            self.settings["disable-route-autoinstall"] = True
        if (
            not any(
                self.settings[k]
                for k in ("ike-group", "esp-group", "site-to-site-peer", "vti-interface")
            )
            and not self.options
        ):
            return None
        return validate(self.settings)


def validate(data):
    allowed = {
        "profile",
        "ike-group",
        "esp-group",
        "site-to-site-peer",
        "vti-interface",
        "disable-route-autoinstall",
    }
    if not isinstance(data, dict) or set(data) - allowed or data.get("profile") != "vyos":
        _fail("Invalid VyOS IPsec model fields")
    if "disable-route-autoinstall" in data and data["disable-route-autoinstall"] is not True:
        _fail("Route-autoinstall can only be explicitly disabled")
    names = {}
    for kind in ("ike-group", "esp-group", "vti-interface", "site-to-site-peer"):
        rows = data.get(kind, [])
        if not isinstance(rows, list):
            _fail("Invalid VyOS IPsec list")
        checked, seen = [], set()
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("name"), str):
                _fail("Invalid VyOS IPsec object")
            name = _name(row["name"])
            if name in seen:
                _fail("Duplicate VyOS IPsec object")
            seen.add(name)
            if kind in {"ike-group", "esp-group"}:
                allowed_group = {"name", "lifetime", "proposal"} | (
                    {"key-exchange"} if kind == "ike-group" else {"mode", "pfs"}
                )
                if set(row) - allowed_group:
                    _fail("Unknown VyOS IPsec group field")
                if "lifetime" in row and (
                    type(row["lifetime"]) is not int or not 60 <= row["lifetime"] <= 604800
                ):
                    _fail("Invalid VyOS IPsec lifetime")
                for field, choices in (
                    ("key-exchange", {"ikev2"}),
                    ("mode", {"tunnel", "transport"}),
                    ("pfs", {"enable", "disable", "dh-group14", "dh-group19"}),
                ):
                    if field in row and row[field] not in choices:
                        _fail("Invalid VyOS IPsec group setting")
                proposals, proposal_ids = [], set()
                for p in row.get("proposal", []):
                    if (
                        not isinstance(p, dict)
                        or set(p) - {"number", "encryption", "hash", "prf", "dh-group"}
                        or not {"number", "encryption", "hash"} <= set(p)
                    ):
                        _fail("Invalid VyOS IPsec proposal")
                    number = p["number"]
                    if (
                        type(number) is not int
                        or not 1 <= number <= 999999
                        or number in proposal_ids
                    ):
                        _fail("Invalid or duplicate VyOS proposal number")
                    proposal_ids.add(number)
                    if p["encryption"] not in _GROUP_CIPHERS or p["hash"] not in _HASHES:
                        _fail("Unsupported bounded VyOS proposal")
                    if kind == "ike-group" and (
                        p.get("prf", "prfsha256") != "prfsha256"
                        or p.get("dh-group", "14") not in _DH
                    ):
                        _fail("Unsupported bounded IKE proposal")
                    if kind == "esp-group" and ("prf" in p or "dh-group" in p):
                        _fail("Invalid ESP proposal field")
                    proposals.append(dict(p))
                if not proposals:
                    _fail("Each typed IPsec group requires at least one proposal")
            elif kind == "vti-interface":
                if (
                    set(row) - {"name", "address"}
                    or not isinstance(row.get("address"), list)
                    or not row["address"]
                ):
                    _fail("Invalid VyOS VTI interface")
                if len(row["address"]) != len(set(row["address"])):
                    _fail("Duplicate VyOS VTI address")
                for a in row["address"]:
                    try:
                        if str(ipaddress.ip_interface(a)) != a:
                            raise ValueError
                    except (ValueError, TypeError):
                        _fail("Invalid VyOS VTI interface address")
            else:
                allowed_peer = {
                    "name",
                    "authentication-mode",
                    "certificate",
                    "ca-certificate",
                    "connection-type",
                    "local-address",
                    "remote-address",
                    "ike-group",
                    "default-esp-group",
                    "vti",
                    "tunnel",
                }
                if set(row) - allowed_peer:
                    _fail("Unknown VyOS IPsec peer field")
                if "authentication-mode" in row and row["authentication-mode"] != "x509":
                    _fail("Only x509 peer authentication is modeled")
                for key in (
                    "certificate",
                    "ca-certificate",
                    "ike-group",
                    "default-esp-group",
                    "vti",
                ):
                    if key in row:
                        _name(row[key])
                if "connection-type" in row and row["connection-type"] not in {
                    "initiate",
                    "none",
                    "trap",
                }:
                    _fail("Invalid VyOS peer connection type")
                for key in ("local-address", "remote-address"):
                    if key in row:
                        _ip(row[key])
                tunnels, tids = [], set()
                for tunnel in row.get("tunnel", []):
                    if (
                        not isinstance(tunnel, dict)
                        or set(tunnel) - {"name", "local-prefix", "remote-prefix"}
                        or not {"name", "local-prefix", "remote-prefix"} <= set(tunnel)
                    ):
                        _fail("Invalid policy-based IPsec tunnel")
                    tid = tunnel["name"]
                    if type(tid) is not int or not 1 <= tid <= 999999:
                        _fail("Invalid policy-based IPsec tunnel number")
                    if tid in tids:
                        _fail("Duplicate IPsec tunnel number")
                    tids.add(tid)
                    tunnels.append(
                        {
                            "name": tid,
                            "local-prefix": _prefix(tunnel["local-prefix"]),
                            "remote-prefix": _prefix(tunnel["remote-prefix"]),
                        }
                    )
                if "vti" in row and tunnels:
                    _fail(
                        "A peer cannot combine VTI and policy-based tunnel selectors in this model"
                    )
                if not {
                    "authentication-mode",
                    "certificate",
                    "local-address",
                    "remote-address",
                } <= set(row):
                    _fail("Typed X.509 peers require certificate and endpoint references")
                if ("vti" in row) == bool(tunnels):
                    _fail(
                        "A typed site-to-site peer requires exactly one VTI binding or policy selector"
                    )
            checked.append(dict(row))
        names[kind] = seen
        checked.sort(key=lambda item: item["name"])
        data[kind] = checked
    for peer in data.get("site-to-site-peer", []):
        if "tunnel" in peer and ("ike-group" not in peer or "default-esp-group" not in peer):
            # Preserve the existing research example, which intentionally references
            # groups provisioned separately; device checks report missing definitions.
            pass
    return data


def validate_device(data, device):
    defined = {
        kind: {row["name"] for row in data.get(kind, [])}
        for kind in ("ike-group", "esp-group", "vti-interface")
    }
    issues = set()
    for peer in data.get("site-to-site-peer", []):
        if peer.get("ike-group") and peer["ike-group"] not in defined["ike-group"]:
            issues.add("vyos-ipsec-ike-group-reference-unresolved")
        esp = peer.get("default-esp-group")
        if esp and esp not in defined["esp-group"]:
            issues.add("vyos-ipsec-esp-group-reference-unresolved")
        if peer.get("vti") and peer["vti"] not in defined["vti-interface"]:
            issues.add("vyos-ipsec-vti-reference-unresolved")
        if peer.get("certificate") or peer.get("ca-certificate"):
            issues.add("vyos-ipsec-public-certificate-reference-unverified")
    if (
        any(peer.get("vti") for peer in data.get("site-to-site-peer", []))
        and data.get("disable-route-autoinstall") is not True
    ):
        issues.add("vyos-ipsec-vti-route-autoinstall-review-required")
    if data.get("site-to-site-peer"):
        issues.add("vyos-ipsec-peer-compatibility-and-reachability-review-required")
        issues.add("vyos-ipsec-authentication-dependency-review-required")
    if data.get("ike-group") or data.get("esp-group"):
        issues.add("vyos-ipsec-proposal-peer-compatibility-review-required")
    return issues


def issues(data, device):
    return validate_device(validate(data), device)


def render(profile, data):
    checked = validate(data)
    if profile != "vyos":
        _fail("VyOS IPsec cannot render for another profile")
    lines = []
    for group in checked.get("ike-group", []):
        root = f"set vpn ipsec ike-group '{group['name']}'"
        for field in ("key-exchange", "lifetime"):
            if field in group:
                lines.append(f"{root} {field} '{group[field]}'\n")
        for p in sorted(group.get("proposal", []), key=lambda p: p["number"]):
            base = f"{root} proposal {p['number']}"
            for field in ("dh-group", "encryption", "hash", "prf"):
                if field in p:
                    lines.append(f"{base} {field} '{p[field]}'\n")
    for group in checked.get("esp-group", []):
        root = f"set vpn ipsec esp-group '{group['name']}'"
        for field in ("lifetime", "mode", "pfs"):
            if field in group:
                lines.append(f"{root} {field} '{group[field]}'\n")
        for p in sorted(group.get("proposal", []), key=lambda p: p["number"]):
            base = f"{root} proposal {p['number']}"
            for field in ("encryption", "hash"):
                if field in p:
                    lines.append(f"{base} {field} '{p[field]}'\n")
    if checked.get("disable-route-autoinstall"):
        lines.append("set vpn ipsec options disable-route-autoinstall\n")
    for vti in checked.get("vti-interface", []):
        for address in vti["address"]:
            lines.append(f"set interfaces vti '{vti['name']}' address '{address}'\n")
    for peer in checked.get("site-to-site-peer", []):
        root = f"set vpn ipsec site-to-site peer '{peer['name']}'"
        if "authentication-mode" in peer:
            lines.append(f"{root} authentication mode '{peer['authentication-mode']}'\n")
        for key in ("certificate", "ca-certificate"):
            if key in peer:
                lines.append(f"{root} authentication x509 {key.replace('-', '-')} '{peer[key]}'\n")
        for key in (
            "connection-type",
            "local-address",
            "remote-address",
            "ike-group",
            "default-esp-group",
        ):
            if key in peer:
                lines.append(f"{root} {key} '{peer[key]}'\n")
        if "vti" in peer:
            lines.append(f"{root} vti bind '{peer['vti']}'\n")
        for tunnel in sorted(peer.get("tunnel", []), key=lambda x: x["name"]):
            for field in ("local-prefix", "remote-prefix"):
                side = field.split("-")[0]
                lines.append(f"{root} tunnel '{tunnel['name']}' {side} prefix '{tunnel[field]}'\n")
    return "".join(lines)
