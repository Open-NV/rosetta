"""Strict typed subset of VyOS VXLAN and BGP L2VPN-EVPN configuration."""

from __future__ import annotations

import ipaddress
import re

from .instances import validate_rd
from .model import ConfigError

PROFILES = {"vyos"}
_IFACE = re.compile(r"(?:eth|bond|vif|vlan|lo|enp|ens|br|vxlan)[A-Za-z0-9./_-]{0,31}")
_VXLAN = re.compile(r"vxlan(?:0|[1-9][0-9]{0,6})")


def _fail():
    raise ConfigError("Invalid VyOS VXLAN or EVPN configuration")


def _num(s, lo, hi):
    if not isinstance(s, str) or not s.isascii() or not re.fullmatch(r"0|[1-9][0-9]{0,8}", s):
        _fail()
    n = int(s)
    if not lo <= n <= hi:
        _fail()
    return n


def _address(value, multicast=False):
    if not isinstance(value, str) or "%" in value:
        _fail()
    try:
        addr = ipaddress.ip_address(value)
    except (TypeError, ValueError):
        _fail()
    if addr.is_unspecified or addr.is_loopback or addr.is_link_local:
        _fail()
    if addr.is_multicast != multicast:
        _fail()
    return str(addr)


def _prefix(value):
    if not isinstance(value, str) or "/" not in value or "%" in value:
        _fail()
    try:
        net = ipaddress.ip_interface(value)
    except (TypeError, ValueError):
        _fail()
    return str(net)


def _iface(value):
    if not isinstance(value, str) or not _IFACE.fullmatch(value):
        _fail()
    return value


def _rd_rt(value):
    if not isinstance(value, str):
        _fail()
    validate_rd(value)
    return value


def _get_vxlan(rows, name):
    row = next((r for r in rows if r["name"] == name), None)
    if row is None:
        row = {"name": name}
        rows.append(row)
    return row


def _put(row, key, value, multi=False):
    if multi:
        items = row.setdefault(key, [])
        if value in items:
            _fail()
        items.append(value)
    elif key in row:
        _fail()
    else:
        row[key] = value


class Projection:
    """Project VXLAN, EVPN VNI, VLAN mapping, and Ethernet uplink statements."""

    def __init__(self, profile: str):
        if profile != "vyos":
            _fail()
        self.config = {"profile": profile}
        self._seen: set[tuple] = set()

    def consume(self, statement) -> bool:
        fields = getattr(statement, "fields", ())
        if not fields or fields[0] != "set":
            return False
        f = tuple(fields)
        if f[:3] == ("set", "interfaces", "vxlan"):
            if len(f) < 5:
                _fail()
            name = _iface(f[3])
            row = _get_vxlan(self.config.setdefault("vxlan", []), name)
            tail = f[4:]
            if tail[0] == "address" and len(tail) == 2:
                _put(row, "address", _prefix(tail[1]), True)
            elif tail[0] == "vni" and len(tail) == 2:
                _put(row, "vni", _num(tail[1], 1, 16777215))
            elif tail[0] in {"remote", "source-address", "group"} and len(tail) == 2:
                key = tail[0]
                val = _address(tail[1], multicast=key == "group")
                _put(row, key, val, multi=key == "remote")
            elif tail[0] == "source-interface" and len(tail) == 2:
                _put(row, "source-interface", _iface(tail[1]))
            elif tail[0] == "port" and len(tail) == 2:
                _put(row, "port", _num(tail[1], 1, 65535))
            elif tail[0] == "mtu" and len(tail) == 2:
                _put(row, "mtu", _num(tail[1], 68, 65535))
            elif tail == ("parameters", "external"):
                _put(row, "external", True)
            elif tail == ("parameters", "neighbor-suppress"):
                _put(row, "neighbor-suppress", True)
            elif tail[:1] == ("vlan-to-vni",) and len(tail) == 4 and tail[2] == "vni":
                mappings = row.setdefault("vlan-to-vni", [])
                vlan, vni = _num(tail[1], 1, 4094), _num(tail[3], 1, 16777215)
                if any(m["vlan"] == vlan or m["vni"] == vni for m in mappings):
                    _fail()
                mappings.append({"vlan": vlan, "vni": vni})
            else:
                _fail()
            return True
        if f[:3] == ("set", "interfaces", "bridge"):
            if len(f) > 4 and f[4] == "member":
                if len(f) != 7 or f[5] != "interface":
                    _fail()
                bridge, member = _iface(f[3]), _iface(f[6])
                if not member.startswith("vxlan"):
                    return False
                rows = self.config.setdefault("bridge", [])
                row = next((r for r in rows if r["name"] == bridge), None)
                if row is None:
                    row = {"name": bridge, "member": []}
                    rows.append(row)
                if member in row["member"]:
                    _fail()
                row["member"].append(member)
                return True
            return False
        if f[:5] == ("set", "interfaces", "ethernet", f[3] if len(f) > 3 else "", "evpn"):
            if len(f) == 6 and f[5] == "uplink":
                uplinks = self.config.setdefault("uplink", [])
                iface = _iface(f[3])
                if iface in uplinks:
                    _fail()
                uplinks.append(iface)
                return True
            _fail()
        prefix = ("set", "protocols", "bgp", "address-family", "l2vpn-evpn")
        if f[:5] == prefix:
            tail = f[5:]
            evpn = self.config.setdefault("evpn", {})
            if tail in {
                ("advertise-all-vni",),
                ("flooding", "head-end-replication"),
                ("flooding", "disable"),
                ("advertise-svi-ip",),
                ("advertise-default-gw",),
            }:
                key = {
                    ("flooding", "head-end-replication"): "head-end-replication",
                    ("flooding", "disable"): "flooding-disable",
                }.get(tail, tail[0])
                _put(evpn, key, True)
                return True
            if len(tail) >= 4 and tail[0] == "vni":
                vni = _num(tail[1], 1, 16777215)
                row = next((r for r in evpn.setdefault("vni", []) if r["id"] == vni), None)
                if row is None:
                    row = {"id": vni}
                    evpn["vni"].append(row)
                if len(tail) == 4 and tail[2] == "rd":
                    _put(row, "rd", _rd_rt(tail[3]))
                elif len(tail) == 5 and tail[2:4] == ("route-target", "import"):
                    _put(row, "route-target-import", _rd_rt(tail[4]), True)
                elif len(tail) == 5 and tail[2:4] == ("route-target", "export"):
                    _put(row, "route-target-export", _rd_rt(tail[4]), True)
                elif len(tail) == 5 and tail[2:4] == ("route-target", "both"):
                    _put(row, "route-target-import", _rd_rt(tail[4]), True)
                    _put(row, "route-target-export", _rd_rt(tail[4]), True)
                else:
                    _fail()
                return True
            _fail()
        return False

    def data(self):
        if len(self.config) == 1:
            return None
        validate(self.config)
        return self.config


