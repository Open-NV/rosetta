"""Typed IOS XR EVPN EVI, ESI, and bridge-domain VNI subset."""

from __future__ import annotations

import ipaddress
import re
from bisect import bisect_right

from . import xr_etree
from .model import ConfigError
from .native import Statement

PROFILES = {"iosxr"}
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,31}\Z")
_EVI = re.compile(r"[1-9][0-9]{0,4}\Z")
_VNI = re.compile(r"[1-9][0-9]{0,7}\Z")
_BUNDLE = re.compile(r"Bundle-Ether[1-9][0-9]{0,4}\Z", re.IGNORECASE)
_NVE = re.compile(r"nve ([1-9][0-9]{0,4})\Z", re.IGNORECASE)
_NVE_INTERFACE = re.compile(r"interface (nve [1-9][0-9]{0,4})\Z", re.IGNORECASE)
_LOOPBACK = re.compile(r"Loopback(0|[1-9][0-9]{0,8})\Z", re.IGNORECASE)
_ESI = re.compile(r"(?:[0-9a-fA-F]{2}\.){8}[0-9a-fA-F]{2}\Z")
_ES_RT = re.compile(r"[0-9a-fA-F]{4}(?:\.[0-9a-fA-F]{4}){2}\Z")
_RT = re.compile(r"(?:(?:[0-9]{1,10})|(?:[0-9]{1,3}\.){3}[0-9]{1,3}):[0-9]{1,10}\Z")


def _require(ok: bool) -> None:
    if not ok:
        raise ConfigError("Invalid or ambiguous IOS XR EVPN configuration")


def _evi(value: str) -> int:
    _require(isinstance(value, str) and _EVI.fullmatch(value) is not None)
    number = int(value)
    _require(number <= 65534)
    return number


def _vni(value: str) -> int:
    _require(isinstance(value, str) and _VNI.fullmatch(value) is not None)
    number = int(value)
    _require(number <= 16777215)
    return number


def _rt(value: str) -> str:
    _require(isinstance(value, str) and _RT.fullmatch(value) is not None)
    left, right = value.split(":", 1)
    if "." in left:
        try:
            address = ipaddress.IPv4Address(left)
        except ipaddress.AddressValueError as exc:
            raise ConfigError("Invalid IOS XR EVPN route target") from exc
        _require(not (address.is_multicast or address.is_unspecified))
    else:
        _require(int(left) <= 4294967295)
    _require(int(right) <= 4294967295)
    return value


def _es_rt(value: str) -> str:
    _require(isinstance(value, str) and _ES_RT.fullmatch(value) is not None)
    return value.lower()


def _once(row: dict, key: str, value) -> None:
    _require(key not in row)
    row[key] = value


def _multicast(value: str) -> int:
    _require(isinstance(value, str))
    try:
        address = ipaddress.IPv4Address(value)
    except ipaddress.AddressValueError as exc:
        raise ConfigError("Invalid IOS XR VXLAN multicast group") from exc
    _require(address.is_multicast and address not in ipaddress.IPv4Network("224.0.0.0/24"))
    return int(address)


def _member_ranges(member: dict) -> tuple[int, int, int, int]:
    """Keep the range as configured. IOS XR edits the complete interval as a unit."""
    _require(
        isinstance(member, dict)
        and {"id", "multicast-group"}
        <= set(member)
        <= {"id", "end-id", "multicast-group", "end-multicast-group"}
    )
    start = member["id"]
    end = member.get("end-id", start)
    _require(type(start) is int and type(end) is int and 1 <= start <= end <= 16777215)
    if "end-id" in member:
        _require(end > start)
    first_group = last_group = _multicast(member["multicast-group"])
    if member.get("end-multicast-group") == "0.0.0.0":
        # The ASR 9000 guide prints this suffix on single-VNI examples.
        # It is not a second multicast address.
        _require(start == end)
    elif "end-multicast-group" in member:
        last_group = _multicast(member["end-multicast-group"])
        _require(last_group - first_group == end - start > 0)
    return start, end, first_group, last_group


