"""Bounded non-secret VyOS webproxy policy and certificate-based IKEv2 RA."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError

PROFILES = {"vyos"}
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
MIME = re.compile(r"[A-Za-z0-9_.+-]+/[A-Za-z0-9_.+-]+")
DOMAIN = re.compile(
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?|[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+)"
)


def _fail(message="Invalid or unsupported VyOS edge service configuration"):
    raise ConfigError(message)


def _name(value, label="object name"):
    if not isinstance(value, str) or not NAME.fullmatch(value):
        _fail(f"Invalid VyOS {label}")
    return value


def _ip(value, family=None):
    if not isinstance(value, str) or "%" in value:
        _fail("Invalid VyOS address")
    try:
        parsed = ipaddress.ip_address(value)
    except (TypeError, ValueError):
        _fail("Invalid VyOS edge service address")
    if str(parsed) != value or (family and parsed.version != family):
        _fail("VyOS edge service address is noncanonical or wrong family")
    return parsed


def _prefix(value):
    if not isinstance(value, str) or "%" in value:
        _fail("Invalid VyOS network")
    try:
        parsed = ipaddress.ip_network(value, strict=True)
    except (TypeError, ValueError):
        _fail("VyOS remote-access pool must be a canonical network prefix")
    if str(parsed) != value:
        _fail("VyOS remote-access pool prefix is noncanonical")
    return parsed


def _pool_range(start, stop):
    first, last = _ip(start), _ip(stop)
    if first.version != last.version or int(first) > int(last):
        _fail("VyOS remote-access pool range must be ordered and use one address family")
    return first, last


def _port(value):
    if type(value) is not int or not 1 <= value <= 65535:
        _fail("VyOS webproxy port must be from 1 through 65535")


def _identity(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.:@-]{1,253}", value):
        _fail("Invalid VyOS IKEv2 local identity")
    return value


class Projection:
    def __init__(self, profile):
        if profile not in PROFILES:
            _fail("Edge service model requires VyOS")
        self.profile = profile
        self.proxy = {"listen-address": [], "domain-block": [], "reply-block-mime": []}
        self.pools = {}
        self.connections = {}

    def consume(self, stmt):
        f = stmt.fields
        if f[:3] == ("set", "service", "webproxy"):
            tail = f[3:]
            if len(tail) == 2 and tail[0] == "default-port":
                if "default-port" in self.proxy:
                    _fail("Duplicate VyOS webproxy default port")
                if not re.fullmatch(r"[1-9][0-9]{0,4}", tail[1]):
                    _fail("Malformed VyOS webproxy port")
                _port(int(tail[1]))
                self.proxy["default-port"] = int(tail[1])
                return True
            if len(tail) == 2 and tail[0] == "listen-address":
                address = str(_ip(tail[1]))
                if any(row["address"] == address for row in self.proxy["listen-address"]):
                    _fail("Repeated VyOS webproxy listen address")
                self.proxy["listen-address"].append({"address": address})
                return True
            if len(tail) == 3 and tail[0] == "listen-address" and tail[2] == "disable-transparent":
                row = self._listen(tail[1])
                if row.get("disable-transparent"):
                    _fail("Duplicate VyOS webproxy listen setting")
                row["disable-transparent"] = True
                return True
            if len(tail) == 4 and tail[0] == "listen-address" and tail[2] == "port":
                row = self._listen(tail[1])
                if "port" in row or not re.fullmatch(r"[1-9][0-9]{0,4}", tail[3]):
                    _fail("Duplicate or malformed VyOS webproxy listen port")
                _port(int(tail[3]))
                row["port"] = int(tail[3])
                return True
            if len(tail) == 2 and tail[0] == "domain-block":
                domain = tail[1].lower()
                if not DOMAIN.fullmatch(domain):
                    _fail("Invalid VyOS webproxy blocked domain")
                if domain in self.proxy["domain-block"]:
                    _fail("Repeated VyOS webproxy blocked domain")
                self.proxy["domain-block"].append(domain)
                return True
            if len(tail) == 2 and tail[0] == "reply-block-mime":
                if not MIME.fullmatch(tail[1]):
                    _fail("Invalid VyOS webproxy MIME type")
                if tail[1] in self.proxy["reply-block-mime"]:
                    _fail("Repeated VyOS webproxy MIME type")
                self.proxy["reply-block-mime"].append(tail[1])
                return True
            if any(word in tail for word in ("password", "secret", "private-key", "key")):
                _fail("Webproxy credentials and key material are outside the typed model")
            _fail("Unsupported VyOS webproxy command")

        if f[:4] == ("set", "vpn", "ipsec", "remote-access"):
            tail = f[4:]
            if any(word in tail for word in ("password", "secret", "private", "passphrase", "ppk")):
                _fail(
                    "IPsec remote-access secrets and private key material are outside the typed model"
                )
            if len(tail) >= 3 and tail[0] == "pool":
                name = _name(tail[1], "remote-access pool name")
                if tail[2] == "prefix" and len(tail) == 4:
                    row = self.pools.setdefault(name, {"name": name})
                    if "prefix" in row or "start" in row or "stop" in row:
                        _fail("Duplicate or mixed VyOS remote-access pool allocation")
                    prefix = _prefix(tail[3])
                    row["family"] = "ipv4" if prefix.version == 4 else "ipv6"
                    row["prefix"] = str(prefix)
                    return True
                if tail[2] == "range" and len(tail) == 5 and tail[3] in {"start", "stop"}:
                    row = self.pools.setdefault(name, {"name": name})
                    if "prefix" in row or tail[3] in row:
                        _fail("Duplicate or mixed VyOS remote-access pool allocation")
                    address = _ip(tail[4])
                    row[tail[3]] = str(address)
                    row.setdefault("family", f"ipv{address.version}")
                    return True
                if tail[2] == "name-server" and len(tail) == 4:
                    row = self.pools.setdefault(name, {"name": name})
                    address = str(_ip(tail[3]))
                    servers = row.setdefault("name-server", [])
                    if address in servers:
                        _fail("Repeated VyOS remote-access pool name server")
                    servers.append(address)
                    return True
            if len(tail) >= 4 and tail[0] == "connection":
                name = _name(tail[1], "remote-access connection name")
                row = self.connections.setdefault(name, {"name": name, "pool": []})
                path, value = tail[2:-1], tail[-1]
                if path == ("local-address",):
                    self._set(row, "local-address", str(_ip(value)))
                elif path == ("authentication", "local-id"):
                    self._set(row, "local-id", _identity(value))
                elif (
                    path in (("authentication", "server-mode"), ("authentication", "client-mode"))
                    and value == "x509"
                ):
                    self._set(row, path[1], value)
                elif path == ("authentication", "x509", "ca-certificate"):
                    refs = row.setdefault("ca-certificate", [])
                    ref = _name(value, "CA certificate reference")
                    if ref in refs:
                        _fail("Repeated VyOS remote-access CA reference")
                    refs.append(ref)
                elif path == ("authentication", "x509", "certificate"):
                    self._set(row, "certificate", _name(value, "certificate reference"))
                elif path == ("ike-group",):
                    self._set(row, "ike-group", _name(value, "IKE group reference"))
                elif path == ("esp-group",):
                    self._set(row, "esp-group", _name(value, "ESP group reference"))
                elif path == ("pool",):
                    ref = _name(value, "pool reference")
                    if ref in row["pool"]:
                        _fail("Repeated VyOS remote-access pool reference")
                    row["pool"].append(ref)
                else:
                    _fail("Unsupported VyOS remote-access command")
                return True
            _fail("Unsupported VyOS IPsec remote-access command")
        return False

    def _listen(self, value):
        address = str(_ip(value))
        for row in self.proxy["listen-address"]:
            if row["address"] == address:
                return row
        row = {"address": address}
        self.proxy["listen-address"].append(row)
        return row

    @staticmethod
    def _set(row, key, value):
        if key in row:
            _fail("Duplicate VyOS remote-access setting")
        row[key] = value

    def data(self):
        result = {"profile": self.profile}
        if any(
            (
                self.proxy["listen-address"],
                self.proxy["domain-block"],
                self.proxy["reply-block-mime"],
                "default-port" in self.proxy,
            )
        ):
            result["webproxy"] = self.proxy
        if self.pools or self.connections:
            remote = {"pool": list(self.pools.values())}
            if self.connections:
                remote["connection"] = list(self.connections.values())
            result["ipsec-remote-access"] = remote
        return result if len(result) > 1 else None


def validate(data):
    if (
        not isinstance(data, dict)
        or data.get("profile") != "vyos"
        or set(data) - {"profile", "webproxy", "ipsec-remote-access"}
    ):
        _fail("Unsupported VyOS edge service model")
    if "webproxy" in data:
        proxy = data["webproxy"]
        allowed = {"default-port", "listen-address", "domain-block", "reply-block-mime"}
        if not isinstance(proxy, dict) or set(proxy) - allowed or not any(proxy.values()):
            _fail("Unsupported VyOS webproxy model fields")
        if "default-port" in proxy:
            _port(proxy["default-port"])
        addresses = proxy.get("listen-address", [])
        if not isinstance(addresses, list):
            _fail("Invalid VyOS webproxy listen addresses")
        seen = set()
        for row in addresses:
            if not isinstance(row, dict) or set(row) - {"address", "port", "disable-transparent"}:
                _fail("Invalid VyOS webproxy listen row")
            address = str(_ip(row.get("address")))
            if address in seen:
                _fail("Repeated VyOS webproxy listen address")
            seen.add(address)
            if "port" in row:
                _port(row["port"])
            if "disable-transparent" in row and row["disable-transparent"] is not True:
                _fail("disable-transparent is a presence flag")
        domains = proxy.get("domain-block", [])
        if (
            not isinstance(domains, list)
            or any(not isinstance(x, str) or not DOMAIN.fullmatch(x) for x in domains)
            or len(domains) != len(set(domains))
        ):
            _fail("Invalid or duplicate VyOS webproxy blocked domain")
        mime = proxy.get("reply-block-mime", [])
        if (
            not isinstance(mime, list)
            or any(not isinstance(x, str) or not MIME.fullmatch(x) for x in mime)
            or len(mime) != len(set(mime))
        ):
            _fail("Invalid or duplicate VyOS webproxy MIME type")
    if "ipsec-remote-access" in data:
        remote = data["ipsec-remote-access"]
        if not isinstance(remote, dict) or set(remote) - {"pool", "connection"}:
            _fail("Unsupported VyOS remote-access model fields")
        if not isinstance(remote.get("pool"), list) or not remote["pool"]:
            _fail("At least one VyOS remote-access pool is required")
        if not isinstance(remote.get("connection", []), list):
            _fail("VyOS remote-access connections must be a list")
        pools = {}
        networks = {4: [], 6: []}
        for row in remote["pool"]:
            if (
                not isinstance(row, dict)
                or set(row) - {"name", "family", "prefix", "start", "stop", "name-server"}
                or not {"name", "family"} <= set(row)
                or set(row) & {"prefix", "start", "stop"} not in ({"prefix"}, {"start", "stop"})
            ):
                _fail("Invalid VyOS remote-access pool")
            name = _name(row["name"], "remote-access pool name")
            if "prefix" in row:
                prefix = _prefix(row["prefix"])
                family_num = prefix.version
                networks[family_num].append(
                    (int(prefix.network_address), int(prefix.broadcast_address), name)
                )
            else:
                first, last = _pool_range(row["start"], row["stop"])
                family_num = first.version
                networks[family_num].append((int(first), int(last), name))
            family = "ipv4" if family_num == 4 else "ipv6"
            if name in pools or row["family"] != family:
                _fail("Duplicate or wrong-family VyOS remote-access pool")
            pools[name] = family
            servers = row.get("name-server", [])
            if not isinstance(servers, list) or any(
                not isinstance(server, str) for server in servers
            ):
                _fail("Invalid VyOS remote-access pool name servers")
            if len(servers) != len(set(servers)):
                _fail("Invalid or duplicate VyOS remote-access pool name servers")
            for server in servers:
                _ip(server, family_num)
        for family_networks in networks.values():
            family_networks.sort()
            if any(a[1] >= b[0] for a, b in zip(family_networks, family_networks[1:])):
                _fail("Overlapping remote-access address pools")
        connections = set()
        for row in remote.get("connection", []):
            required = {
                "name",
                "local-address",
                "local-id",
                "server-mode",
                "ca-certificate",
                "certificate",
                "ike-group",
                "esp-group",
                "pool",
            }
            if (
                not isinstance(row, dict)
                or set(row) - {"client-mode"} != required
                or row["server-mode"] != "x509"
                or ("client-mode" in row and row["client-mode"] != "x509")
            ):
                _fail("Remote-access connection requires bounded x509 settings")
            name = _name(row["name"], "remote-access connection name")
            if name in connections:
                _fail("Repeated VyOS remote-access connection")
            connections.add(name)
            endpoint = _ip(row["local-address"])
            if (
                endpoint.is_multicast
                or endpoint.is_unspecified
                or str(endpoint) == "255.255.255.255"
            ):
                _fail("Remote-access local address must be a unicast endpoint")
            address = int(endpoint)
            if any(start <= address <= stop for start, stop, _ in networks[endpoint.version]):
                _fail("Remote-access pool overlaps a local endpoint")
            _identity(row["local-id"])
            _name(row["ike-group"], "IKE group reference")
            _name(row["esp-group"], "ESP group reference")
            _name(row["certificate"], "certificate reference")
            ca = row["ca-certificate"]
            if not isinstance(ca, list) or not ca:
                _fail("Remote-access x509 connection requires a CA reference")
            for ref in ca:
                _name(ref, "CA certificate reference")
            if len(ca) != len(set(ca)):
                _fail("Repeated CA certificate reference")
            refs = row["pool"]
            if (
                not isinstance(refs, list)
                or not refs
                or any(not isinstance(ref, str) for ref in refs)
            ):
                _fail("Remote-access connection requires unique pool references")
            if len(refs) != len(set(refs)):
                _fail("Remote-access connection requires unique pool references")
            families = set()
            for ref in refs:
                ref = _name(ref, "pool reference")
                if ref not in pools or pools[ref] in families:
                    _fail("Missing or duplicate-family remote-access pool reference")
                families.add(pools[ref])
    if "webproxy" not in data and "ipsec-remote-access" not in data:
        _fail("Empty VyOS edge services")


def render(profile, data):
    validate(data)
    if profile != data["profile"]:
        _fail("VyOS edge service data requires its source profile")
    lines = []
    proxy = data.get("webproxy")
    if proxy:
        if "default-port" in proxy:
            lines.append(f"set service webproxy default-port {proxy['default-port']}\n")
        for row in proxy.get("listen-address", []):
            base = f"set service webproxy listen-address {row['address']}"
            lines.append(base + "\n")
            if row.get("port"):
                lines.append(base + f" port {row['port']}\n")
            if row.get("disable-transparent"):
                lines.append(base + " disable-transparent\n")
        for domain in proxy.get("domain-block", []):
            lines.append(f"set service webproxy domain-block {domain}\n")
        for mime in proxy.get("reply-block-mime", []):
            lines.append(f"set service webproxy reply-block-mime {mime}\n")
    remote = data.get("ipsec-remote-access")
    if remote:
        for row in remote["pool"]:
            if "prefix" in row:
                lines.append(
                    f"set vpn ipsec remote-access pool {row['name']} prefix '{row['prefix']}'\n"
                )
            else:
                lines.append(
                    f"set vpn ipsec remote-access pool {row['name']} range start '{row['start']}'\n"
                )
                lines.append(
                    f"set vpn ipsec remote-access pool {row['name']} range stop '{row['stop']}'\n"
                )
            for server in row.get("name-server", []):
                lines.append(
                    f"set vpn ipsec remote-access pool {row['name']} name-server '{server}'\n"
                )
        for row in remote.get("connection", []):
            base = f"set vpn ipsec remote-access connection {row['name']}"
            lines.extend(
                [
                    base + f" authentication local-id '{row['local-id']}'\n",
                    base + " authentication server-mode 'x509'\n",
                ]
            )
            if "client-mode" in row:
                lines.append(base + " authentication client-mode 'x509'\n")
            for ca in row["ca-certificate"]:
                lines.append(base + f" authentication x509 ca-certificate '{ca}'\n")
            lines.extend(
                [
                    base + f" authentication x509 certificate '{row['certificate']}'\n",
                    base + f" esp-group '{row['esp-group']}'\n",
                    base + f" ike-group '{row['ike-group']}'\n",
                    base + f" local-address '{row['local-address']}'\n",
                ]
            )
            for pool in row["pool"]:
                lines.append(base + f" pool '{pool}'\n")
    return "".join(lines)
