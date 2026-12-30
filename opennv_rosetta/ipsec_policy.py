"""Profile-bound, non-secret IKE and IPsec policy definitions."""

from __future__ import annotations

import re

from .model import ConfigError, ip

PROFILES = {"ios", "iosxe", "iosxe_sdwan", "eos"}
CISCO = PROFILES - {"eos"}
AUTONOMOUS = {"ios", "iosxe"}
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
HASH = {"md5", "sha1", "sha256", "sha384", "sha512"}
CIPHERS = {"aes-cbc-128", "aes-cbc-192", "aes-cbc-256", "3des"}
AEAD = {"aes-gcm-128", "aes-gcm-256"}
GROUPS = {1, 2, 5, 14, 15, 16, 19, 20, 21, 24}
ESP_CIPHERS = {"esp-aes", "esp-gcm", "esp-3des", "esp-des", "esp-null"}
ESP_HASH = {"esp-md5-hmac", "esp-sha-hmac", "esp-sha256-hmac", "esp-sha384-hmac", "esp-sha512-hmac"}
AUTH = {"pre-share", "rsa-sig", "ecdsa-sig"}
EOS_IKE_CIPHERS = {"3des", "aes128", "aes192", "aes256"}
EOS_ESP_CIPHERS = {
    "3des",
    "aes128",
    "aes256",
    "aes128gcm128",
    "aes128gcm64",
    "aes256gcm128",
    "null",
}
EOS_GROUPS = GROUPS | {17}
REPLAY = {64, 128, 256, 512, 1024}
CISCO_LISTS = {
    "ike-proposal",
    "ike-policy",
    "ike-profile",
    "transform-set",
    "ipsec-profile",
}
EOS_LISTS = {"eos-ike-policy", "eos-sa-policy", "eos-ipsec-profile"}
HEADERS = {
    "crypto ikev2 proposal": "ike-proposal",
    "crypto ikev2 policy": "ike-policy",
    "crypto ikev2 profile": "ike-profile",
    "crypto ipsec transform-set": "transform-set",
    "crypto ipsec profile": "ipsec-profile",
}
EOS_HEADERS = {
    "ike policy": "eos-ike-policy",
    "sa policy": "eos-sa-policy",
    "profile": "eos-ipsec-profile",
}


def _check(condition):
    if not condition:
        raise ConfigError("Invalid or unsupported non-secret IPsec policy setting")


def _name(value):
    _check(isinstance(value, str) and NAME.fullmatch(value))
    return value


def _bound(value, low, high):
    _check(type(value) is int and low <= value <= high)
    return value


def _number(value, low=1, high=4294967295):
    _check(isinstance(value, str) and re.fullmatch(r"[1-9][0-9]{0,9}", value))
    return _bound(int(value), low, high)


def _put(row, key, value):
    _check(key not in row)
    row[key] = value


def _list(values, choices=None, maximum=None):
    _check(
        isinstance(values, list)
        and values
        and all(isinstance(v, (str, int)) and not isinstance(v, bool) for v in values)
    )
    _check(len(values) == len(set(values)) and (maximum is None or len(values) <= maximum))
    if choices is not None:
        _check(all(value in choices for value in values))
    return values


def _ref_list(values, maximum=None):
    for value in _list(values, maximum=maximum):
        _name(value)


def _row(row, fields, required=()):
    _check(isinstance(row, dict) and set(required) <= row.keys() <= set(fields))
    _check(len(row) > 1)


def _optional(row, key, choices):
    if key in row:
        _check(row[key] in choices)


def _proposal(profile, row):
    _row(row, {"name", "encryption", "integrity", "prf", "group"}, {"encryption", "group"})
    if profile == "iosxe_sdwan":
        allowed = CIPHERS | {"des"}
        groups = GROUPS
    elif profile == "ios":
        allowed = CIPHERS
        groups = GROUPS - {21}
    else:
        allowed = CIPHERS | AEAD
        groups = GROUPS
    ciphers = set(_list(row["encryption"], allowed))
    _list(row["group"], groups)
    if ciphers & AEAD:
        _check(ciphers <= AEAD and "integrity" not in row and "prf" in row)
    else:
        _check("integrity" in row)
        _list(row["integrity"], HASH)
    if "prf" in row:
        _check(profile == "iosxe")
        _list(row["prf"], HASH)


