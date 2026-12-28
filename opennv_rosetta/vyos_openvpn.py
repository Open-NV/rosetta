"""Bounded, non-secret VyOS OpenVPN interface projection.

The model supports typed interface and PKI object references only. It never
accepts inline keys, passwords, arbitrary OpenVPN options, or operational CLI.
"""

from __future__ import annotations

import ipaddress
import re
import shlex

from .model import ConfigError, text_value

PROFILES = {"vyos"}
_IFNAME = re.compile(r"vtun(?:0|[1-9][0-9]{0,5})")
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_FINGERPRINT = re.compile(r"[0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){31}")
# Deliberately omit the documented unencrypted and legacy 3DES choices.
_CIPHERS = {"aes128", "aes128gcm", "aes192", "aes192gcm", "aes256", "aes256gcm", "chacha20poly1305"}
_CIPHER_SINGLE = _CIPHERS - {"chacha20poly1305"}
_FIELDS = {
    "device-type",
    "description",
    "mode",
    "protocol",
    "local-host",
    "local-port",
    "remote-host",
    "remote-port",
    "local-address",
    "remote-address",
    "mtu",
    "persistent-tunnel",
    "cipher",
    "data-ciphers",
    "data-ciphers-fallback",
    "hash",
    "keep-alive",
    "tls",
    "server-subnet",
    "server-push-route",
    "server-topology",
    "server-max-connections",
    "reject-unconfigured-clients",
    "disable",
}


def _fail(message="Unsupported or malformed VyOS OpenVPN configuration"):
    raise ConfigError(message)


def _ip(value):
    if not isinstance(value, str):
        _fail("OpenVPN address must be a string")
    if "%" in value:
        _fail("Zone-scoped OpenVPN IP addresses are unsupported")
    try:
        parsed = ipaddress.ip_address(value)
    except ValueError:
        _fail("Invalid OpenVPN IP address")
    if str(parsed) != value:
        _fail("OpenVPN IP address must be canonical")
    return parsed


def _prefix(value):
    if not isinstance(value, str):
        _fail("OpenVPN network must be a string")
    try:
        parsed = ipaddress.ip_network(value, strict=True)
    except ValueError:
        _fail("OpenVPN network must be a canonical network prefix")
    if str(parsed) != value:
        _fail("OpenVPN network must be canonical")
    return parsed


def _number(value, low, high, label):
    if type(value) is not int or not low <= value <= high:
        _fail(f"{label} must be from {low} through {high}")


def _name(value, label="PKI reference"):
    if (
        not isinstance(value, str)
        or not _NAME.fullmatch(value)
        or re.fullmatch(r"[0-9A-Fa-f]{32,}", value)
    ):
        _fail(f"Invalid OpenVPN {label}")


