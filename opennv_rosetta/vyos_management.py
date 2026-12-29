"""VyOS SSH service bindings, Ethernet IPv6 controls and router advertisements."""

import re

from . import pref64
from .model import ConfigError, ip

PROFILES = {"vyos"}
_FORWARDING = {"ip": "ipv4-forwarding-disabled", "ipv6": "ipv6-forwarding-disabled"}
_PORT = re.compile(r"eth(?:0|[1-9][0-9]{0,4})")
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,31}")
_MAX = 4294967295


def _check(condition):
    if not condition:
        raise ConfigError("Invalid or conflicting VyOS management or IPv6 setting")


def _number(value):
    _check(isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]{0,9}", value))
    return int(value)


def _put(row, key, value):
    _check(key not in row)
    row[key] = value


def _bounded(value, low, high):
    _check(type(value) is int and low <= value <= high)


def _lifetime(value, minimum):
    if value == "infinity":
        return _MAX
    _bounded(value, minimum, _MAX)
    return value


def _advertisement(row):
    _check(
        isinstance(row, dict)
        and row
        and set(row)
        <= {
            "interval-min",
            "interval-max",
            "default-lifetime",
            "advertised-prefix",
            "pref64-prefix",
        }
    )
    maximum = row.get("interval-max", 600)
    _bounded(maximum, 4, 1800)
    if "interval-min" in row:
        minimum = row["interval-min"]
        _bounded(minimum, 3, 1350)
        _check(4 * minimum <= 3 * maximum)
    if "default-lifetime" in row:
        lifetime = row["default-lifetime"]
        _bounded(lifetime, 0, 9000)
        _check(not lifetime or lifetime >= maximum)
    if "pref64-prefix" in row:
        prefixes = row["pref64-prefix"]
        _check(isinstance(prefixes, list) and prefixes)
        seen = set()
        for item in prefixes:
            _check(
                isinstance(item, dict)
                and "prefix" in item
                and set(item) <= {"prefix", "valid-lifetime"}
            )
            network = pref64.prefix(item["prefix"])
            _check(network == item["prefix"] and network not in seen)
            seen.add(network)
            if "valid-lifetime" in item:
                _bounded(item["valid-lifetime"], maximum, 65528)
    if "advertised-prefix" in row:
        prefixes = row["advertised-prefix"]
        _check(isinstance(prefixes, list) and prefixes)
        seen = set()
        for item in prefixes:
            _check(
                isinstance(item, dict)
                and "prefix" in item
                and set(item) <= {"prefix", "valid-lifetime", "preferred-lifetime"}
            )
            prefix = item["prefix"]
            _check(
                isinstance(prefix, str)
                and "/" in prefix
                and ip(prefix, "network", 6) == prefix
                and prefix not in seen
            )
            seen.add(prefix)
            valid = _lifetime(item.get("valid-lifetime", "infinity"), 1)
            if "preferred-lifetime" in item:
                _check(_lifetime(item["preferred-lifetime"], 0) <= valid)


def validate(data):
    _check(
        isinstance(data, dict)
        and data.get("profile") == "vyos"
        and len(data) > 1
        and set(data) <= {"profile", "ssh", "ipv6-port", *_FORWARDING.values()}
    )
    for key in _FORWARDING.values():
        if key in data:
            _check(data[key] is True)
    if "ssh" in data:
        ssh = data["ssh"]
        _check(
            isinstance(ssh, dict)
            and ssh
            and set(ssh) <= {"vrf", "listen-address", "disable-password-authentication"}
        )
        if "vrf" in ssh:
            _check(isinstance(ssh["vrf"], str) and _NAME.fullmatch(ssh["vrf"]))
        if "disable-password-authentication" in ssh:
            _check(ssh["disable-password-authentication"] is True)
        if "listen-address" in ssh:
            addresses = ssh["listen-address"]
            _check(
                isinstance(addresses, list)
                and addresses
                and all(isinstance(addr, str) and ip(addr) == addr for addr in addresses)
            )
            _check(len(set(addresses)) == len(addresses))
    if "ipv6-port" in data:
        ports = data["ipv6-port"]
        _check(isinstance(ports, list) and ports)
        seen = set()
        for row in ports:
            _check(
                isinstance(row, dict)
                and len(row) > 1
                and set(row) <= {"interface", "accept-dad", "autoconf", "router-advert"}
            )
            name = row.get("interface")
            _check(isinstance(name, str) and _PORT.fullmatch(name) and name not in seen)
            seen.add(name)
            if "accept-dad" in row:
                _bounded(row["accept-dad"], 0, 2)
            if "autoconf" in row:
                _check(row["autoconf"] is True)
            if "router-advert" in row:
                _advertisement(row["router-advert"])