def _ike_policy(profile, row):
    _row(row, {"name", "proposal", "match-fvrf", "match-local-address"}, {"proposal"})
    _ref_list(row["proposal"])
    if "match-fvrf" in row:
        _check(profile in AUTONOMOUS)
        _name(row["match-fvrf"])
    if "match-local-address" in row:
        _check(profile in AUTONOMOUS)
        _check(ip(row["match-local-address"]) == row["match-local-address"])


def _dns_name(value):
    _check(isinstance(value, str) and 1 <= len(value) <= 253)
    _check(
        all(
            re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
            for label in value.split(".")
        )
    )
    return value


def _dpd(profile, row):
    _check(
        profile == "iosxe" and isinstance(row, dict) and set(row) == {"interval", "retry", "mode"}
    )
    _bound(row["interval"], 10, 3600)
    _bound(row["retry"], 2, 60)
    _check(row["mode"] in ("periodic", "on-demand"))


def _read_dpd(words):
    _check(len(words) == 3)
    return {"interval": _number(words[0]), "retry": _number(words[1]), "mode": words[2]}


def _write_dpd(row):
    return f"dpd {row['interval']} {row['retry']} {row['mode']}"


def _identity(profile, row):
    kind = row.get("kind")
    _check(kind in {"ipv4", "any", "certificate", "fqdn", "fqdn-domain"})
    if kind in {"fqdn", "fqdn-domain"}:
        _check(profile == "iosxe" and set(row) == {"kind", "fqdn"})
        _dns_name(row["fqdn"])
    elif kind == "any":
        _check(set(row) == {"kind"})
    elif kind == "certificate":
        _check(profile in AUTONOMOUS and set(row) == {"kind", "name"})
        _name(row["name"])
    else:
        _check({"kind", "address"} <= row.keys() <= {"kind", "address", "mask"})
        address = row["address"]
        _check(ip(address, family=4) == address)
        if "mask" in row:
            _check(profile in AUTONOMOUS and ip(row["mask"], family=4) == row["mask"])
            # A match mask denotes an IPv4 network mask, not a wildcard.
            _check(ip(address + "/" + row["mask"], "network", 4))


def _ike_profile(profile, row):
    _row(
        row,
        {
            "name",
            "remote-identity",
            "local-identity",
            "dpd",
            "authentication-local",
            "authentication-remote",
            "keyring-local",
            "trustpoint",
            "lifetime",
            "match-fvrf",
        },
    )
    if "remote-identity" in row:
        _identity(profile, row["remote-identity"])
    if "local-identity" in row:
        local = row["local-identity"]
        _check(profile == "iosxe" and isinstance(local, dict) and len(local) == 1)
        if "fqdn" in local:
            _dns_name(local["fqdn"])
        elif "address" in local:
            _check(ip(local["address"]) == local["address"])
        else:
            _check(local.get("dn") is True)
    if "dpd" in row:
        _dpd(profile, row["dpd"])
    for key in ("authentication-local", "authentication-remote"):
        _optional(row, key, AUTH)
    if "keyring-local" in row:
        _name(row["keyring-local"])
    if "trustpoint" in row:
        _check(profile in AUTONOMOUS)
        _name(row["trustpoint"])
    if "lifetime" in row:
        _bound(row["lifetime"], 60, 86400)
    if "match-fvrf" in row:
        _check(profile in AUTONOMOUS)
        _name(row["match-fvrf"])


def _transform(profile, row):
    _row(row, {"name", "encryption", "key-bits", "integrity", "mode"})
    _check("encryption" in row or "integrity" in row)
    _optional(row, "encryption", ESP_CIPHERS)
    _optional(row, "integrity", ESP_HASH)
    cipher = row.get("encryption")
    if cipher == "esp-gcm":
        _check(profile != "ios" and row.get("key-bits") in {128, 256} and "integrity" not in row)
    elif cipher == "esp-aes":
        if "key-bits" in row:
            _check(row["key-bits"] in {128, 192, 256})
    else:
        _check("key-bits" not in row)
    _optional(row, "mode", {"tunnel", "transport"})


def _ipsec_profile(row):
    _row(
        row,
        {
            "name",
            "transform",
            "ike-profile",
            "pfs-group",
            "sa-seconds",
            "sa-kilobytes",
            "sa-volume-disabled",
            "replay-window",
        },
    )
    if "transform" in row:
        _ref_list(row["transform"], 6)
    if "ike-profile" in row:
        _name(row["ike-profile"])
    _optional(row, "pfs-group", GROUPS)
    if "sa-seconds" in row:
        _bound(row["sa-seconds"], 120, 2592000)
    if "sa-kilobytes" in row:
        _bound(row["sa-kilobytes"], 2560, 4294967295)
    if "sa-volume-disabled" in row:
        _check(row["sa-volume-disabled"] is True and "sa-kilobytes" not in row)
    _optional(row, "replay-window", REPLAY)


