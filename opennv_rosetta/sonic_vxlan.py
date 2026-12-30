"""Typed parsing and CONFIG_DB rendering for SONiC VXLAN EVPN mappings.

The model intentionally covers the native VXLAN tunnel, VLAN/VNI map, NVO,
VRF VNI, and VLAN-to-VRF association. It does not configure BGP or underlay
reachability.
"""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from .model import ConfigError
from .native import decode_json

# Keep the CONFIG_DB compound-key separator out of each component. The VS
# schema accepts both digit-leading names and dotted names, including NVOs.
_NAME = re.compile(r"(?=.{1,64}\Z)[A-Za-z0-9][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)*\Z")
_VRF_NAME = re.compile(r"(?:default|Vrf[A-Za-z0-9_-]+)\Z")
_VLAN = re.compile(r"Vlan([1-9][0-9]{0,3})\Z")
_VLAN_ID = re.compile(r"(?:Vlan)?([1-9][0-9]{0,3})\Z")
_VNI_MIN = 1
_VNI_MAX = 16_777_215


@dataclass(frozen=True)
class VxlanTunnel:
    name: str
    source_ip: str
    destination_ip: str | None = None
    ttl_mode: str | None = None


@dataclass(frozen=True)
class VlanVniMap:
    tunnel: str
    map_name: str
    vlan: str
    vni: int


@dataclass(frozen=True)
class EvpnNvo:
    name: str
    source_vtep: str


@dataclass(frozen=True)
class VrfVni:
    vrf: str
    vni: int


@dataclass(frozen=True)
class VlanVrf:
    vlan: str
    vrf: str


@dataclass(frozen=True)
class SonicVxlanConfig:
    tunnels: tuple[VxlanTunnel, ...] = ()
    vlan_vni: tuple[VlanVniMap, ...] = ()
    nvos: tuple[EvpnNvo, ...] = ()
    vrf_vni: tuple[VrfVni, ...] = ()
    vlan_vrf: tuple[VlanVrf, ...] = ()
    vrf_names: tuple[str, ...] = ()
    vlan_names: tuple[str, ...] = ()


def to_candidate(config: SonicVxlanConfig) -> dict[str, Any]:
    """Return the YANG candidate fragment for VXLAN-specific resources."""
    validate(config)
    fields = {
        "tunnel": [
            {
                "name": item.name,
                "source-ip": item.source_ip,
                **({"destination-ip": item.destination_ip} if item.destination_ip else {}),
                **({"ttl-mode": item.ttl_mode} if item.ttl_mode else {}),
            }
            for item in config.tunnels
        ],
        "vlan-vni": [
            {
                "tunnel": item.tunnel,
                "map-name": item.map_name,
                "vlan": _vlan_id(item.vlan),
                **({"vlan-encoding": "numeric-string"} if item.vlan.isdecimal() else {}),
                "vni": item.vni,
            }
            for item in config.vlan_vni
        ],
        "nvo": [{"name": item.name, "source-vtep": item.source_vtep} for item in config.nvos],
    }
    return {key: rows for key, rows in fields.items() if rows}