def issues(data, device):
    checks = set()
    if any(key in data for key in _FORWARDING.values()):
        checks.add("vyos-forwarding-disabled-review-required")
    if ssh := data.get("ssh"):
        checks.add("vyos-ssh-listener-and-access-review-required")
        vrf = ssh.get("vrf")
        if vrf and not any(
            r["name"] == vrf
            for r in device.get("network-instances", {}).get("network-instance", [])
        ):
            checks.add("vyos-ssh-vrf-unverified")
        addresses = {
            value.split("/")[0]
            for r in device.get("interfaces", {}).get("interface", [])
            if r["config"].get("vrf") == vrf
            for value in r["config"].get("address", [])
        }
        if set(ssh.get("listen-address", [])) - addresses:
            checks.add("vyos-ssh-listener-ownership-unverified")
    if "ipv6-port" in data:
        checks.add("vyos-ipv6-discovery-and-link-review-required")
        for port in data["ipv6-port"]:
            for item in port.get("router-advert", {}).get("pref64-prefix", []):
                checks.add("pref64-release-router-advertisement-and-translation-review-required")
                if item.get("valid-lifetime", 0) % 8:
                    checks.add("pref64-eight-second-lifetime-encoding-review-required")
    return checks


class Projection:
    def __init__(self, profile):
        _check(profile == "vyos")
        self.config = {"profile": profile}
        self.ports = {}
        self.prefixes = {}
        self.declared = set()

    def _port(self, name):
        return self.ports.setdefault(name, {"interface": name})

    def consume(self, stmt):
        match stmt.fields:
            case ("set", "system", ("ip" | "ipv6") as protocol, "disable-forwarding"):
                _put(self.config, _FORWARDING[protocol], True)
            case ("set", "service", "ssh", "vrf", vrf):
                _put(self.config.setdefault("ssh", {}), "vrf", vrf)
            case ("set", "service", "ssh", "listen-address", value):
                self.config.setdefault("ssh", {}).setdefault("listen-address", []).append(ip(value))
            case ("set", "service", "ssh", "disable-password-authentication"):
                _put(self.config.setdefault("ssh", {}), "disable-password-authentication", True)
            case ("set", "interfaces", "ethernet", name, "ipv6", "accept-dad", value):
                _put(self._port(name), "accept-dad", _number(value))
            case ("set", "interfaces", "ethernet", name, "ipv6", "address", "autoconf"):
                _put(self._port(name), "autoconf", True)
            case ("set", "service", "router-advert", "interface", name, *parts):
                row = self._port(name).setdefault("router-advert", {})
                match parts:
                    case ["default-lifetime", value]:
                        _put(row, "default-lifetime", _number(value))
                    case ["interval", ("max" | "min") as key, value]:
                        _put(row, "interval-" + key, _number(value))
                    case [("prefix" | "nat64prefix") as kind, prefix, *rest]:
                        _check("/" in prefix)
                        nat64 = kind == "nat64prefix"
                        network = pref64.prefix(prefix) if nat64 else ip(prefix, "network", 6)
                        key = "pref64-prefix" if nat64 else "advertised-prefix"
                        identity = (name, key, network)
                        if identity not in self.prefixes:
                            entry = self.prefixes[identity] = {"prefix": network}
                            row.setdefault(key, []).append(entry)
                        if not rest:
                            _check(identity not in self.declared)
                            self.declared.add(identity)
                        else:
                            _check(
                                len(rest) == 2
                                and (
                                    rest[0] == "valid-lifetime"
                                    or (not nat64 and rest[0] == "preferred-lifetime")
                                )
                            )
                            _put(
                                self.prefixes[identity],
                                rest[0],
                                rest[1]
                                if not nat64 and rest[1] == "infinity"
                                else _number(rest[1]),
                            )
                    case _:
                        raise ConfigError("Unmodeled VyOS router advertisement command")
            case _:
                return False
        return True

    def data(self):
        if self.ports:
            self.config["ipv6-port"] = [self.ports[k] for k in sorted(self.ports)]
            for port in self.config["ipv6-port"]:
                for key in ("advertised-prefix", "pref64-prefix"):
                    port.get("router-advert", {}).get(key, []).sort(key=lambda row: row["prefix"])
        if len(self.config) == 1:
            return None
        validate(self.config)
        return self.config


def render(profile, data):
    _check(profile == "vyos")
    validate(data)
    lines = []
    for family, key in _FORWARDING.items():
        if key in data:
            lines.append(f"set system {family} disable-forwarding")
    if ssh := data.get("ssh"):
        if "vrf" in ssh:
            lines.append(f"set service ssh vrf {ssh['vrf']}")
        lines.extend(
            f"set service ssh listen-address {addr}" for addr in ssh.get("listen-address", [])
        )
        if ssh.get("disable-password-authentication"):
            lines.append("set service ssh disable-password-authentication")
    for port in data.get("ipv6-port", []):
        base = f"set interfaces ethernet {port['interface']} ipv6"
        if port.get("autoconf"):
            lines.append(base + " address autoconf")
        if "accept-dad" in port:
            lines.append(f"{base} accept-dad {port['accept-dad']}")
        if ra := port.get("router-advert"):
            service = f"set service router-advert interface {port['interface']}"
            for field, keyword in (
                ("default-lifetime", "default-lifetime"),
                ("interval-max", "interval max"),
                ("interval-min", "interval min"),
            ):
                if field in ra:
                    lines.append(f"{service} {keyword} {ra[field]}")
            for field, keyword in (
                ("advertised-prefix", "prefix"),
                ("pref64-prefix", "nat64prefix"),
            ):
                for item in ra.get(field, []):
                    base = f"{service} {keyword} {item['prefix']}"
                    if len(item) == 1:
                        lines.append(base)
                    for key in ("valid-lifetime", "preferred-lifetime"):
                        if key in item:
                            lines.append(f"{base} {key} {item[key]}")
    return "\n".join(lines) + "\n"