def _eos_ike(row):
    _row(row, {"name", "encryption", "integrity", "dh-group", "authentication", "version"})
    _optional(row, "encryption", EOS_IKE_CIPHERS)
    _optional(row, "integrity", HASH)
    _optional(row, "dh-group", EOS_GROUPS)
    _optional(row, "authentication", {"pre-share", "pki"})
    _optional(row, "version", {2})


def _eos_sa(row):
    _row(row, {"name", "encryption", "integrity", "pfs-group", "lifetime", "lifetime-unit"})
    _optional(row, "encryption", EOS_ESP_CIPHERS)
    _optional(row, "integrity", HASH)
    _optional(row, "pfs-group", EOS_GROUPS)
    if "lifetime" in row:
        _bound(row["lifetime"], 1, 65535)
    if "lifetime-unit" in row:
        _check("lifetime" in row and row["lifetime-unit"] in {"hours", "minutes"})
    if "gcm" in row.get("encryption", ""):
        _check("integrity" not in row)


def _eos_profile(row):
    _row(row, {"name", "ike-policy", "sa-policy", "mode", "connection"})
    for key in ("ike-policy", "sa-policy"):
        if key in row:
            _name(row[key])
    _optional(row, "mode", {"tunnel", "transport"})
    _optional(row, "connection", {"start", "add"})


def validate(data):
    _check(isinstance(data, dict) and data.get("profile") in PROFILES and len(data) > 1)
    profile = data["profile"]
    permitted = EOS_LISTS | {"key-length-aligned"} if profile == "eos" else CISCO_LISTS
    if "dpd" in data:
        _dpd(profile, data["dpd"])
    _check(data.keys() <= permitted | {"profile", "dpd"})
    if "key-length-aligned" in data:
        _check(data["key-length-aligned"] is True)
    for key in data.keys() & (CISCO_LISTS | EOS_LISTS):
        rows = data[key]
        _check(isinstance(rows, list) and rows)
        seen = set()
        for row in rows:
            _check(isinstance(row, dict))
            index = _name(row.get("name"))
            _check(index not in seen)
            seen.add(index)
            if key == "ike-proposal":
                _proposal(profile, row)
            elif key == "ike-policy":
                _ike_policy(profile, row)
            elif key == "ike-profile":
                _ike_profile(profile, row)
            elif key == "transform-set":
                _transform(profile, row)
            elif key == "ipsec-profile":
                _ipsec_profile(row)
            elif key == "eos-ike-policy":
                _eos_ike(row)
            elif key == "eos-sa-policy":
                _eos_sa(row)
            else:
                _eos_profile(row)


def _transforms(row, tokens):
    while tokens:
        token, *tokens = tokens
        if token in ESP_CIPHERS:
            _put(row, "encryption", token)
            if token in {"esp-aes", "esp-gcm"} and tokens and tokens[0].isdigit():
                _put(row, "key-bits", _number(tokens.pop(0)))
        elif token in ESP_HASH:
            _put(row, "integrity", token)
        else:
            _check(False)