def from_candidate(
    value: Mapping[str, Any],
    *,
    vrfs: tuple[tuple[str, int | None], ...] = (),
    vlans: tuple[int, ...] = (),
    vlan_vrf: tuple[tuple[str, str], ...] = (),
) -> SonicVxlanConfig:
    """Build the typed SONiC profile from its candidate YANG fragment."""
    if not isinstance(value, Mapping) or set(value) - {"tunnel", "vlan-vni", "nvo"}:
        raise ConfigError("Invalid SONiC VXLAN candidate")
    if (
        not isinstance(vrfs, tuple)
        or any(
            not isinstance(row, tuple)
            or len(row) != 2
            or not isinstance(row[0], str)
            or (row[1] is not None and (isinstance(row[1], bool) or not isinstance(row[1], int)))
            for row in vrfs
        )
        or not isinstance(vlans, tuple)
        or any(isinstance(vlan, bool) or not isinstance(vlan, int) for vlan in vlans)
        or not isinstance(vlan_vrf, tuple)
        or any(
            not isinstance(row, tuple)
            or len(row) != 2
            or not all(isinstance(item, str) for item in row)
            for row in vlan_vrf
        )
    ):
        raise ConfigError("Invalid SONiC VXLAN reference input")
    collections = ("tunnel", "vlan-vni", "nvo")
    if any(name in value and not isinstance(value[name], list) for name in collections):
        raise ConfigError("Invalid SONiC VXLAN candidate list")
    try:
        tunnels = tuple(
            VxlanTunnel(
                row["name"],
                row["source-ip"],
                row.get("destination-ip"),
                row.get("ttl-mode"),
            )
            for row in value.get("tunnel", [])
            if set(row) <= {"name", "source-ip", "destination-ip", "ttl-mode"}
            and {"name", "source-ip"} <= set(row)
        )
        vlan_vni = tuple(
            VlanVniMap(
                row["tunnel"],
                row["map-name"],
                str(row["vlan"]) if "vlan-encoding" in row else f"Vlan{row['vlan']}",
                row["vni"],
            )
            for row in value.get("vlan-vni", [])
            if set(row) - {"vlan-encoding"} == {"tunnel", "map-name", "vlan", "vni"}
            and type(row["vlan"]) is int
            and row.get("vlan-encoding", "numeric-string") == "numeric-string"
        )
        nvos = tuple(
            EvpnNvo(row["name"], row["source-vtep"])
            for row in value.get("nvo", [])
            if set(row) == {"name", "source-vtep"}
        )
    except (KeyError, TypeError):
        raise ConfigError("Invalid SONiC VXLAN candidate row") from None
    if sum(
        len(value.get(name, [])) != len(result)
        for name, result in (
            ("tunnel", tunnels),
            ("vlan-vni", vlan_vni),
            ("nvo", nvos),
        )
    ):
        raise ConfigError("Invalid SONiC VXLAN candidate row")
    vrf_names = tuple(name for name, _ in vrfs)
    vrf_vni = tuple(VrfVni(name, vni) for name, vni in vrfs if vni not in (None, 0))
    vlan_names = tuple(f"Vlan{vlan}" for vlan in vlans)
    vlan_vrf_rows = tuple(VlanVrf(name, vrf) for name, vrf in vlan_vrf)
    return validate(
        SonicVxlanConfig(tunnels, vlan_vni, nvos, vrf_vni, vlan_vrf_rows, vrf_names, vlan_names)
    )


def _name(value: object) -> bool:
    return isinstance(value, str) and _NAME.fullmatch(value) is not None


def _vlan(value: object) -> bool:
    return _vlan_id(value) is not None


def _vlan_id(value: object) -> int | None:
    if not isinstance(value, str):
        return None
    match = _VLAN_ID.fullmatch(value)
    if match is None:
        return None
    number = int(match.group(1))
    return number if 2 <= number <= 4094 else None


def _vni(value: object, *, allow_zero: bool = False) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        number = value
    elif isinstance(value, str) and re.fullmatch(r"[0-9]{1,8}", value):
        number = int(value)
    else:
        return None
    low = 0 if allow_zero else _VNI_MIN
    return number if low <= number <= _VNI_MAX else None