def validate(data):
    if (
        not isinstance(data, dict)
        or data.get("profile") != "vyos"
        or set(data) - {"profile", "vxlan", "evpn", "uplink", "bridge"}
    ):
        _fail()
    names, vnis = set(), set()
    for row in data.get("vxlan", []):
        if not isinstance(row, dict) or set(row) - {
            "name",
            "vni",
            "source-address",
            "source-interface",
            "remote",
            "group",
            "address",
            "port",
            "mtu",
            "external",
            "neighbor-suppress",
            "vlan-to-vni",
        }:
            _fail()
        name = _iface(row.get("name"))
        if not _VXLAN.fullmatch(name) or name in names or len(row) == 1:
            _fail()
        names.add(name)
        if "group" in row and "remote" in row:
            _fail()
        if "vlan-to-vni" in row and (not row.get("external") or "vni" in row):
            _fail()
        if row.get("source-interface") == name:
            _fail()
        endpoints = [row[key] for key in ("source-address", "group") if key in row]
        endpoints.extend(row.get("remote", []))
        if (
            len(
                {
                    ipaddress.ip_address(
                        _address(value, multicast=value == row.get("group"))
                    ).version
                    for value in endpoints
                }
            )
            > 1
        ):
            _fail()
        if "vni" in row:
            if not (type(row["vni"]) is int and 1 <= row["vni"] <= 16777215) or row["vni"] in vnis:
                _fail()
            vnis.add(row["vni"])
        if "source-address" in row:
            if _address(row["source-address"]) != row["source-address"]:
                _fail()
        if "source-interface" in row:
            _iface(row["source-interface"])
        for key in ("remote", "address"):
            if key in row and (not isinstance(row[key], list) or not row[key]):
                _fail()
            if key == "remote" and key in row:
                if len(row[key]) != len(set(row[key])):
                    _fail()
                for val in row[key]:
                    if _address(val) != val:
                        _fail()
            elif key == "address" and key in row:
                for val in row[key]:
                    if _prefix(val) != val:
                        _fail()
        if "group" in row and _address(row["group"], multicast=True) != row["group"]:
            _fail()
        for key, lo, hi in (("port", 1, 65535), ("mtu", 68, 65535)):
            if key in row and (type(row[key]) is not int or not lo <= row[key] <= hi):
                _fail()
        for key in ("external", "neighbor-suppress"):
            if key in row and row[key] is not True:
                _fail()
        if "vlan-to-vni" in row:
            pairs, mapped_vnis = set(), set()
            if not isinstance(row["vlan-to-vni"], list) or not row["vlan-to-vni"]:
                _fail()
            for m in row["vlan-to-vni"]:
                if not isinstance(m, dict) or set(m) != {"vlan", "vni"}:
                    _fail()
                if (
                    type(m["vlan"]) is not int
                    or not 1 <= m["vlan"] <= 4094
                    or type(m["vni"]) is not int
                    or not 1 <= m["vni"] <= 16777215
                ):
                    _fail()
                if m["vlan"] in pairs or m["vni"] in mapped_vnis:
                    _fail()
                pairs.add(m["vlan"])
                mapped_vnis.add(m["vni"])
    evpn = data.get("evpn")
    if evpn is not None:
        if not isinstance(evpn, dict) or set(evpn) - {
            "advertise-all-vni",
            "head-end-replication",
            "flooding-disable",
            "advertise-svi-ip",
            "advertise-default-gw",
            "vni",
        }:
            _fail()
        if not evpn or ("head-end-replication" in evpn and "flooding-disable" in evpn):
            _fail()
        for key in set(evpn) - {"vni"}:
            if evpn[key] is not True:
                _fail()
        seen = set()
        for row in evpn.get("vni", []):
            if not isinstance(row, dict) or set(row) - {
                "id",
                "rd",
                "route-target-import",
                "route-target-export",
            }:
                _fail()
            ident = row.get("id")
            if type(ident) is not int or not 1 <= ident <= 16777215 or ident in seen:
                _fail()
            seen.add(ident)
            if "rd" in row and _rd_rt(row["rd"]) != row["rd"]:
                _fail()
            for key in ("route-target-import", "route-target-export"):
                if key in row:
                    if (
                        not isinstance(row[key], list)
                        or not row[key]
                        or len(row[key]) != len(set(row[key]))
                    ):
                        _fail()
                    for rt in row[key]:
                        _rd_rt(rt)
            if not {"rd", "route-target-import", "route-target-export"} <= row.keys():
                _fail()
    uplinks = data.get("uplink", [])
    if not isinstance(uplinks, list) or len(uplinks) != len(set(uplinks)):
        _fail()
    for name in uplinks:
        if not re.fullmatch(r"eth[0-9]{1,6}", _iface(name)):
            _fail()
    bridges = data.get("bridge", [])
    if not isinstance(bridges, list):
        _fail()
    seen_bridges = set()
    attached = set()
    for row in bridges:
        if not isinstance(row, dict) or set(row) != {"name", "member"}:
            _fail()
        name = _iface(row["name"])
        if (
            not re.fullmatch(r"br[0-9]{1,6}", name)
            or name in seen_bridges
            or not isinstance(row["member"], list)
            or not row["member"]
            or len(row["member"]) != len(set(row["member"]))
        ):
            _fail()
        seen_bridges.add(name)
        for member in row["member"]:
            _iface(member)
            if not _VXLAN.fullmatch(member) or member in attached:
                _fail()
            attached.add(member)
    return data