class Projection:
    def __init__(self, profile):
        _check(profile in PROFILES)
        self.profile = profile
        self.config = {"profile": profile}
        self.headers = {}
        self.eos_header = False

    def _header(self, line, headers):
        for prefix, key in headers.items():
            if line.startswith(prefix + " "):
                tail = line.removeprefix(prefix + " ").split()
                _check(tail)
                row = {"name": _name(tail[0])}
                if key == "transform-set":
                    _check(len(tail) > 1)
                    _transforms(row, tail[1:])
                else:
                    _check(len(tail) == 1)
                identity = (key, tail[0])
                _check(identity not in self.headers)
                self.headers[identity] = row
                self.config.setdefault(key, []).append(row)
                return True
        return False

    def _lookup(self, line, headers):
        for prefix, key in headers.items():
            if line.startswith(prefix + " "):
                tail = line.removeprefix(prefix + " ").split()
                _check(tail and (key, tail[0]) in self.headers)
                return key, self.headers[(key, tail[0])]
        return None

    def consume(self, stmt):
        if self.profile == "eos":
            return self._eos(stmt)
        if not stmt.parents:
            if self.profile == "iosxe" and stmt.command.startswith("crypto ikev2 dpd "):
                _put(self.config, "dpd", _read_dpd(stmt.command.split()[3:]))
                return True
            return self._header(stmt.command, HEADERS)
        found = self._lookup(stmt.parents[0], HEADERS)
        if found is None:
            return False
        _check(len(stmt.parents) == 1)
        key, row = found
        words = stmt.command.split()
        if key == "ike-proposal":
            if len(words) >= 2 and words[0] in {"encryption", "integrity", "prf", "group"}:
                _put(
                    row,
                    words[0],
                    list(map(_number, words[1:])) if words[0] == "group" else words[1:],
                )
            else:
                _check(False)
        elif key == "ike-policy":
            match words:
                case ["proposal", name]:
                    row.setdefault("proposal", []).append(_name(name))
                case ["match", "fvrf", name]:
                    _put(row, "match-fvrf", _name(name))
                case ["match", "address", "local", address]:
                    _put(row, "match-local-address", ip(address))
                case _:
                    _check(False)
        elif key == "ike-profile":
            self._ike_profile(row, words)
        elif key == "transform-set":
            _check(len(words) == 2 and words[0] == "mode")
            _put(row, "mode", words[1])
        elif key == "ipsec-profile":
            self._ipsec_profile(row, words)
        else:
            _check(False)
        return True

    def _ike_profile(self, row, words):
        match words:
            case ["authentication", ("local" | "remote") as side, value]:
                _put(row, "authentication-" + side, value)
            case ["keyring", "local", name]:
                _put(row, "keyring-local", _name(name))
            case ["pki", "trustpoint", name]:
                _put(row, "trustpoint", _name(name))
            case ["lifetime", value]:
                _put(row, "lifetime", _number(value))
            case ["match", "fvrf", name]:
                _put(row, "match-fvrf", _name(name))
            case ["dpd", *timers] if self.profile == "iosxe":
                _put(row, "dpd", _read_dpd(timers))
            case ["identity", "local", "address", value] if self.profile == "iosxe":
                _put(row, "local-identity", {"address": ip(value)})
            case ["identity", "local", "fqdn", value] if self.profile == "iosxe":
                _put(row, "local-identity", {"fqdn": _dns_name(value)})
            case ["identity", "local", "dn"] if self.profile == "iosxe":
                _put(row, "local-identity", {"dn": True})
            case ["match", "identity", "remote", "fqdn", *parts] if self.profile == "iosxe":
                _check(len(parts) == 1 or (len(parts) == 2 and parts[0] == "domain"))
                kind = "fqdn" if len(parts) == 1 else "fqdn-domain"
                _put(row, "remote-identity", {"kind": kind, "fqdn": _dns_name(parts[-1])})
            case ["match", "identity", "remote", "any"]:
                _put(row, "remote-identity", {"kind": "any"})
            case ["match", "identity", "remote", "address", value, *rest]:
                identity = {"kind": "ipv4", "address": ip(value, family=4)}
                _check(len(rest) <= 1)
                if rest:
                    identity["mask"] = ip(rest[0], family=4)
                _put(row, "remote-identity", identity)
            case ["match", "certificate", name]:
                _put(row, "remote-identity", {"kind": "certificate", "name": _name(name)})
            case _:
                _check(False)

    def _ipsec_profile(self, row, words):
        match words:
            case ["set", "transform-set", *names] if names:
                _put(row, "transform", names)
            case ["set", "ikev2-profile", name]:
                _put(row, "ike-profile", _name(name))
            case ["set", "pfs", group] if group.startswith("group"):
                _put(row, "pfs-group", _number(group[5:]))
            case ["set", "security-association", "lifetime", "seconds", value]:
                _put(row, "sa-seconds", _number(value))
            case ["set", "security-association", "lifetime", "kilobytes", "disable"]:
                _put(row, "sa-volume-disabled", True)
            case ["set", "security-association", "lifetime", "kilobytes", value]:
                _put(row, "sa-kilobytes", _number(value))
            case ["set", "security-association", "replay", "window-size", value]:
                _put(row, "replay-window", _number(value))
            case _:
                _check(False)

    def _eos(self, stmt):
        root = "ip security"
        if not stmt.parents and stmt.command == root:
            _check(not self.eos_header)
            self.eos_header = True
            return True
        if not stmt.parents or stmt.parents[0] != root:
            return False
        _check(self.eos_header)
        if stmt.parents == (root,):
            if stmt.command == "encryption key-length aligned":
                _put(self.config, "key-length-aligned", True)
            else:
                _check(self._header(stmt.command, EOS_HEADERS))
            return True
        _check(len(stmt.parents) == 2)
        key, row = self._lookup(stmt.parents[1], EOS_HEADERS) or (None, None)
        words = stmt.command.split()
        if key == "eos-ike-policy":
            match words:
                case [("encryption" | "integrity" | "authentication") as field, value]:
                    _put(row, field, value)
                case [("dh-group" | "version") as field, value]:
                    _put(row, field, _number(value))
                case _:
                    _check(False)
        elif key == "eos-sa-policy":
            match words:
                case ["esp", ("encryption" | "integrity") as field, value]:
                    _put(row, field, value)
                case ["pfs", "dh-group", value]:
                    _put(row, "pfs-group", _number(value))
                case ["sa", "lifetime", value, *unit]:
                    _check(len(unit) <= 1)
                    _put(row, "lifetime", _number(value))
                    if unit:
                        _put(row, "lifetime-unit", unit[0])
                case _:
                    _check(False)
        elif key == "eos-ipsec-profile":
            match words:
                case [("ike-policy" | "sa-policy" | "mode" | "connection") as field, value]:
                    _put(row, field, value)
                case _:
                    _check(False)
        else:
            _check(False)
        return True

    def data(self):
        if len(self.config) == 1:
            _check(not self.eos_header)
            return None
        validate(self.config)
        return self.config


