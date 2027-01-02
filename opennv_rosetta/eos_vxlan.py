"""Typed EOS VXLAN, VARP, EVPN Ethernet-segment, and MAC-VRF subset."""

from __future__ import annotations

import ipaddress
import re

from .instances import validate_rd
from .model import ConfigError
from .native import Statement

PROFILES = {"eos"}
_VLAN = re.compile(r"(?:[1-9][0-9]{0,3})\Z")
_VNI = re.compile(r"(?:[1-9][0-9]{0,7})\Z")
_VXLAN = re.compile(r"Vxlan[1-9][0-9]{0,3}\Z", re.IGNORECASE)
_LOOPBACK = re.compile(r"Loopback(?:0|[1-9][0-9]{0,3})\Z", re.IGNORECASE)
_ESI = re.compile(r"[0-9a-fA-F]{4}(?::[0-9a-fA-F]{4}){4}\Z")
_ES_RT = re.compile(r"[0-9a-fA-F]{2}(?::[0-9a-fA-F]{2}){5}\Z")
_MAC_DOT = re.compile(r"[0-9a-fA-F]{4}(?:\.[0-9a-fA-F]{4}){2}\Z")
_MAC_COLON = re.compile(r"[0-9a-fA-F]{2}(?::[0-9a-fA-F]{2}){5}\Z")
_RD_RT = re.compile(r"(?:[0-9]{1,10}|(?:[0-9]{1,3}\.){3}[0-9]{1,3}):[0-9]{1,10}\Z")
_IFACE = re.compile(
    r"(?:Ethernet(?:[1-9][0-9]{0,2})(?:/[0-9]+){0,2}|Port-Channel[1-9][0-9]{0,3})\Z", re.IGNORECASE
)


def _require(ok: bool) -> None:
    if not ok:
        raise ConfigError("Invalid or ambiguous EOS VXLAN configuration")


def _vlan(value: str) -> int:
    _require(isinstance(value, str) and _VLAN.fullmatch(value) is not None)
    number = int(value)
    _require(1 <= number <= 4094)
    return number


def _vlan_list(value: str) -> list[int]:
    """Expand the VLAN list syntax used by EOS per-VLAN flood statements."""
    _require(isinstance(value, str) and bool(value))
    result = []
    for item in value.split(","):
        match = re.fullmatch(r"([0-9]+)(?:-([0-9]+))?", item)
        _require(match is not None)
        first = _vlan(match[1])
        last = _vlan(match[2]) if match[2] is not None else first
        _require(first <= last and len(result) + last - first + 1 <= 4094)
        result.extend(range(first, last + 1))
    _require(len(result) == len(set(result)))
    return result


def _vni(value: str) -> int:
    _require(isinstance(value, str) and _VNI.fullmatch(value) is not None)
    number = int(value)
    _require(1 <= number <= 16777215)
    return number


def _ipv4(value: str) -> str:
    try:
        address = ipaddress.IPv4Address(value)
    except (ipaddress.AddressValueError, TypeError) as exc:
        raise ConfigError("Invalid EOS VXLAN IPv4 address") from exc
    _require(not (address.is_multicast or address.is_unspecified or address.is_loopback))
    return str(address)


def _virtual_ipv4(value: str) -> str:
    try:
        address = ipaddress.IPv4Address(value)
    except (ipaddress.AddressValueError, TypeError):
        try:
            interface = ipaddress.IPv4Interface(value)
        except (ipaddress.AddressValueError, TypeError) as exc:
            raise ConfigError("Invalid EOS virtual router IPv4 address") from exc
        address = interface.ip
    _require(not (address.is_multicast or address.is_unspecified or address.is_loopback))
    return value


def _rd_rt(value: str) -> str:
    _require(isinstance(value, str) and _RD_RT.fullmatch(value) is not None)
    validate_rd(value)
    return value


