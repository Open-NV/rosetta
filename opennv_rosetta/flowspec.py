"""BGP FlowSpec family activation. Rules and traffic actions are outside this model."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError
from .native import Statement
from .ospfv3 import interface_name

PROFILES = {"eos", "ios", "iosxe", "iosxr", "vyos"}
FAMILIES = ("ipv4", "ipv6")
AF = re.compile(r"address-family (ipv[46]) flowspec")
EOS_AF = re.compile(r"address-family flow-spec (ipv[46])")


def _fail():
    raise ConfigError("Invalid or unsupported FlowSpec configuration")


def _neighbor(value):
    if not isinstance(value, str) or "%" in value:
        _fail()
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        _fail()
    if address.is_multicast or address.is_unspecified or str(address) == "255.255.255.255":
        _fail()
    return str(address)


class Projection:
    def __init__(self, profile):
        self.profile = profile
        self.af = EOS_AF if profile == "eos" else AF
        self.families = {}
        self.interfaces = {}

    def add(self, family, peer="global"):
        if (family, peer) in self.families:
            _fail()
        self.families[family, peer] = {"family": family, "neighbor": peer}
        return True

    def consume(self, stmt: Statement):
        if self.profile == "vyos":
            f = stmt.fields
            if (
                len(f) >= 7
                and f[:4] == ("set", "protocols", "bgp", "neighbor")
                and f[5] == "address-family"
                and f[6].endswith("-flowspec")
            ):
                if len(f) != 7 or f[6] not in ("ipv4-flowspec", "ipv6-flowspec"):
                    _fail()
                return self.add(f[6][:4], _neighbor(f[4]))
            return False
        line, path = stmt.command, stmt.parents
        if self.profile == "eos" and line.startswith("flow-spec "):
            if (
                line != "flow-spec ipv4 ipv6"
                or len(path) != 1
                or not path[0].startswith("interface ")
            ):
                _fail()
            name = interface_name("eos", path[0][10:])
            if name in self.interfaces:
                _fail()
            self.interfaces[name] = {"name": name, "enabled": True}
            return True
        if line.startswith("address-family ") and ("flowspec" in line or "flow-spec" in line):
            family = self.af.fullmatch(line)
            if not family or not path or not re.fullmatch(r"router bgp [0-9]+", path[0]):
                _fail()
            if len(path) == 1:
                return self.add(family[1])
            if (
                self.profile == "iosxr"
                and len(path) == 2
                and (peer := re.fullmatch(r"neighbor (\S+)", path[1]))
            ):
                return self.add(family[1], _neighbor(peer[1]))
            _fail()
        if len(path) >= 2 and (family := self.af.fullmatch(path[1])):
            if (
                len(path) != 2
                or self.profile == "iosxr"
                or not re.fullmatch(r"router bgp [0-9]+", path[0])
            ):
                _fail()
            if peer := re.fullmatch(r"neighbor (\S+) activate", line):
                return self.add(family[1], _neighbor(peer[1]))
            if self.profile == "ios" and (
                peer := re.fullmatch(r"neighbor (\S+) route-reflector-client", line)
            ):
                address = _neighbor(peer[1])
                key = (family[1], address)
                row = self.families.get(key)
                if row is None or row.get("route-reflector-client"):
                    _fail()
                row["route-reflector-client"] = True
                return True
            _fail()
        return False

    def data(self):
        if not (self.families or self.interfaces):
            return None
        result = {"profile": self.profile}
        if self.families:
            result["address-family"] = list(self.families.values())
        if self.interfaces:
            result["interface"] = list(self.interfaces.values())
        validate(result)
        return result


def validate(data):
    if not isinstance(data, dict) or set(data) - {"profile", "address-family", "interface"}:
        _fail()
    profile = data.get("profile")
    if not isinstance(profile, str) or profile not in PROFILES:
        _fail()
    families = data.get("address-family", [])
    interfaces = data.get("interface", [])
    if (
        not isinstance(families, list)
        or not isinstance(interfaces, list)
        or not (families or interfaces)
    ):
        _fail()
    if profile != "eos" and "interface" in data:
        _fail()
    seen = set()
    for row in families:
        if (
            not isinstance(row, dict)
            or set(row)
            not in ({"family", "neighbor"}, {"family", "neighbor", "route-reflector-client"})
            or row["family"] not in FAMILIES
        ):
            _fail()
        family, peer = row["family"], row["neighbor"]
        if "route-reflector-client" in row and (
            profile != "ios" or peer == "global" or row["route-reflector-client"] is not True
        ):
            _fail()
        if peer == "global":
            if profile == "vyos":
                _fail()
        elif _neighbor(peer) != peer:
            _fail()
        if (family, peer) in seen:
            _fail()
        seen.add((family, peer))
    if profile in {"eos", "ios", "iosxe"} and any(
        (family, "global") not in seen for family, _ in seen
    ):
        _fail()
    if profile == "ios":
        globals_ = {family for family, peer in seen if peer == "global"}
        clients = {family for family, peer in seen if peer != "global"}
        if (
            not clients
            or globals_ != clients
            or any(
                row["neighbor"] != "global" and row.get("route-reflector-client") is not True
                for row in families
            )
        ):
            _fail()
    names = set()
    for row in interfaces:
        if (
            not isinstance(row, dict)
            or set(row) != {"name", "enabled"}
            or row["enabled"] is not True
        ):
            _fail()
        name = row["name"]
        if (
            not isinstance(name, str)
            or not re.fullmatch(r"Ethernet[0-9]+(?:/[0-9]+){0,3}", name)
            or name in names
        ):
            _fail()
        names.add(name)


def validate_device(data, device):
    validate(data)
    ports = {
        row["name"]: row["config"] for row in device.get("interfaces", {}).get("interface", [])
    }
    for row in data.get("interface", []):
        cfg = ports.get(row["name"])
        if (
            cfg is None
            or cfg.get("routed") is False
            or "mode" in cfg
            or "access-vlan" in cfg
            or "trunk-vlans" in cfg
        ):
            _fail()
    bgp = device.get("routing", {}).get("bgp", {})
    if data.get("address-family") and not bgp.get("config", {}).get("local-as"):
        _fail()
    if data["profile"] == "iosxr":
        owners = {
            peer["address"] for peer in bgp.get("neighbor", []) if "remote-as" in peer["config"]
        }
        if any(
            row["neighbor"] != "global" and row["neighbor"] not in owners
            for row in data["address-family"]
        ):
            _fail()
    if data["profile"] == "ios":
        bgp_cfg = bgp.get("config", {})
        local_as = bgp_cfg.get("local-as")
        neighbors = {peer["address"]: peer["config"] for peer in bgp.get("neighbor", [])}
        if not local_as:
            _fail()
        for row in data["address-family"]:
            if row["neighbor"] == "global":
                continue
            peer = neighbors.get(row["neighbor"])
            if peer is None or peer.get("remote-as") != local_as:
                _fail()


def cli_groups(profile, data):
    """Return lines for the process and, on XR, lines for each nested peer."""
    if not data:
        return [], {}
    if profile != data["profile"]:
        _fail()
    process, peers, groups = [], {}, {}
    for row in data.get("address-family", []):
        family, peer = row["family"], row["neighbor"]
        if profile == "iosxr":
            if peer == "global":
                process.append(f" address-family {family} flowspec")
            else:
                peers.setdefault(peer, []).append(f"  address-family {family} flowspec")
        else:
            group = groups.setdefault(family, [])
            if peer != "global":
                group.append(f"  neighbor {peer} activate")
                if profile == "ios":
                    group.append(f"  neighbor {peer} route-reflector-client")
    for family, activations in groups.items():
        process.append(
            f" address-family flow-spec {family}"
            if profile == "eos"
            else f" address-family {family} flowspec"
        )
        process.extend(activations)
        if profile in {"ios", "iosxe"}:
            process.append(" exit-address-family")
    return process, peers


def vyos_lines(data):
    for row in data["address-family"]:
        yield f"set protocols bgp neighbor {row['neighbor']} address-family {row['family']}-flowspec\n"