def _identity_line(identity):
    if identity["kind"] in {"fqdn", "fqdn-domain"}:
        prefix = "domain " if identity["kind"] == "fqdn-domain" else ""
        return "match identity remote fqdn " + prefix + identity["fqdn"]
    if identity["kind"] == "certificate":
        return "match certificate " + identity["name"]
    if identity["kind"] == "any":
        return "match identity remote any"
    return (
        "match identity remote address "
        + identity["address"]
        + (" " + identity["mask"] if "mask" in identity else "")
    )


def _lines(row, fields):
    for field, command in fields:
        if field in row:
            yield command + " " + str(row[field])


def _cisco_lines(data):
    if "dpd" in data:
        yield "crypto ikev2 " + _write_dpd(data["dpd"])
    for row in data.get("ike-proposal", []):
        yield "crypto ikev2 proposal " + row["name"]
        for key in ("encryption", "integrity", "prf", "group"):
            if key in row:
                yield " " + key + " " + " ".join(map(str, row[key]))
    for row in data.get("ike-policy", []):
        yield "crypto ikev2 policy " + row["name"]
        yield from _lines(
            row, [("match-fvrf", " match fvrf"), ("match-local-address", " match address local")]
        )
        for name in row["proposal"]:
            yield " proposal " + name
    for row in data.get("ike-profile", []):
        yield "crypto ikev2 profile " + row["name"]
        if "remote-identity" in row:
            yield " " + _identity_line(row["remote-identity"])
        if "local-identity" in row:
            kind, value = next(iter(row["local-identity"].items()))
            yield " identity local " + kind + ("" if kind == "dn" else " " + value)
        if "dpd" in row:
            yield " " + _write_dpd(row["dpd"])
        yield from _lines(
            row,
            [
                ("match-fvrf", " match fvrf"),
                ("authentication-local", " authentication local"),
                ("authentication-remote", " authentication remote"),
                ("keyring-local", " keyring local"),
                ("trustpoint", " pki trustpoint"),
                ("lifetime", " lifetime"),
            ],
        )
    for row in data.get("transform-set", []):
        header = "crypto ipsec transform-set " + row["name"]
        if "encryption" in row:
            header += " " + row["encryption"]
            if "key-bits" in row:
                header += f" {row['key-bits']}"
        if "integrity" in row:
            header += " " + row["integrity"]
        yield header
        yield from _lines(row, [("mode", " mode")])
    for row in data.get("ipsec-profile", []):
        yield "crypto ipsec profile " + row["name"]
        if "transform" in row:
            yield " set transform-set " + " ".join(row["transform"])
        if "pfs-group" in row:
            yield f" set pfs group{row['pfs-group']}"
        yield from _lines(
            row,
            [
                ("ike-profile", " set ikev2-profile"),
                ("sa-seconds", " set security-association lifetime seconds"),
                ("sa-kilobytes", " set security-association lifetime kilobytes"),
                ("replay-window", " set security-association replay window-size"),
            ],
        )
        if row.get("sa-volume-disabled"):
            yield " set security-association lifetime kilobytes disable"