def _add_target(row, direction, target):
    """Expand shared targets while collecting the two independent MAC-VRF policies."""
    _rd_rt(target)
    sides = ("import", "export") if direction in ("both", "import export") else (direction,)
    for side in sides:
        values = row.setdefault(side + "-target", [])
        _require(target not in values)
        values.append(target)


def _validate_targets(row):
    if "route-target" in row:
        _require(not {"import-target", "export-target"}.intersection(row))
        _rd_rt(row["route-target"])
        return
    _require("import-target" in row or "export-target" in row)
    for side in ("import-target", "export-target"):
        if side in row:
            values = row[side]
            _require(isinstance(values, list) and values)
            for target in values:
                _rd_rt(target)
            _require(len(values) == len(set(values)))


def _mac(value: str) -> str:
    _require(isinstance(value, str) and (_MAC_DOT.fullmatch(value) or _MAC_COLON.fullmatch(value)))
    raw = value.replace(".", "").replace(":", "").lower()
    _require(len(raw) == 12 and int(raw[:2], 16) % 2 == 0 and int(raw, 16) != 0)
    return ":".join(raw[i : i + 2] for i in range(0, 12, 2))


def _one(row: dict, key: str, value) -> None:
    _require(key not in row)
    row[key] = value


def _vteps(peers: object) -> list[str]:
    _require(isinstance(peers, list) and peers)
    normalized = [_ipv4(peer) for peer in peers]
    _require(len(set(normalized)) == len(normalized))
    return normalized


def validate(data: dict) -> None:
    _require(isinstance(data, dict) and data.get("profile") == "eos")
    _require(len(data) > 1)
    _require(
        set(data)
        <= {
            "profile",
            "vxlan-interface",
            "virtual-router-mac",
            "virtual-router-address",
            "ethernet-segment",
            "bgp-vlan",
        }
    )
    vnis: set[int] = set()
    vlans: set[int] = set()
    vti_names: set[str] = set()
    for vti in data.get("vxlan-interface", []):
        _require(
            isinstance(vti, dict)
            and set(vti)
            <= {"name", "source-interface", "udp-port", "vlan-map", "flood-vtep", "vlan-flood"}
        )
        name = vti.get("name")
        _require(
            isinstance(name, str)
            and _VXLAN.fullmatch(name) is not None
            and name.lower() not in vti_names
        )
        vti_names.add(name.lower())
        source = vti.get("source-interface")
        _require(isinstance(source, str) and _LOOPBACK.fullmatch(source) is not None)
        if "udp-port" in vti:
            port = vti["udp-port"]
            _require(type(port) is int and 1024 <= port <= 65535)
        maps = vti.get("vlan-map", [])
        _require(isinstance(maps, list))
        for mapping in maps:
            _require(isinstance(mapping, dict) and set(mapping) == {"vlan", "vni"})
            vlan = mapping["vlan"]
            vni = mapping["vni"]
            _require(
                type(vlan) is int
                and 1 <= vlan <= 4094
                and type(vni) is int
                and 1 <= vni <= 16777215
            )
            _require(vlan not in vlans and vni not in vnis)
            vlans.add(vlan)
            vnis.add(vni)
        if "flood-vtep" in vti:
            _vteps(vti["flood-vtep"])
        floods = vti.get("vlan-flood", [])
        _require(isinstance(floods, list))
        flood_vlans = set()
        for flood in floods:
            _require(isinstance(flood, dict) and set(flood) == {"vlan", "vtep"})
            vlan = flood["vlan"]
            _require(
                type(vlan) is int
                and vlan in {item["vlan"] for item in maps}
                and vlan not in flood_vlans
            )
            flood_vlans.add(vlan)
            _vteps(flood["vtep"])
    if "virtual-router-mac" in data:
        _mac(data["virtual-router-mac"])
    addresses = data.get("virtual-router-address", [])
    _require(isinstance(addresses, list))
    used_varp = set()
    for row in addresses:
        _require(isinstance(row, dict) and set(row) == {"interface", "address"})
        name = row["interface"]
        _require(
            isinstance(name, str) and re.fullmatch(r"Vlan(?:[1-9][0-9]{0,3})", name, re.IGNORECASE)
        )
        _require(1 <= int(name[4:]) <= 4094)
        address_key = (name.lower(), row["address"])
        _require(address_key not in used_varp)
        used_varp.add(address_key)
        _virtual_ipv4(row["address"])
    _require(not addresses or "virtual-router-mac" in data)
    esi_ids = set()
    esi_interfaces = set()
    for row in data.get("ethernet-segment", []):
        _require(
            isinstance(row, dict)
            and set(row)
            <= {
                "interface",
                "identifier",
                "auto-lacp",
                "route-target-import",
                "redundancy",
                "df-preference",
                "dont-preempt",
            }
        )
        _require({"interface", "route-target-import"} <= set(row))
        name, rt = row["interface"], row["route-target-import"]
        _require(isinstance(name, str) and _IFACE.fullmatch(name) is not None)
        _require(isinstance(rt, str) and _ES_RT.fullmatch(rt) is not None)
        _require(name.lower() not in esi_interfaces)
        esi_interfaces.add(name.lower())
        if "auto-lacp" in row:
            _require("identifier" not in row and row["auto-lacp"] == [None])
            _require(name.lower().startswith("port-channel"))
        else:
            identifier = row.get("identifier")
            _require(isinstance(identifier, str) and _ESI.fullmatch(identifier) is not None)
            _require(identifier.lower() not in esi_ids)
            esi_ids.add(identifier.lower())
        if "df-preference" in row:
            value = row["df-preference"]
            _require(type(value) is int and 0 <= value <= 65535)
        if "dont-preempt" in row:
            _require("df-preference" in row and row["dont-preempt"] == [None])
        _require(row.get("redundancy", "all-active") in {"single-active", "all-active"})
        if row.get("redundancy") == "all-active":
            raise ConfigError("EOS all-active is the default; omit it")
    bgp_vlans = set()
    for row in data.get("bgp-vlan", []):
        _require(
            isinstance(row, dict)
            and set(row)
            <= {
                "vlan",
                "rd",
                "route-target",
                "import-target",
                "export-target",
                "redistribute-learned",
            }
        )
        _require({"vlan", "rd"} <= set(row))
        vlan = row["vlan"]
        _require(type(vlan) is int and 1 <= vlan <= 4094 and vlan not in bgp_vlans)
        bgp_vlans.add(vlan)
        _rd_rt(row["rd"])
        _validate_targets(row)
        _require(row.get("redistribute-learned", True) is True)


