"""Typed VyOS rolling IPoE local DHCP Ethernet subscriber subset."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError, ip

PROFILES = {"vyos"}
_INTERFACE = re.compile(r"eth(?:0|[1-9][0-9]{0,3})")
_POOL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_MAC = re.compile(r"[0-9a-f]{2}(?::[0-9a-f]{2}){5}")


def _fail(message="Invalid or unsupported VyOS IPoE configuration"):
    raise ConfigError(message)


def _once(row, key, value):
    if key in row:
        _fail("Duplicate IPoE setting")
    row[key] = value


def _interface(value):
    if not isinstance(value, str) or not _INTERFACE.fullmatch(value):
        _fail("Only physical VyOS Ethernet IPoE interfaces are modeled")


def _pool_name(value):
    if not isinstance(value, str) or not _POOL.fullmatch(value):
        _fail("Invalid IPoE IPv4 pool name")


_NON_SUBSCRIBER = tuple(
    ipaddress.IPv4Network(prefix) for prefix in ("0.0.0.0/8", "127.0.0.0/8", "224.0.0.0/3")
)


def _require_unicast(address):
    if any(address in reserved for reserved in _NON_SUBSCRIBER):
        _fail("IPoE requires a unicast subscriber or gateway address")


def _subscriber_network(value):
    network = ipaddress.IPv4Network(value)
    if any(network.overlaps(reserved) for reserved in _NON_SUBSCRIBER):
        _fail("IPoE address source must be within unicast space")
    return network


def _range(value):
    if not isinstance(value, str):
        _fail("Invalid IPoE IPv4 address range")
    if "/" in value:
        prefix = ip(value, "network", 4)
        if prefix != value:
            _fail("IPoE pool prefix must be canonical")
        return _subscriber_network(value)
    if "-" not in value:
        _fail(
            "IPoE pools model CIDR prefixes or explicit address ranges, not host-only range tokens"
        )
    parts = value.split("-")
    if len(parts) != 2 or any(ip(part, family=4) != part for part in parts):
        _fail("IPoE pool range endpoints must be IPv4 addresses")
    first, last = (ipaddress.IPv4Address(part) for part in parts)
    shared = ipaddress.IPv4Network(f"{first}/24", strict=False)
    _require_unicast(first)
    _require_unicast(last)
    if first > last or last not in shared:
        _fail("IPoE pool range endpoints must be ordered within one /24")
    return first, last


def validate(data):
    required = {"profile", "authentication-mode", "interface", "ipoe-client"}
    optional = {"client-ip-pool", "default-pool", "gateway-address"}
    if (
        not isinstance(data, dict)
        or not required <= set(data)
        or set(data) - required - optional
        or data.get("profile") != "vyos"
    ):
        _fail("Local IPoE authentication mode and core subscriber fields are required")
    if data["authentication-mode"] != "local":
        _fail("Only local IPoE authentication is modeled")
    for collection in ("interface", "ipoe-client"):
        if not isinstance(data[collection], list) or not data[collection]:
            _fail("Local IPoE requires interfaces and authorized clients")
    if "client-ip-pool" in data and (
        not isinstance(data["client-ip-pool"], list) or not data["client-ip-pool"]
    ):
        _fail("Invalid IPoE pool collection")
    if "gateway-address" in data and (
        not isinstance(data["gateway-address"], list) or not data["gateway-address"]
    ):
        _fail("Invalid IPoE gateway collection")
    interfaces = {}
    for row in data["interface"]:
        if (
            not isinstance(row, dict)
            or set(row) - {"name", "mode", "network", "start-session", "client-subnet"}
            or not {"name", "mode", "network", "start-session"} <= set(row)
        ):
            _fail("Invalid IPoE interface")
        _interface(row["name"])
        if (
            row["name"] in interfaces
            or row["mode"] != "l2"
            or row["network"] != "shared"
            or row["start-session"] != "dhcp"
        ):
            _fail("IPoE subset requires unique shared L2 Ethernet DHCP interfaces")
        interfaces[row["name"]] = row
        if (
            "client-subnet" in row
            and ip(row["client-subnet"], "network", 4) != row["client-subnet"]
        ):
            _fail("IPoE client subnet must be canonical IPv4 prefix")
        if "client-subnet" in row:
            _subscriber_network(row["client-subnet"])
    pools = {}
    all_ranges = []
    for row in data.get("client-ip-pool", []):
        if (
            not isinstance(row, dict)
            or set(row) != {"name", "range"}
            or not isinstance(row["range"], list)
            or not row["range"]
        ):
            _fail("Invalid IPoE pool")
        _pool_name(row["name"])
        if row["name"] in pools:
            _fail("Duplicate IPoE pool")
        ranges = []
        for value in row["range"]:
            parsed = _range(value)
            if value in ranges:
                _fail("Duplicate IPoE pool range")
            ranges.append(value)
            all_ranges.append(parsed)
        pools[row["name"]] = row
    for index, first in enumerate(all_ranges):
        for second in all_ranges[index + 1 :]:
            if _overlap(first, second):
                _fail("Overlapping IPoE pool ranges")
    if "default-pool" in data and data["default-pool"] is None:
        _fail("IPoE default-pool cannot be null")
    default_pool = data.get("default-pool")
    if default_pool is not None:
        _pool_name(default_pool)
        if default_pool not in pools:
            _fail("IPoE default pool must refer to a defined pool")
    elif "client-ip-pool" in data:
        _fail("IPoE client-ip-pool requires a default-pool")
    if default_pool is None and not all("client-subnet" in row for row in interfaces.values()):
        _fail("Without default-pool every IPoE interface requires client-subnet")
    gateways = []
    gateway_networks = []
    for value in data.get("gateway-address", []):
        if not isinstance(value, str) or ip(value, "interface", 4) != value:
            _fail("Invalid IPoE gateway prefix")
        address = ipaddress.IPv4Interface(value).ip
        network = ipaddress.IPv4Interface(value).network
        _require_unicast(address)
        if network.prefixlen < 31 and address in (
            network.network_address,
            network.broadcast_address,
        ):
            _fail("IPoE gateway must be a usable host in its configured subnet")
        if address in gateways or any(network.overlaps(old) for old in gateway_networks):
            _fail("Duplicate or overlapping IPoE gateway subnet")
        if any(_contains(bounds, address) for bounds in all_ranges):
            _fail("IPoE gateway address overlaps a client pool")
        gateways.append(address)
        gateway_networks.append(network)
    clients = set()
    addresses = set()
    for row in data["ipoe-client"]:
        allowed = {"interface", "mac", "ip-address", "rate-limit"}
        if not isinstance(row, dict) or not {"interface", "mac"} <= set(row) or set(row) - allowed:
            _fail("Invalid local IPoE client")
        _interface(row["interface"])
        if (
            row["interface"] not in interfaces
            or not isinstance(row["mac"], str)
            or not _MAC.fullmatch(row["mac"])
        ):
            _fail("IPoE client must refer to a listening Ethernet interface and valid MAC")
        mac = bytes.fromhex(row["mac"].replace(":", ""))
        if mac == bytes(6) or mac[0] & 1:
            _fail("IPoE client MAC must be a unicast nonzero address")
        normalized = row["mac"].lower()
        if (row["interface"], normalized) in clients:
            _fail("Duplicate IPoE interface/MAC authorization")
        clients.add((row["interface"], normalized))
        if "ip-address" in row:
            if ip(row["ip-address"], family=4) != row["ip-address"]:
                _fail("Invalid fixed IPoE client address")
            address = ipaddress.IPv4Address(row["ip-address"])
            _require_unicast(address)
            if (
                address in addresses
                or any(_contains(bounds, address) for bounds in all_ranges)
                or address in gateways
            ):
                _fail("Duplicate or overlapping fixed IPoE client address")
            addresses.add(address)
            subnet = interfaces[row["interface"]].get("client-subnet")
            if subnet:
                subnet_network = ipaddress.IPv4Network(subnet)
                reserved = {subnet_network.network_address, subnet_network.broadcast_address}
                if subnet_network.num_addresses > 2:
                    reserved.add(subnet_network.network_address + 1)
                if address not in subnet_network or address in reserved:
                    _fail(
                        "Fixed IPoE client address overlaps network, broadcast, or router address"
                    )
            matching_gateway = [network for network in gateway_networks if address in network]
            if gateway_networks and not matching_gateway:
                _fail("Fixed IPoE client address is outside configured gateway networks")
            if any(
                address in (network.network_address, network.broadcast_address)
                for network in matching_gateway
            ):
                _fail("Fixed IPoE client address is not usable on the gateway subnet")
        if "rate-limit" in row:
            rates = row["rate-limit"]
            if (
                not isinstance(rates, dict)
                or set(rates) != {"download", "upload"}
                or any(
                    type(rates[key]) is not int or not 1 <= rates[key] <= 4294967295
                    for key in rates
                )
            ):
                _fail("IPoE rate limit requires both download and upload in kbit/s")


def _contains(bounds, address):
    if isinstance(bounds, ipaddress.IPv4Network):
        return address in bounds
    return bounds[0] <= address <= bounds[1]


def _overlap(first, second):
    if isinstance(first, ipaddress.IPv4Network):
        first = (first.network_address, first.broadcast_address)
    if isinstance(second, ipaddress.IPv4Network):
        second = (second.network_address, second.broadcast_address)
    return not (first[1] < second[0] or second[1] < first[0])


def _rate(value):
    if not isinstance(value, str) or not re.fullmatch(r"[1-9][0-9]{0,9}", value):
        _fail("IPoE rate limit must be a positive integer kbit/s value")
    result = int(value)
    if result > 4294967295:
        _fail("IPoE rate limit is outside the documented range")
    return result


def _empty(profile):
    return {
        "profile": profile,
        "interface": [],
        "client-ip-pool": [],
        "gateway-address": [],
        "ipoe-client": [],
    }


class Projection:
    def __init__(self, profile):
        if profile not in PROFILES:
            _fail("Unsupported IPoE profile")
        self.config = _empty(profile)
        self.seen = set()

    def _client(self, interface, mac):
        normalized = mac.lower()
        for row in self.config["ipoe-client"]:
            if row["interface"] == interface and row["mac"].lower() == normalized:
                return row
        row = {"interface": interface, "mac": normalized}
        self.config["ipoe-client"].append(row)
        return row

    def consume(self, statement):
        fields = tuple(getattr(statement, "fields", ()))
        if fields[:3] == ("delete", "service", "ipoe-server"):
            _fail("IPoE delete statements are not modeled")
        if len(fields) < 3 or fields[:3] != ("set", "service", "ipoe-server"):
            return False
        if fields in self.seen:
            _fail("Duplicate IPoE statement")
        self.seen.add(fields)
        tail = fields[3:]
        if tail == ("authentication", "mode", "local"):
            _once(self.config, "authentication-mode", "local")
            return True
        if len(tail) == 3 and tail[:2] == ("authentication", "mode"):
            _fail("Only local IPoE authentication is modeled")
        if tail[:1] == ("interface",) and len(tail) >= 2:
            name = tail[1]
            _interface(name)
            row = next((x for x in self.config["interface"] if x["name"] == name), None)
            if row is None:
                row = {"name": name}
                self.config["interface"].append(row)
            if len(tail) == 2:
                return True
            if len(tail) == 4 and tail[2] in {"mode", "network", "start-session"}:
                _once(row, tail[2], tail[3])
                return True
            if len(tail) == 4 and tail[2] == "client-subnet":
                _once(row, "client-subnet", tail[3])
                return True
            _fail("Unsupported VyOS IPoE interface setting")
        if len(tail) >= 4 and tail[:2] == ("authentication", "interface"):
            if len(tail) not in (5, 7, 8) or tail[3] != "mac":
                _fail("Unsupported VyOS IPoE authentication setting")
            interface, mac = tail[2], tail[4]
            _interface(interface)
            if len(tail) == 5:
                self._client(interface, mac)
                return True
            if len(tail) == 7 and tail[5] == "ip-address":
                _once(self._client(interface, mac), "ip-address", tail[6])
                return True
            if len(tail) == 8 and tail[5:7] == ("rate-limit", "download"):
                client = self._client(interface, mac)
                _once(client.setdefault("rate-limit", {}), "download", _rate(tail[7]))
                return True
            if len(tail) == 8 and tail[5:7] == ("rate-limit", "upload"):
                client = self._client(interface, mac)
                _once(client.setdefault("rate-limit", {}), "upload", _rate(tail[7]))
                return True
            _fail("Unsupported VyOS IPoE local authentication setting")
        if len(tail) == 4 and tail[0] == "client-ip-pool" and tail[2] == "range":
            name, value = tail[1], tail[3]
            _pool_name(name)
            row = next((x for x in self.config["client-ip-pool"] if x["name"] == name), None)
            if row is None:
                row = {"name": name, "range": []}
                self.config["client-ip-pool"].append(row)
            if value in row["range"]:
                _fail("Duplicate IPoE pool range")
            row["range"].append(value)
            return True
        if len(tail) == 2 and tail[0] == "default-pool":
            if self.config.get("default-pool") is not None:
                _fail("Duplicate IPoE default pool")
            self.config["default-pool"] = tail[1]
            return True
        if len(tail) == 2 and tail[0] == "gateway-address":
            if tail[1] in self.config["gateway-address"]:
                _fail("Duplicate IPoE gateway address")
            self.config["gateway-address"].append(tail[1])
            return True
        _fail("Unsupported VyOS IPoE path")

    def data(self):
        if not self.seen:
            return None
        data = dict(self.config)
        if "authentication-mode" not in data and data["ipoe-client"]:
            # Rolling VyOS defaults authentication to local. Infer it only when
            # a real local MAC identity is present in the parsed configuration.
            data["authentication-mode"] = "local"
        for row in data["interface"]:
            row.setdefault("mode", "l2")
            row.setdefault("network", "shared")
            row.setdefault("start-session", "dhcp")
        if not data["client-ip-pool"]:
            data.pop("client-ip-pool")
        if not data["gateway-address"]:
            data.pop("gateway-address")
        validate(data)
        return data


def render(profile, data):
    if profile != "vyos":
        _fail("Unsupported IPoE profile")
    validate(data)
    lines = ["set service ipoe-server authentication mode local"]
    for row in data.get("client-ip-pool", []):
        for value in row["range"]:
            lines.append(f"set service ipoe-server client-ip-pool {row['name']} range {value}")
    if data.get("default-pool") is not None:
        lines.append(f"set service ipoe-server default-pool {data['default-pool']}")
    for value in data.get("gateway-address", []):
        lines.append(f"set service ipoe-server gateway-address {value}")
    for row in data["interface"]:
        base = f"set service ipoe-server interface {row['name']}"
        lines.extend(
            [
                f"{base} mode {row['mode']}",
                f"{base} network {row['network']}",
                f"{base} start-session {row['start-session']}",
            ]
        )
        if "client-subnet" in row:
            lines.append(f"{base} client-subnet {row['client-subnet']}")
    for row in data["ipoe-client"]:
        base = (
            f"set service ipoe-server authentication interface {row['interface']} mac {row['mac']}"
        )
        lines.append(base)
        if "ip-address" in row:
            lines.append(f"{base} ip-address {row['ip-address']}")
        if "rate-limit" in row:
            lines.append(f"{base} rate-limit download {row['rate-limit']['download']}")
            lines.append(f"{base} rate-limit upload {row['rate-limit']['upload']}")
    return "\n".join(lines) + "\n"