def _eos_lines(data):
    yield "ip security"
    if data.get("key-length-aligned"):
        yield "   encryption key-length aligned"
    for row in data.get("eos-ike-policy", []):
        yield "   ike policy " + row["name"]
        yield from _lines(
            row,
            [
                (key, "      " + key)
                for key in ("encryption", "integrity", "dh-group", "authentication", "version")
            ],
        )
    for row in data.get("eos-sa-policy", []):
        yield "   sa policy " + row["name"]
        yield from _lines(
            row,
            [
                ("encryption", "      esp encryption"),
                ("integrity", "      esp integrity"),
                ("pfs-group", "      pfs dh-group"),
            ],
        )
        if "lifetime" in row:
            line = f"      sa lifetime {row['lifetime']}"
            if "lifetime-unit" in row:
                line += " " + row["lifetime-unit"]
            yield line
    for row in data.get("eos-ipsec-profile", []):
        yield "   profile " + row["name"]
        yield from _lines(
            row,
            [(key, "      " + key) for key in ("ike-policy", "sa-policy", "mode", "connection")],
        )


def render(profile, data):
    validate(data)
    _check(profile == data["profile"])
    commands = _eos_lines(data) if profile == "eos" else _cisco_lines(data)
    return "\n".join(commands) + "\n"


def issues(data):
    flags = {"ipsec-ike-peer-authentication-and-tunnel-review-required"}
    if "dpd" in data or any("dpd" in row for row in data.get("ike-profile", [])):
        flags.add("iosxe-ikev2-dead-peer-timers-and-failover-review-required")
    if any(
        row.get("remote-identity", {}).get("kind") == "fqdn-domain"
        for row in data.get("ike-profile", [])
    ):
        flags.add("iosxe-ikev2-remote-domain-scope-review-required")
    if data["profile"] == "iosxe_sdwan":
        flags.add("sdwan-ipsec-manager-preview-and-overlay-separation-review-required")
    if data.get("key-length-aligned"):
        flags.add("eos-ipsec-key-length-existing-session-reset-review-required")
        ike = {row["name"]: row.get("encryption") for row in data.get("eos-ike-policy", [])}
        sa = {row["name"]: row.get("encryption") for row in data.get("eos-sa-policy", [])}
        for row in data.get("eos-ipsec-profile", []):
            ike_cipher = ike.get(row.get("ike-policy"))
            sa_cipher = sa.get(row.get("sa-policy"))
            if ike_cipher and sa_cipher:
                allowed = {
                    "3des": {"3des", "null"},
                    "aes128": {"3des", "aes128", "aes128gcm64", "aes128gcm128", "null"},
                    "aes192": {"3des", "aes128", "aes128gcm64", "aes128gcm128", "null"},
                    "aes256": EOS_ESP_CIPHERS,
                }
                if sa_cipher not in allowed[ike_cipher]:
                    flags.add("eos-ipsec-incompatible-key-length-alignment")
    for row in data.get("transform-set", []):
        if "encryption" not in row:
            flags.add("ipsec-no-confidentiality-review-required")
        if "integrity" not in row and row.get("encryption") != "esp-gcm":
            flags.add("ipsec-integrity-unconfirmed-review-required")
    for row in [item for key in CISCO_LISTS | EOS_LISTS for item in data.get(key, [])]:
        algorithms = set()
        for field in ("encryption", "integrity", "prf"):
            if field in row:
                value = row[field]
                algorithms.update(value if isinstance(value, list) else [value])
        groups = set()
        for field in ("group", "dh-group", "pfs-group"):
            if field in row:
                value = row[field]
                groups.update(value if isinstance(value, list) else [value])
        if algorithms & {
            "md5",
            "sha",
            "sha1",
            "des",
            "3des",
            "esp-des",
            "esp-3des",
            "esp-md5-hmac",
            "esp-sha-hmac",
        } or groups & {1, 2, 5, 24}:
            flags.add("ipsec-legacy-cryptographic-suite-review-required")
        if algorithms & {"esp-null", "null"}:
            flags.add("ipsec-no-confidentiality-review-required")
    return flags