def validate(data):
    if not isinstance(data, dict) or data.get("profile") != "vyos":
        _fail("VyOS OpenVPN requires the VyOS profile")
    if set(data) != {"profile", "interface"}:
        _fail("Unsupported VyOS OpenVPN model fields")
    rows = data["interface"]
    if not isinstance(rows, list) or not rows:
        _fail("VyOS OpenVPN requires at least one interface")
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) - (_FIELDS | {"name"}):
            _fail("Unsupported OpenVPN interface fields")
        if not {"name", "mode"} <= set(row):
            _fail("OpenVPN interface requires name and mode")
        name = row["name"]
        if not isinstance(name, str) or not _IFNAME.fullmatch(name) or name in seen:
            _fail("Invalid or duplicate OpenVPN interface name")
        seen.add(name)
        if row["mode"] not in {"site-to-site", "client", "server"}:
            _fail("Invalid OpenVPN mode")
        mode = row["mode"]
        if "device-type" in row and row["device-type"] not in {"tun", "tap"}:
            _fail("Invalid OpenVPN device type")
        if "description" in row:
            try:
                text_value(row["description"])
            except ConfigError:
                _fail("Invalid OpenVPN description")
            if len(row["description"]) > 200:
                _fail("OpenVPN description exceeds 200 characters")
        if "protocol" in row and row["protocol"] not in {"udp", "tcp-passive", "tcp-active"}:
            _fail("Invalid OpenVPN protocol")
        for field in ("local-host",):
            if field in row:
                _ip(row[field])
        if "local-port" in row:
            _number(row["local-port"], 1, 65535, "OpenVPN local port")
        if "remote-port" in row:
            _number(row["remote-port"], 1, 65535, "OpenVPN remote port")
        if "remote-host" in row:
            hosts = row["remote-host"]
            if not isinstance(hosts, list) or not hosts:
                _fail("OpenVPN remote-host must be a nonempty list")
            for host in hosts:
                if (
                    not isinstance(host, str)
                    or len(host) > 253
                    or re.fullmatch(r"[0-9.]+", host)
                    or not re.fullmatch(
                        r"(?=.{1,253}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)(?:\.(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?))*",
                        host,
                    )
                ):
                    try:
                        _ip(host)
                    except ConfigError:
                        _fail("Invalid OpenVPN remote host")
            if len(hosts) != len(set(hosts)):
                _fail("Duplicate OpenVPN remote host")
        if mode != "site-to-site" and {"local-address", "remote-address"} & row.keys():
            _fail("OpenVPN tunnel endpoint addresses require site-to-site mode")
        if mode == "server" and (
            row.get("protocol") == "tcp-active" or {"remote-port", "remote-host"} & row.keys()
        ):
            _fail("A server cannot initiate an OpenVPN client connection")
        if "local-address" in row:
            _ip(row["local-address"])
            if row.get("local-host") == row["local-address"]:
                _fail("OpenVPN tunnel and local endpoint addresses must differ")
        if "remote-address" in row:
            addresses = row["remote-address"]
            if not isinstance(addresses, list) or not addresses:
                _fail("OpenVPN remote-address must be a nonempty list")
            canonical = [str(_ip(value)) for value in addresses]
            if len(canonical) != len(set(canonical)):
                _fail("Duplicate OpenVPN remote tunnel address")
            if len(set(_ip(a).version for a in addresses)) != len(addresses):
                _fail("One remote tunnel address per address family is supported")
            if "local-address" in row and (
                len(addresses) != 1
                or _ip(row["local-address"]).version != _ip(addresses[0]).version
                or row["local-address"] == addresses[0]
            ):
                _fail(
                    "A numbered tunnel requires distinct local and remote addresses of the same family"
                )
        if "mtu" in row:
            _number(row["mtu"], 68, 16000, "OpenVPN MTU")
        for field in ("persistent-tunnel", "reject-unconfigured-clients", "disable"):
            if field in row and row[field] is not True:
                _fail(f"{field} is a valueless VyOS option")
        if "cipher" in row and row["cipher"] not in _CIPHER_SINGLE:
            _fail("Invalid OpenVPN cipher")
        if "data-ciphers-fallback" in row and row["data-ciphers-fallback"] not in _CIPHERS:
            _fail("Invalid OpenVPN data-ciphers fallback")
        if "data-ciphers" in row:
            values = row["data-ciphers"]
            if (
                not isinstance(values, list)
                or not values
                or any(value not in _CIPHERS for value in values)
            ):
                _fail("Invalid OpenVPN data-ciphers list")
            if len(values) != len(set(values)):
                _fail("Duplicate OpenVPN data cipher")
            if mode == "site-to-site":
                _fail("OpenVPN data-ciphers is incompatible with site-to-site mode")
        if "hash" in row and row["hash"] not in {"md5", "sha1", "sha256", "sha384", "sha512"}:
            _fail("Invalid OpenVPN hash")
        if "keep-alive" in row:
            keep = row["keep-alive"]
            if not isinstance(keep, dict) or set(keep) - {"interval", "failure-count"}:
                _fail("Invalid OpenVPN keep-alive object")
            if "interval" in keep:
                _number(keep["interval"], 0, 600, "OpenVPN keep-alive interval")
            if "failure-count" in keep:
                _number(keep["failure-count"], 0, 1000, "OpenVPN keep-alive failure count")
                if keep.get("interval", 0) and mode == "server" and keep["failure-count"] < 2:
                    _fail("OpenVPN server keep-alive requires at least two failures")
                if keep.get("interval", 0) * keep["failure-count"] > (
                    43200 if mode == "server" else 86400
                ):
                    _fail("OpenVPN keep-alive timeout is too large")
        if "tls" in row:
            tls = row["tls"]
            if not isinstance(tls, dict) or set(tls) - {
                "certificate",
                "ca-certificate",
                "dh-params",
                "auth-key",
                "crypt-key",
                "peer-fingerprint",
                "role",
                "tls-version-min",
            }:
                _fail("Invalid OpenVPN TLS object")
            for key in ("certificate", "dh-params", "auth-key", "crypt-key"):
                if key in tls:
                    _name(tls[key], key)
            if "ca-certificate" in tls:
                refs = tls["ca-certificate"]
                if not isinstance(refs, list) or not refs:
                    _fail("OpenVPN CA certificate references must be a nonempty list")
                for ref in refs:
                    _name(ref, "CA certificate reference")
                if len(refs) != len(set(refs)):
                    _fail("Duplicate OpenVPN CA certificate reference")
            if "peer-fingerprint" in tls:
                values = tls["peer-fingerprint"]
                if (
                    not isinstance(values, list)
                    or not values
                    or any(
                        not isinstance(value, str) or not _FINGERPRINT.fullmatch(value)
                        for value in values
                    )
                    or len(values) != len(set(values))
                ):
                    _fail("Invalid or duplicate OpenVPN SHA-256 peer fingerprint")
            if "role" in tls and tls["role"] not in {"active", "passive"}:
                _fail("Invalid OpenVPN TLS role")
            if "tls-version-min" in tls and tls["tls-version-min"] not in {
                "1.0",
                "1.1",
                "1.2",
                "1.3",
            }:
                _fail("Invalid minimum TLS version")
        if "server-subnet" in row:
            prefixes = row["server-subnet"]
            if mode != "server" or not isinstance(prefixes, list) or not prefixes:
                _fail("Server subnet is valid only as a nonempty server-mode list")
            canonical = [str(_prefix(value)) for value in prefixes]
            if len(canonical) != len(set(canonical)):
                _fail("Duplicate OpenVPN server subnet")
            networks = [_prefix(value) for value in prefixes]
            if len({net.version for net in networks}) != len(networks):
                _fail("OpenVPN accepts at most one server subnet per address family")
            for network in networks:
                if network.version == 4 and network.prefixlen > (
                    30 if row.get("device-type") == "tap" else 29
                ):
                    _fail("OpenVPN IPv4 server subnet is too small")
        if "server-push-route" in row:
            routes = row["server-push-route"]
            if mode != "server" or not isinstance(routes, list) or not routes:
                _fail("Server push routes require server mode and a nonempty list")
            canonical = [str(_prefix(value)) for value in routes]
            if len(canonical) != len(set(canonical)):
                _fail("Duplicate OpenVPN push route")
        if "server-topology" in row and (
            mode != "server" or row["server-topology"] not in {"subnet", "point-to-point", "net30"}
        ):
            _fail("Invalid OpenVPN server topology")
        if "server-max-connections" in row:
            if mode != "server":
                _fail("OpenVPN max-connections requires server mode")
            _number(row["server-max-connections"], 1, 4096, "OpenVPN max connections")
        if mode != "server" and any(
            field in row
            for field in (
                "server-subnet",
                "server-push-route",
                "server-topology",
                "server-max-connections",
                "reject-unconfigured-clients",
            )
        ):
            _fail("Server options cannot be used outside server mode")