def render(profile, data):
    if profile != "vyos":
        _fail()
    validate(data)
    lines = []
    for row in sorted(data.get("vxlan", []), key=lambda r: r["name"]):
        n = row["name"]
        for key in ("vni", "source-address", "source-interface", "group", "port", "mtu"):
            if key in row:
                lines.append(f"set interfaces vxlan {n} {key} {row[key]}")
        for val in sorted(row.get("remote", [])):
            lines.append(f"set interfaces vxlan {n} remote {val}")
        for val in sorted(row.get("address", [])):
            lines.append(f"set interfaces vxlan {n} address {val}")
        for key in ("external", "neighbor-suppress"):
            if row.get(key):
                lines.append(f"set interfaces vxlan {n} parameters {key}")
        for m in sorted(row.get("vlan-to-vni", []), key=lambda x: x["vlan"]):
            lines.append(f"set interfaces vxlan {n} vlan-to-vni {m['vlan']} vni {m['vni']}")
    for name in sorted(data.get("uplink", [])):
        lines.append(f"set interfaces ethernet {name} evpn uplink")
    for row in sorted(data.get("bridge", []), key=lambda r: r["name"]):
        for member in sorted(row["member"]):
            lines.append(f"set interfaces bridge {row['name']} member interface {member}")
    e = data.get("evpn", {})
    for key in (
        "advertise-all-vni",
        "head-end-replication",
        "flooding-disable",
        "advertise-svi-ip",
        "advertise-default-gw",
    ):
        if e.get(key):
            path = (
                "flooding head-end-replication"
                if key == "head-end-replication"
                else "flooding disable"
                if key == "flooding-disable"
                else key
            )
            lines.append(f"set protocols bgp address-family l2vpn-evpn {path}")
    for row in sorted(e.get("vni", []), key=lambda x: x["id"]):
        base = f"set protocols bgp address-family l2vpn-evpn vni {row['id']}"
        lines.append(f"{base} rd {row['rd']}")
        for rt in sorted(row["route-target-import"]):
            lines.append(f"{base} route-target import {rt}")
        for rt in sorted(row["route-target-export"]):
            lines.append(f"{base} route-target export {rt}")
    return "\n".join(lines) + ("\n" if lines else "")