class Projection:
    """Consume exact VXLAN, VARP, Ethernet-segment and MAC-VRF statements."""

    def __init__(self, profile: str):
        _require(profile == "eos")
        self.profile = profile
        self.config: dict = {"profile": profile}
        self.vti = {}
        self.esi = {}
        self._esi_headers: set[str] = set()
        self.mac_vrf = {}
        self.bgp_asns: dict[int, int] = {}

    def _vti(self, name: str) -> dict:
        name = "Vxlan" + re.fullmatch(r"(?i:Vxlan)([1-9][0-9]{0,3})", name)[1]
        rows = self.config.setdefault("vxlan-interface", [])
        for row in rows:
            if row["name"].lower() == name.lower():
                return row
        row = {"name": name}
        rows.append(row)
        return row

    def _esi(self, name: str) -> dict:
        rows = self.config.setdefault("ethernet-segment", [])
        for row in rows:
            if row["interface"].lower() == name.lower():
                return row
        row = {"interface": name}
        rows.append(row)
        return row

    def _mac_vrf(self, vlan: int) -> dict:
        rows = self.config.setdefault("bgp-vlan", [])
        for row in rows:
            if row["vlan"] == vlan:
                return row
        row = {"vlan": vlan}
        rows.append(row)
        return row

    def consume(self, statement: Statement) -> bool:
        parents, line = statement.parents, statement.command
        if not parents:
            if match := re.fullmatch(r"ip virtual-router mac-address (\S+)", line):
                _one(self.config, "virtual-router-mac", _mac(match[1]))
                return True
            return False
        if len(parents) == 1 and (
            match := re.fullmatch(r"interface (Vxlan[1-9][0-9]{0,3})", parents[0], re.IGNORECASE)
        ):
            name = match[1]
            vti = self._vti(name)
            if match := re.fullmatch(r"vxlan source-interface (\S+)", line, re.IGNORECASE):
                _one(vti, "source-interface", match[1])
                return True
            if match := re.fullmatch(r"vxlan udp-port ([0-9]+)", line, re.IGNORECASE):
                _one(vti, "udp-port", int(match[1]))
                return True
            if match := re.fullmatch(r"vxlan vlan ([0-9]+) vni ([0-9]+)", line, re.IGNORECASE):
                rows = vti.setdefault("vlan-map", [])
                rows.append({"vlan": int(match[1]), "vni": int(match[2])})
                return True
            if match := re.fullmatch(r"vxlan vlan ([0-9,-]+) flood vtep (.+)", line, re.IGNORECASE):
                rows = vti.setdefault("vlan-flood", [])
                peers = match[2].split()
                rows.extend({"vlan": vlan, "vtep": list(peers)} for vlan in _vlan_list(match[1]))
                return True
            if match := re.fullmatch(r"vxlan flood vtep (.+)", line, re.IGNORECASE):
                _one(vti, "flood-vtep", match[1].split())
                return True
            return False
        if len(parents) == 1 and (
            match := re.fullmatch(r"interface (Vlan[1-9][0-9]{0,3})", parents[0], re.IGNORECASE)
        ):
            if match := re.fullmatch(r"ip virtual-router address (\S+)", line):
                rows = self.config.setdefault("virtual-router-address", [])
                rows.append({"interface": parents[0][10:], "address": match[1]})
                return True
            return False
        if len(parents) == 1 and (
            match := re.fullmatch(
                r"interface ((?:Ethernet|Port-Channel).+)", parents[0], re.IGNORECASE
            )
        ):
            name = match[1]
            if line == "evpn ethernet-segment":
                _require(name.lower() not in self._esi_headers)
                self._esi_headers.add(name.lower())
                self._esi(name)
                return True
            return False
        if len(parents) == 2 and parents[1] == "evpn ethernet-segment":
            if match := re.fullmatch(
                r"interface ((?:Ethernet|Port-Channel).+)", parents[0], re.IGNORECASE
            ):
                row = self._esi(match[1])
                if line == "identifier auto lacp":
                    _one(row, "auto-lacp", [None])
                    return True
                if match := re.fullmatch(
                    r"designated-forwarder election algorithm preference (0|[1-9][0-9]{0,4})( dont-preempt)?",
                    line,
                ):
                    _one(row, "df-preference", int(match[1]))
                    if match[2]:
                        _one(row, "dont-preempt", [None])
                    return True
                if match := re.fullmatch(r"identifier (\S+)", line):
                    _one(row, "identifier", match[1])
                    return True
                if match := re.fullmatch(r"route-target import (\S+)", line):
                    _one(row, "route-target-import", match[1])
                    return True
                if line == "redundancy single-active":
                    _one(row, "redundancy", "single-active")
                    return True
            return False
        if len(parents) == 1 and (match := re.fullmatch(r"router bgp ([0-9]+)", parents[0])):
            if vlan_match := re.fullmatch(r"vlan ([0-9]+)", line):
                asn = int(match[1])
                _require(1 <= asn <= 4294967295)
                vlan = int(vlan_match[1])
                if vlan in self.bgp_asns:
                    _require(self.bgp_asns[vlan] == asn)
                self.bgp_asns[vlan] = asn
                self._mac_vrf(vlan)
                return True
        if (
            len(parents) == 2
            and (bgp := re.fullmatch(r"router bgp ([0-9]+)", parents[0]))
            and (vlan_match := re.fullmatch(r"vlan ([0-9]+)", parents[1]))
        ):
            _require(1 <= int(bgp[1]) <= 4294967295)
            vlan = int(vlan_match[1])
            if vlan in self.bgp_asns:
                _require(self.bgp_asns[vlan] == int(bgp[1]))
            self.bgp_asns[vlan] = int(bgp[1])
            row = self._mac_vrf(vlan)
            if match := re.fullmatch(r"rd (\S+)", line):
                _one(row, "rd", match[1])
                return True
            if match := re.fullmatch(
                r"route-target (both|import export|import|export) (\S+)", line
            ):
                _add_target(row, match[1], match[2])
                return True
            if line == "redistribute learned":
                _one(row, "redistribute-learned", True)
                return True
        return False

    def data(self) -> dict | None:
        if len(self.config) == 1:
            return None
        for row in self.config.get("bgp-vlan", []):
            for key in ("import-target", "export-target"):
                if key in row:
                    row[key].sort()
            imports = row.get("import-target", [])
            if len(imports) == 1 and imports == row.get("export-target"):
                # Preserve the public representation of a single shared target.
                row["route-target"] = imports[0]
                del row["import-target"], row["export-target"]
        validate(self.config)
        return self.config