def validate(data: dict) -> None:
    _require(isinstance(data, dict) and data.get("profile") == "iosxr")
    _require(
        set(data) <= {"profile", "evi", "ethernet-segment", "bridge-association", "nve-interface"}
        and len(data) > 1
    )
    evis = set()
    for row in data.get("evi", []):
        _require(
            isinstance(row, dict)
            and set(row)
            <= {
                "id",
                "bgp",
                "route-target-import",
                "route-target-export",
                "advertise-mac",
                "etree-role",
                "control-word-disable",
            }
        )
        evi = row.get("id")
        _require(type(evi) is int and 1 <= evi <= 65534 and evi not in evis)
        evis.add(evi)
        _require(
            row.get("bgp", False) is True
            or not (row.get("route-target-import") or row.get("route-target-export"))
        )
        for key in ("route-target-import", "route-target-export"):
            targets = row.get(key, [])
            _require(isinstance(targets, list) and len(targets) == len(set(targets)))
            for target in targets:
                _rt(target)
        if "etree-role" in row:
            _require(row["etree-role"] in ("leaf", "rt-leaf"))
        for flag in ("bgp", "advertise-mac", "control-word-disable"):
            _require(flag not in row or row[flag] is True)
    used_interfaces = set()
    used_esis = set()
    for row in data.get("ethernet-segment", []):
        _require(
            isinstance(row, dict)
            and set(row) <= {"interface", "identifier", "load-balancing-mode", "bgp-route-target"}
        )
        _require({"interface", "identifier", "bgp-route-target"} <= set(row))
        interface, identifier, target = row["interface"], row["identifier"], row["bgp-route-target"]
        _require(isinstance(interface, str) and _BUNDLE.fullmatch(interface) is not None)
        _require(isinstance(identifier, str) and _ESI.fullmatch(identifier) is not None)
        _require(any(int(octet, 16) for octet in identifier.split(".")))
        _require(isinstance(target, str))
        _es_rt(target)
        _require(interface.lower() not in used_interfaces and identifier.lower() not in used_esis)
        used_interfaces.add(interface.lower())
        used_esis.add(identifier.lower())
        if "load-balancing-mode" in row:
            _require(row["load-balancing-mode"] == "single-active")
    nve_names = set()
    nve_sources = set()
    nve_vnis = []
    nve_groups = []
    for row in data.get("nve-interface", []):
        _require(
            isinstance(row, dict)
            and set(row) <= {"name", "source-interface", "overlay-encapsulation", "member-vni"}
        )
        _require({"name", "source-interface", "member-vni"} <= set(row))
        name, source = row["name"], row["source-interface"]
        _require(isinstance(name, str) and _NVE.fullmatch(name) is not None)
        _require(isinstance(source, str) and _LOOPBACK.fullmatch(source) is not None)
        _require(name.lower() not in nve_names and source.lower() not in nve_sources)
        nve_names.add(name.lower())
        nve_sources.add(source.lower())
        if "overlay-encapsulation" in row:
            _require(row["overlay-encapsulation"] == "vxlan")
        members = row["member-vni"]
        _require(isinstance(members, list) and bool(members))
        for member in members:
            start, end, first, last = _member_ranges(member)
            nve_vnis.append((start, end))
            nve_groups.append((first, last, name))
    # Validate intervals without allocating one entry for every VNI.
    nve_vnis.sort()
    for previous, current in zip(nve_vnis, nve_vnis[1:]):
        _require(previous[1] < current[0])
    last_group, owner = -1, None
    for first, last, name in sorted(nve_groups):
        _require(first > last_group or name == owner)
        last_group, owner = max(last_group, last), name
    bridges = set()
    standalone_vnis = set()
    for row in data.get("bridge-association", []):
        _require(
            isinstance(row, dict)
            and set(row) <= {"group", "bridge-domain", "evi", "member-vni", "etree-role"}
        )
        _require({"group", "bridge-domain"} <= set(row) and bool({"evi", "member-vni"} & set(row)))
        group, bridge = row["group"], row["bridge-domain"]
        _require(isinstance(group, str) and _NAME.fullmatch(group) is not None)
        _require(isinstance(bridge, str) and _NAME.fullmatch(bridge) is not None)
        key = (group, bridge)
        _require(key not in bridges)
        bridges.add(key)
        if "evi" in row:
            evi = row["evi"]
            _require(type(evi) is int and 1 <= evi <= 65534)
        if "etree-role" in row:
            _require(row["etree-role"] == "leaf" and "evi" in row)
        if "member-vni" in row:
            vni = row["member-vni"]
            _require(type(vni) is int and 1 <= vni <= 16777215)
            if "evi" not in row:
                _require(vni not in standalone_vnis)
                standalone_vnis.add(vni)
    starts = [start for start, _ in nve_vnis]
    for vni in standalone_vnis:
        pos = bisect_right(starts, vni) - 1
        _require(pos >= 0 and vni <= nve_vnis[pos][1])