class Projection:
    def __init__(self, profile):
        if profile not in PROFILES:
            _fail("VyOS OpenVPN is supported only for VyOS")
        self.profile = profile
        self.rows = {}

    def consume(self, stmt):
        fields = stmt.fields
        if not isinstance(fields, tuple) or not fields or fields[0] != "set":
            return False
        if fields[:2] != ("set", "interfaces") or len(fields) < 3 or fields[2] != "openvpn":
            return False
        if len(fields) < 5:
            _fail("Incomplete VyOS OpenVPN command")
        name = fields[3]
        if not _IFNAME.fullmatch(name):
            _fail("OpenVPN interface must be named vtunN")
        path = list(fields[4:])
        if any(
            token.lower() in {"password", "secret", "private-key", "inline", "key-data"}
            for token in path
        ):
            _fail("Inline OpenVPN credentials and private keys are prohibited")
        row = self.rows.setdefault(name, {"name": name})
        if not path:
            _fail("Unsupported or incomplete OpenVPN command")
        key, value = None, None
        if path == ["persistent-tunnel"]:
            key, value = "persistent-tunnel", True
        elif path == ["disable"]:
            key, value = "disable", True
        elif path == ["server", "reject-unconfigured-clients"]:
            key, value = "reject-unconfigured-clients", True
        elif (
            path[0] == "tls"
            and len(path) == 3
            and path[1]
            in {
                "certificate",
                "ca-certificate",
                "dh-params",
                "auth-key",
                "crypt-key",
                "role",
                "tls-version-min",
            }
        ):
            key, value = path[1], path[2]
            tls = row.setdefault("tls", {})
            if key == "ca-certificate":
                values = tls.setdefault(key, [])
                if value in values:
                    _fail("Duplicate OpenVPN CA certificate reference")
                values.append(value)
            else:
                if key in tls:
                    _fail("Duplicate OpenVPN TLS setting")
                tls[key] = value
            return True
        elif path[:2] == ["tls", "peer-fingerprint"] and len(path) == 3:
            values = row.setdefault("tls", {}).setdefault("peer-fingerprint", [])
            if path[2] in values:
                _fail("Duplicate OpenVPN peer fingerprint")
            values.append(path[2])
            return True
        elif path[:2] == ["keep-alive", "interval"] and len(path) == 3:
            keep = row.setdefault("keep-alive", {})
            key, value = "interval", self._integer(path[2])
            if key in keep:
                _fail("Duplicate OpenVPN keep-alive interval")
            keep[key] = value
            return True
        elif path[:2] == ["keep-alive", "failure-count"] and len(path) == 3:
            keep = row.setdefault("keep-alive", {})
            key, value = "failure-count", self._integer(path[2])
            if key in keep:
                _fail("Duplicate OpenVPN keep-alive failure count")
            keep[key] = value
            return True
        elif path[:2] == ["encryption", "cipher"] and len(path) == 3:
            key, value = "cipher", path[2]
        elif path[:2] == ["encryption", "data-ciphers-fallback"] and len(path) == 3:
            key, value = "data-ciphers-fallback", path[2]
        elif path[:2] == ["server", "topology"] and len(path) == 3:
            key, value = "server-topology", path[2]
        elif path[:2] == ["server", "max-connections"] and len(path) == 3:
            key, value = "server-max-connections", self._integer(path[2])
        elif path[:2] == ["encryption", "data-ciphers"] and len(path) == 3:
            values = row.setdefault("data-ciphers", [])
            if path[2] in values:
                _fail("Duplicate OpenVPN data cipher")
            values.append(path[2])
            return True
        elif path[:2] == ["server", "subnet"] and len(path) == 3:
            values = row.setdefault("server-subnet", [])
            if path[2] in values:
                _fail("Duplicate OpenVPN server subnet")
            values.append(path[2])
            return True
        elif path[:2] == ["server", "push-route"] and len(path) == 3:
            values = row.setdefault("server-push-route", [])
            if path[2] in values:
                _fail("Duplicate OpenVPN server push route")
            values.append(path[2])
            return True
        elif len(path) == 2:
            key, value = path
        else:
            _fail("Unsupported VyOS OpenVPN command")
        mapping = {
            "device-type": "device-type",
            "description": "description",
            "mode": "mode",
            "protocol": "protocol",
            "local-host": "local-host",
            "local-port": "local-port",
            "remote-port": "remote-port",
            "mtu": "mtu",
            "cipher": "cipher",
            "data-ciphers-fallback": "data-ciphers-fallback",
            "hash": "hash",
            "local-address": "local-address",
            "remote-address": "remote-address",
            "remote-host": "remote-host",
            "shared-secret-key": "shared-secret-key",
            "server-topology": "server-topology",
            "server-max-connections": "server-max-connections",
            "reject-unconfigured-clients": "reject-unconfigured-clients",
            "persistent-tunnel": "persistent-tunnel",
            "disable": "disable",
        }
        if key == "shared-secret-key":
            _fail("Deprecated shared-secret OpenVPN mode is not modeled")
        if key == "remote-host":
            values = row.setdefault("remote-host", [])
            if value in values:
                _fail("Duplicate OpenVPN remote host")
            values.append(value)
            return True
        if key not in mapping:
            _fail("Unsupported VyOS OpenVPN command")
        if key in {"local-port", "remote-port", "mtu"}:
            value = self._integer(value)
        if key == "remote-address":
            values = row.setdefault("remote-address", [])
            if value in values:
                _fail("Duplicate OpenVPN remote tunnel address")
            values.append(value)
            return True
        key = mapping[key]
        if key in row:
            _fail("Duplicate OpenVPN interface setting: " + key)
        row[key] = value
        return True

    @staticmethod
    def _integer(value):
        if not isinstance(value, str) or not re.fullmatch(r"0|[1-9][0-9]*", value):
            _fail("Invalid OpenVPN integer")
        return int(value)

    def data(self):
        if not self.rows:
            return None
        data = {"profile": self.profile, "interface": list(self.rows.values())}
        validate(data)
        return data