def render_definitions(profile: str, data: dict) -> str:
    validate(data)
    _require(profile == data["profile"] == "eos")
    if "virtual-router-mac" not in data:
        return ""
    return f"ip virtual-router mac-address {data['virtual-router-mac']}\n"


def interface_names(data: dict) -> set[str]:
    validate(data)
    result = {row["name"] for row in data.get("vxlan-interface", [])}
    result.update(row["interface"] for row in data.get("virtual-router-address", []))
    result.update(row["interface"] for row in data.get("ethernet-segment", []))
    return result


def interface_lines(profile: str, name: str, data: dict) -> list[str]:
    validate(data)
    _require(profile == data["profile"] == "eos")
    lines = []
    for vti in data.get("vxlan-interface", []):
        if vti["name"].lower() != name.lower():
            continue
        lines.append(f"vxlan source-interface {vti['source-interface']}")
        if "udp-port" in vti:
            lines.append(f"vxlan udp-port {vti['udp-port']}")
        for mapping in vti.get("vlan-map", []):
            lines.append(f"vxlan vlan {mapping['vlan']} vni {mapping['vni']}")
        if "flood-vtep" in vti:
            lines.append(f"vxlan flood vtep {' '.join(vti['flood-vtep'])}")
        for flood in vti.get("vlan-flood", []):
            lines.append(f"vxlan vlan {flood['vlan']} flood vtep {' '.join(flood['vtep'])}")
    for row in data.get("virtual-router-address", []):
        if row["interface"].lower() == name.lower():
            lines.append(f"ip virtual-router address {row['address']}")
    for row in data.get("ethernet-segment", []):
        if row["interface"].lower() != name.lower():
            continue
        lines.append("evpn ethernet-segment")
        identifier = "auto lacp" if "auto-lacp" in row else row["identifier"]
        lines.append(f" identifier {identifier}")
        if row.get("redundancy") == "single-active":
            lines.append(" redundancy single-active")
        if "df-preference" in row:
            suffix = " dont-preempt" if "dont-preempt" in row else ""
            lines.append(
                f" designated-forwarder election algorithm preference {row['df-preference']}{suffix}"
            )
        lines.append(f" route-target import {row['route-target-import']}")
    return lines


def bgp_lines(data: dict) -> list[str]:
    validate(data)
    _require(data["profile"] == "eos")
    lines = []
    for row in data.get("bgp-vlan", []):
        lines.extend([f"vlan {row['vlan']}", f" rd {row['rd']}"])
        if "route-target" in row:
            lines.append(f" route-target both {row['route-target']}")
        else:
            for direction in ("import", "export"):
                for target in sorted(row.get(direction + "-target", [])):
                    lines.append(f" route-target {direction} {target}")
        if row.get("redistribute-learned", False):
            lines.append(" redistribute learned")
    return lines