class Projection:
    """Consume only EVI, Ethernet-segment, and bridge-domain EVPN settings."""

    def __init__(self, profile: str):
        _require(profile == "iosxr")
        self.profile = profile
        self.config: dict = {"profile": profile}
        self._evi_headers: set[int] = set()
        self._esi_headers: set[str] = set()
        self._root_seen = False

    def _evi(self, evi: int) -> dict:
        rows = self.config.setdefault("evi", [])
        for row in rows:
            if row["id"] == evi:
                return row
        row = {"id": evi}
        rows.append(row)
        return row

    def _esi(self, interface: str) -> dict:
        rows = self.config.setdefault("ethernet-segment", [])
        for row in rows:
            if row["interface"].lower() == interface.lower():
                return row
        row = {"interface": interface}
        rows.append(row)
        return row

    def _bridge(self, group: str, name: str) -> dict:
        rows = self.config.setdefault("bridge-association", [])
        for row in rows:
            if row["group"] == group and row["bridge-domain"] == name:
                return row
        row = {"group": group, "bridge-domain": name}
        rows.append(row)
        return row

    def _nve(self, name: str) -> dict:
        rows = self.config.setdefault("nve-interface", [])
        for row in rows:
            if row["name"].lower() == name.lower():
                return row
        row = {"name": name}
        rows.append(row)
        return row

    def consume(self, statement: Statement) -> bool:
        parents, line = statement.parents, statement.command
        if not parents and line == "evpn":
            _require(not self._root_seen)
            self._root_seen = True
            return True
        if not parents and line.lower().startswith("interface nve "):
            match = _NVE_INTERFACE.fullmatch(line)
            _require(match is not None)
            name = match[1].lower()
            _require(
                all(
                    row["name"].lower() != name.lower()
                    for row in self.config.get("nve-interface", [])
                )
            )
            self._nve(name)
            return True
        if len(parents) == 1 and parents[0].lower().startswith("interface nve "):
            match = _NVE_INTERFACE.fullmatch(parents[0])
            _require(match is not None)
            row = self._nve(match[1].lower())
            if line == "overlay-encapsulation vxlan":
                _once(row, "overlay-encapsulation", "vxlan")
                return True
            if source := re.fullmatch(r"source-interface (\S+)", line):
                _once(row, "source-interface", source[1])
                return True
            if member := re.fullmatch(
                r"member vni ([0-9]+)(?:-([0-9]+))? mcast-group (\S+)(?: (\S+))?", line
            ):
                mapping = {"id": _vni(member[1]), "multicast-group": member[3]}
                if member[2]:
                    mapping["end-id"] = _vni(member[2])
                if member[4]:
                    mapping["end-multicast-group"] = member[4]
                row.setdefault("member-vni", []).append(mapping)
                return True
            if line.startswith(("overlay-encapsulation ", "source-interface ", "member vni ")):
                _require(False)
        if parents and parents[-1] == "etree":
            if len(parents) == 3 and parents[0] == "evpn" and parents[1].startswith("evi "):
                return xr_etree.consume(
                    self._evi(_evi(parents[1][4:])), line, nested=True, evi=True
                )
            if (
                len(parents) == 4
                and parents[0] == "l2vpn"
                and parents[1].startswith("bridge group ")
                and parents[2].startswith("bridge-domain ")
            ):
                return xr_etree.consume(
                    self._bridge(parents[1][13:], parents[2][14:]), line, nested=True
                )
        if parents == ("evpn",):
            if match := re.fullmatch(r"evi ([0-9]+)", line):
                evi = _evi(match[1])
                row = self._evi(evi)
                _require(evi not in self._evi_headers)
                self._evi_headers.add(evi)
                return True
            if match := re.fullmatch(
                r"interface (Bundle-Ether[1-9][0-9]{0,4})", line, re.IGNORECASE
            ):
                interface = match[1]
                _require(interface.lower() not in self._esi_headers)
                self._esi_headers.add(interface.lower())
                self._esi(interface)
                return True
            return False
        if (
            len(parents) == 2
            and parents[0] == "evpn"
            and (match := re.fullmatch(r"evi ([0-9]+)", parents[1]))
        ):
            row = self._evi(int(match[1]))
            if line == "bgp":
                _once(row, "bgp", True)
                return True
            if line in ("advertise-mac", "control-word-disable"):
                _once(row, line, True)
                return True
            if target := re.fullmatch(r"bgp route-target (import|export) (\S+)", line):
                row["bgp"] = True
                values = row.setdefault("route-target-" + target[1], [])
                _require(target[2] not in values)
                values.append(target[2])
                return True
            return xr_etree.consume(row, line, evi=True)
        if (
            len(parents) == 3
            and parents[0] == "evpn"
            and (match := re.fullmatch(r"evi ([0-9]+)", parents[1]))
            and parents[2] == "bgp"
        ):
            row = self._evi(int(match[1]))
            if target := re.fullmatch(r"route-target (import|export) (\S+)", line):
                key = "route-target-" + target[1]
                values = row.setdefault(key, [])
                _require(target[2] not in values)
                values.append(target[2])
                return True
            return False
        if (
            len(parents) == 2
            and parents[0] == "evpn"
            and (
                match := re.fullmatch(
                    r"interface (Bundle-Ether[1-9][0-9]{0,4})", parents[1], re.IGNORECASE
                )
            )
        ):
            if line == "ethernet-segment":
                self._esi(match[1])
                return True
            return False
        if (
            len(parents) == 3
            and parents[0] == "evpn"
            and (
                match := re.fullmatch(
                    r"interface (Bundle-Ether[1-9][0-9]{0,4})", parents[1], re.IGNORECASE
                )
            )
            and parents[2] == "ethernet-segment"
        ):
            row = self._esi(match[1])
            if esi := re.fullmatch(r"identifier type 0 (\S+)", line):
                _once(row, "identifier", esi[1])
                return True
            if line.startswith("load-balancing-mode "):
                _require(line == "load-balancing-mode single-active")
                _once(row, "load-balancing-mode", "single-active")
                return True
            if target := re.fullmatch(r"bgp route-target (\S+)", line):
                _once(row, "bgp-route-target", target[1])
                return True
            return False
        if (
            len(parents) == 3
            and parents[0] == "l2vpn"
            and parents[1].startswith("bridge group ")
            and parents[2].startswith("bridge-domain ")
        ):
            group, bridge = parents[1][13:], parents[2][14:]
            if line == "etree" or line.startswith("etree "):
                return xr_etree.consume(self._bridge(group, bridge), line)
            if match := re.fullmatch(r"evi ([0-9]+)", line):
                row = self._bridge(group, bridge)
                _once(row, "evi", _evi(match[1]))
                return True
            if match := re.fullmatch(r"member vni ([0-9]+)", line):
                row = self._bridge(group, bridge)
                _once(row, "member-vni", _vni(match[1]))
                return True
        if parents and parents[0] == "l2vpn" and line.startswith("member vni "):
            _require(False)
        return False

    def data(self) -> dict | None:
        if len(self.config) == 1:
            _require(not self._root_seen)
            return None
        validate(self.config)
        return self.config