def interface_commands(profile, data):
    validate(data)
    if profile != data["profile"]:
        _fail("VyOS OpenVPN configuration cannot change profiles")
    result = {}
    for row in data["interface"]:
        name = row["name"]
        commands = []

        def add(path, value=None):
            command = "set interfaces openvpn " + name + " " + path
            if value is not None:
                command += " " + shlex.quote(str(value))
            commands.append(command)

        ordering = [
            "mode",
            "device-type",
            "description",
            "protocol",
            "local-host",
            "local-port",
            "remote-host",
            "remote-port",
            "local-address",
            "remote-address",
            "mtu",
            "persistent-tunnel",
            "cipher",
            "data-ciphers",
            "data-ciphers-fallback",
            "hash",
            "keep-alive",
            "tls",
            "server-subnet",
            "server-push-route",
            "server-topology",
            "server-max-connections",
            "reject-unconfigured-clients",
            "disable",
        ]
        for key in ordering:
            if key not in row:
                continue
            value = row[key]
            if key == "persistent-tunnel" or key in {"reject-unconfigured-clients", "disable"}:
                add(("server " if key == "reject-unconfigured-clients" else "") + key)
            elif key == "remote-host":
                for item in value:
                    add("remote-host", item)
            elif key == "remote-address":
                for item in value:
                    add("remote-address", item)
            elif key == "data-ciphers":
                for item in value:
                    add("encryption data-ciphers", item)
            elif key == "keep-alive":
                for subkey in ("interval", "failure-count"):
                    if subkey in value:
                        add("keep-alive " + subkey, value[subkey])
            elif key == "tls":
                for subkey in (
                    "certificate",
                    "ca-certificate",
                    "dh-params",
                    "auth-key",
                    "crypt-key",
                    "peer-fingerprint",
                    "role",
                    "tls-version-min",
                ):
                    if subkey not in value:
                        continue
                    subvalue = value[subkey]
                    values = (
                        subvalue if subkey in {"ca-certificate", "peer-fingerprint"} else [subvalue]
                    )
                    for item in values:
                        add("tls " + subkey, item)
            elif key in {"server-subnet", "server-push-route"}:
                for item in value:
                    add("server " + ("subnet" if key == "server-subnet" else "push-route"), item)
            else:
                paths = {
                    "device-type": "device-type",
                    "description": "description",
                    "mode": "mode",
                    "protocol": "protocol",
                    "local-host": "local-host",
                    "local-port": "local-port",
                    "remote-port": "remote-port",
                    "local-address": "local-address",
                    "mtu": "mtu",
                    "cipher": "encryption cipher",
                    "data-ciphers-fallback": "encryption data-ciphers-fallback",
                    "hash": "hash",
                    "server-topology": "server topology",
                    "server-max-connections": "server max-connections",
                }
                if key not in paths:
                    _fail("OpenVPN field has no native rendering path")
                add(paths[key], value)
        result[name] = commands
    return result


def render_definitions(profile, data):
    validate(data)
    if profile != data["profile"]:
        _fail("VyOS OpenVPN configuration cannot change profiles")
    return ""


def render(profile, data):
    return "".join(
        command + "\n"
        for commands in interface_commands(profile, data).values()
        for command in commands
    )