def _ip(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        return None


def _table(data: Mapping[str, Any], name: str) -> Mapping[str, Any]:
    value = data.get(name, {})
    if not isinstance(value, Mapping):
        raise ConfigError("Invalid SONiC VXLAN table")
    return value


def _fields(row: object, allowed: set[str]) -> Mapping[str, Any]:
    if not isinstance(row, Mapping) or set(row) - allowed:
        raise ConfigError("Unsupported SONiC VXLAN row fields")
    if not all(isinstance(key, str) and isinstance(value, str) for key, value in row.items()):
        raise ConfigError("SONiC VXLAN row fields must be strings")
    return row


def validate(config: SonicVxlanConfig) -> SonicVxlanConfig:
    """Validate typed VXLAN resources and their cross-table references.

    L2 VLAN/VNI assignments are independent from L3 VRF/VNI assignments. An
    L3 VRF VNI must also be mapped to a VLAN and that VLAN interface must name
    the same VRF, following the upstream SONiC EVPN L3-VNI model.
    """
    if not isinstance(config, SonicVxlanConfig):
        raise ConfigError("Expected typed SONiC VXLAN configuration")
    if not all(
        isinstance(value, tuple)
        for value in (
            config.tunnels,
            config.vlan_vni,
            config.nvos,
            config.vrf_vni,
            config.vlan_vrf,
            config.vrf_names,
            config.vlan_names,
        )
    ):
        raise ConfigError("Invalid SONiC VXLAN collection")
    if len(config.tunnels) > 2 or len(config.nvos) > 1:
        raise ConfigError("SONiC VXLAN tunnel or NVO limit exceeded")

    vlan_names = set(config.vlan_names)
    if any(_VLAN.fullmatch(name) is None or _vlan_id(name) is None for name in config.vlan_names):
        raise ConfigError("Invalid SONiC VLAN name")
    if len(vlan_names) != len(config.vlan_names):
        raise ConfigError("Duplicate SONiC VLAN name")

    tunnel_names: set[str] = set()
    for tunnel in config.tunnels:
        if (
            not isinstance(tunnel, VxlanTunnel)
            or not _name(tunnel.name)
            or tunnel.name in tunnel_names
        ):
            raise ConfigError("Invalid or duplicate SONiC VXLAN tunnel")
        source = _ip(tunnel.source_ip)
        destination = _ip(tunnel.destination_ip) if tunnel.destination_ip is not None else None
        if source is None or (tunnel.destination_ip is not None and destination is None):
            raise ConfigError("Invalid SONiC VTEP address")
        if (
            destination is not None
            and ipaddress.ip_address(source).version != ipaddress.ip_address(destination).version
        ):
            raise ConfigError("SONiC VTEP address families differ")
        if tunnel.ttl_mode is not None and tunnel.ttl_mode not in {"uniform", "pipe"}:
            raise ConfigError("Invalid SONiC VXLAN TTL mode")
        tunnel_names.add(tunnel.name)

    map_names: set[tuple[str, str]] = set()
    vlan_targets: set[int] = set()
    vni_targets: set[int] = set()
    for mapping in config.vlan_vni:
        if not isinstance(mapping, VlanVniMap):
            raise ConfigError("Invalid SONiC VLAN/VNI mapping")
        key = (mapping.tunnel, mapping.map_name)
        if (
            not _name(mapping.tunnel)
            or mapping.tunnel not in tunnel_names
            or not _name(mapping.map_name)
            or key in map_names
            or not _vlan(mapping.vlan)
            or f"Vlan{_vlan_id(mapping.vlan)}" not in vlan_names
            or _vni(mapping.vni) is None
            or _vlan_id(mapping.vlan) in vlan_targets
            or mapping.vni in vni_targets
        ):
            raise ConfigError("Invalid or duplicate SONiC VLAN/VNI mapping")
        map_names.add(key)
        vlan_targets.add(_vlan_id(mapping.vlan))
        vni_targets.add(mapping.vni)

    nvo_names: set[str] = set()
    for nvo in config.nvos:
        if (
            not isinstance(nvo, EvpnNvo)
            or not _name(nvo.name)
            or nvo.name in nvo_names
            or not _name(nvo.source_vtep)
            or nvo.source_vtep not in tunnel_names
        ):
            raise ConfigError("Invalid or duplicate SONiC EVPN NVO")
        nvo_names.add(nvo.name)

    vrf_names = set(config.vrf_names)
    if any(
        not isinstance(name, str) or _VRF_NAME.fullmatch(name) is None for name in config.vrf_names
    ):
        raise ConfigError("Invalid SONiC VRF name")
    if len(vrf_names) != len(config.vrf_names):
        raise ConfigError("Duplicate SONiC VRF name")
    vrf_vnis: set[int] = set()
    for mapping in config.vrf_vni:
        if (
            not isinstance(mapping, VrfVni)
            or not isinstance(mapping.vrf, str)
            or _VRF_NAME.fullmatch(mapping.vrf) is None
            or (vrf_names and mapping.vrf not in vrf_names)
            or _vni(mapping.vni) is None
            or mapping.vni in vrf_vnis
            or mapping.vni not in vni_targets
        ):
            raise ConfigError("Invalid or duplicate SONiC VRF/VNI mapping")
        vrf_names.add(mapping.vrf)
        vrf_vnis.add(mapping.vni)
    if config.vrf_vni and not config.nvos:
        raise ConfigError("SONiC VRF/VNI mapping requires an EVPN NVO")

    vlan_vrfs: set[str] = set()
    seen_vlans: set[str] = set()
    for association in config.vlan_vrf:
        if (
            not isinstance(association, VlanVrf)
            or not isinstance(association.vlan, str)
            or _VLAN.fullmatch(association.vlan) is None
            or not _vlan(association.vlan)
            or association.vlan not in vlan_names
            or not isinstance(association.vrf, str)
            or _VRF_NAME.fullmatch(association.vrf) is None
            or association.vlan in seen_vlans
        ):
            raise ConfigError("Invalid or duplicate SONiC VLAN/VRF association")
        seen_vlans.add(association.vlan)
        vlan_vrfs.add(association.vrf)

    for mapping in config.vrf_vni:
        target = next(item for item in config.vlan_vni if item.vni == mapping.vni)
        if not any(
            _vlan_id(association.vlan) == _vlan_id(target.vlan) and association.vrf == mapping.vrf
            for association in config.vlan_vrf
        ):
            raise ConfigError("SONiC VRF/VNI mapping lacks its VLAN interface association")
    if not vlan_vrfs.issubset(vrf_names | {"default"}):
        raise ConfigError("SONiC VLAN interface references an unknown VRF")
    return config


def _check_vlan_row(name, row):
    # A fragment may omit the optional vlanid leaf, but never contradict it.
    if not isinstance(row, Mapping):
        raise ConfigError("Invalid SONiC VLAN row")
    if "vlanid" in row:
        vid = _vlan_id(name)
        value = row["vlanid"]
        if vid is None or type(value) not in (int, str) or str(value) != str(vid):
            raise ConfigError("Mismatched SONiC VLAN key")


def parse(text: str) -> SonicVxlanConfig:
    """Parse the VXLAN-related portion of a SONiC CONFIG_DB JSON object."""
    if not isinstance(text, str) or "\x00" in text:
        raise ConfigError("Invalid SONiC CONFIG_DB JSON")
    data = decode_json(text)
    if not isinstance(data, Mapping):
        raise ConfigError("SONiC CONFIG_DB root must be an object")

    tunnels = []
    for key, raw in _table(data, "VXLAN_TUNNEL").items():
        if not _name(key):
            raise ConfigError("Invalid SONiC VXLAN tunnel key")
        fields = _fields(raw, {"src_ip", "dst_ip", "ttl_mode"})
        source = _ip(fields.get("src_ip"))
        destination_raw = fields.get("dst_ip")
        destination = _ip(destination_raw) if destination_raw is not None else None
        ttl_mode = fields.get("ttl_mode")
        if source is None or (destination_raw is not None and destination is None):
            raise ConfigError("Invalid SONiC VTEP address")
        tunnels.append(VxlanTunnel(key, source, destination, ttl_mode))

    vlan_vni = []
    for key, raw in _table(data, "VXLAN_TUNNEL_MAP").items():
        if not isinstance(key, str) or key.count("|") != 1:
            raise ConfigError("Invalid SONiC VXLAN map key")
        tunnel, map_name = key.split("|", 1)
        fields = _fields(raw, {"vlan", "vni"})
        vni = _vni(fields.get("vni"))
        vlan = fields.get("vlan")
        if vni is None or not _vlan(vlan):
            raise ConfigError("Invalid SONiC VLAN/VNI map value")
        vlan_vni.append(VlanVniMap(tunnel, map_name, vlan, vni))

    nvos = []
    for key, raw in _table(data, "VXLAN_EVPN_NVO").items():
        fields = _fields(raw, {"source_vtep"})
        source_vtep = fields.get("source_vtep")
        if not isinstance(source_vtep, str):
            raise ConfigError("Invalid SONiC EVPN NVO source VTEP")
        nvos.append(EvpnNvo(key, source_vtep))

    vrf_vni = []
    vrf_names = []
    for key, raw in _table(data, "VRF").items():
        fields = _fields(raw, {"vni", "fallback"})
        if not isinstance(key, str) or _VRF_NAME.fullmatch(key) is None:
            raise ConfigError("Invalid SONiC VRF key")
        vrf_names.append(key)
        if "vni" not in fields or fields["vni"] == "0":
            continue
        vni = _vni(fields["vni"])
        if vni is None:
            raise ConfigError("Invalid SONiC VRF VNI")
        vrf_vni.append(VrfVni(key, vni))

    vlan_vrf = []
    for key, raw in _table(data, "VLAN_INTERFACE").items():
        if not isinstance(key, str) or "|" in key or not isinstance(raw, Mapping):
            continue
        if "vrf_name" not in raw:
            continue
        if not isinstance(raw["vrf_name"], str):
            raise ConfigError("Invalid SONiC VLAN VRF reference")
        vlan_vrf.append(VlanVrf(key, raw["vrf_name"]))

    vlans = _table(data, "VLAN")
    for name, row in vlans.items():
        _check_vlan_row(name, row)
    vlan_names = tuple(vlans)

    return validate(
        SonicVxlanConfig(
            tunnels=tuple(tunnels),
            vlan_vni=tuple(vlan_vni),
            nvos=tuple(nvos),
            vrf_vni=tuple(vrf_vni),
            vlan_vrf=tuple(vlan_vrf),
            vrf_names=tuple(vrf_names),
            vlan_names=vlan_names,
        )
    )


def render(config: SonicVxlanConfig, db: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Render typed data into CONFIG_DB table fragments.

    When ``db`` is supplied, unrelated tables and unrelated fields in existing
    VRF and VLAN_INTERFACE rows are preserved; rows owned by this model are
    replaced with the validated values.
    """
    validate(config)
    if db is not None and not isinstance(db, Mapping):
        raise ConfigError("Invalid SONiC CONFIG_DB root")
    result: dict[str, Any] = {} if db is None else dict(db)
    for table_name in ("VXLAN_TUNNEL", "VXLAN_TUNNEL_MAP", "VXLAN_EVPN_NVO"):
        existing = {} if db is None else db.get(table_name, {})
        if not isinstance(existing, Mapping):
            raise ConfigError("Invalid SONiC CONFIG_DB table")
        result[table_name] = dict(existing)

    result["VXLAN_TUNNEL"].update(
        {
            item.name: {
                **{"src_ip": item.source_ip},
                **({"dst_ip": item.destination_ip} if item.destination_ip else {}),
                **({"ttl_mode": item.ttl_mode} if item.ttl_mode else {}),
            }
            for item in config.tunnels
        }
    )
    result["VXLAN_TUNNEL_MAP"].update(
        {
            f"{item.tunnel}|{item.map_name}": {"vlan": item.vlan, "vni": str(item.vni)}
            for item in config.vlan_vni
        }
    )
    result["VXLAN_EVPN_NVO"].update(
        {item.name: {"source_vtep": item.source_vtep} for item in config.nvos}
    )

    for table_name in ("VRF", "VLAN_INTERFACE"):
        existing = {} if db is None else db.get(table_name, {})
        if not isinstance(existing, Mapping):
            raise ConfigError("Invalid SONiC CONFIG_DB table")
        result[table_name] = {}
        for key, value in existing.items():
            if not isinstance(value, Mapping):
                raise ConfigError("Invalid SONiC CONFIG_DB row")
            result[table_name][key] = dict(value)
    existing_vlans = {} if db is None else db.get("VLAN", {})
    if not isinstance(existing_vlans, Mapping):
        raise ConfigError("Invalid SONiC VLAN table")
    result["VLAN"] = {}
    for key, value in existing_vlans.items():
        if not isinstance(value, Mapping):
            raise ConfigError("Invalid SONiC VLAN row")
        result["VLAN"][key] = dict(value)
    for name in config.vlan_names:
        row = result["VLAN"].setdefault(name, {"vlanid": str(_vlan_id(name))})
        _check_vlan_row(name, row)
    for name in config.vrf_names:
        result["VRF"].setdefault(name, {})
    for item in config.vrf_vni:
        row = result["VRF"].setdefault(item.vrf, {})
        if not isinstance(row, dict):
            raise ConfigError("Invalid SONiC VRF row")
        row["vni"] = str(item.vni)
    for item in config.vlan_vrf:
        row = result["VLAN_INTERFACE"].setdefault(item.vlan, {})
        if not isinstance(row, dict):
            raise ConfigError("Invalid SONiC VLAN interface row")
        row["vrf_name"] = item.vrf

    # Do not invent empty tables. In CONFIG_DB a missing table differs from
    # an explicitly supplied empty one, which the caller may need to preserve.
    return {
        table: rows for table, rows in result.items() if rows or (db is not None and table in db)
    }