def render(profile: str, data: dict) -> str:
    validate(data)
    _require(profile == data["profile"] == "iosxr")
    lines: list[str] = []
    if data.get("evi") or data.get("ethernet-segment"):
        lines.append("evpn")
        for row in data.get("evi", []):
            lines.append(f" evi {row['id']}")
            if row.get("bgp") or row.get("route-target-import") or row.get("route-target-export"):
                lines.append("  bgp")
                for target in row.get("route-target-import", []):
                    lines.append(f"   route-target import {target}")
                for target in row.get("route-target-export", []):
                    lines.append(f"   route-target export {target}")
            lines.extend(xr_etree.lines(row, 2))
            if row.get("control-word-disable"):
                lines.append("  control-word-disable")
            if row.get("advertise-mac"):
                lines.append("  advertise-mac")
        for row in data.get("ethernet-segment", []):
            lines.extend(
                [
                    f" interface {row['interface']}",
                    "  ethernet-segment",
                    f"   identifier type 0 {row['identifier']}",
                ]
            )
            if "load-balancing-mode" in row:
                lines.append("   load-balancing-mode single-active")
            lines.append(f"   bgp route-target {row['bgp-route-target']}")
    if data.get("bridge-association"):
        lines.append("l2vpn")
        for row in data["bridge-association"]:
            lines.extend(
                [
                    f" bridge group {row['group']}",
                    f"  bridge-domain {row['bridge-domain']}",
                ]
            )
            lines.extend(xr_etree.lines(row, 3))
            if "evi" in row:
                lines.append(f"   evi {row['evi']}")
            if "member-vni" in row:
                lines.append(f"   member vni {row['member-vni']}")
    for row in data.get("nve-interface", []):
        lines.append(f"interface {row['name']}")
        if "overlay-encapsulation" in row:
            lines.append(f" {row['overlay-encapsulation'] and 'overlay-encapsulation vxlan'}")
        lines.append(f" source-interface {row['source-interface']}")
        for member in row["member-vni"]:
            vnis = str(member["id"])
            groups = member["multicast-group"]
            if "end-id" in member:
                vnis += f"-{member['end-id']}"
            if "end-multicast-group" in member:
                groups += f" {member['end-multicast-group']}"
            lines.append(f" member vni {vnis} mcast-group {groups}")
    return "\n".join(lines) + "\n"
