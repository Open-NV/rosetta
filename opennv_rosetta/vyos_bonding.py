"""Strict VyOS bonding subset for LACP, active-backup, and EVPN-MH."""

from __future__ import annotations

import re

from .model import ConfigError

MODES = {"802.3ad", "active-backup"}
HASH_POLICIES = {"layer2", "layer2+3", "layer3+4", "encap2+3", "encap3+4"}
_ESI = re.compile(r"(?:[0-9a-fA-F]{2}:){9}[0-9a-fA-F]{2}")
_MAC = re.compile(r"[0-9a-fA-F]{2}(?::[0-9a-fA-F]{2}){5}")


def _member_name(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"(?:eth|lan)[0-9]+", value):
        raise ConfigError("Invalid VyOS bond member")
    return value


def _valid_system_mac(value: object) -> bool:
    if not isinstance(value, str) or not _MAC.fullmatch(value):
        return False
    octets = bytes.fromhex(value.replace(":", ""))
    return any(octets) and not (octets[0] & 1)


def _valid_esi(value: str) -> bool:
    if not _ESI.fullmatch(value):
        return False
    encoded = bytes.fromhex(value.replace(":", ""))
    return encoded not in {bytes(10), b"\xff" * 10}


def consume(name: str, tail: tuple[str, ...] | list[str], config: dict) -> bool:
    """Consume one explicitly modeled bonding leaf; leave common interface leaves to parser."""
    if not re.fullmatch(r"bond[0-9]+", name):
        return False
    bond = config.setdefault("vyos-bonding", {})
    if len(tail) == 2 and tail[0] == "mode" and tail[1] in MODES:
        key, value = "mode", tail[1]
    elif len(tail) == 3 and tuple(tail[:2]) == ("member", "interface"):
        members = bond.setdefault("bond-member", [])
        row = {"interface": _member_name(tail[2])}
        if row in members:
            raise ConfigError("Duplicate VyOS bond member")
        members.append(row)
        return True
    elif len(tail) == 2 and tail[0] == "min-links":
        key, value = "min-links", _unsigned(tail[1], 16)
    elif len(tail) == 2 and tail[0] == "lacp-rate" and tail[1] in {"slow", "fast"}:
        key, value = "lacp-rate", tail[1]
    elif len(tail) == 2 and tail[0] == "hash-policy" and tail[1] in HASH_POLICIES:
        key, value = "hash-policy", tail[1]
    elif len(tail) == 2 and tail[0] == "primary":
        key, value = "primary", _member_name(tail[1])
    elif len(tail) == 2 and tail[0] == "system-mac" and _MAC.fullmatch(tail[1]):
        key, value = "system-mac", tail[1].lower()
    elif len(tail) == 3 and tuple(tail[:2]) == ("evpn", "es-id"):
        raw = tail[2]
        if _valid_esi(raw):
            key, value = "es-id", raw.lower()
        elif re.fullmatch(r"[1-9][0-9]{0,4}", raw) and int(raw) <= 65535:
            # The pinned VyOS 1.5 XML command definition constrains the numeric
            # form to 1..65535, despite its valueHelp text saying 1..16777215.
            key, value = "es-id", int(raw)
        else:
            raise ConfigError("Invalid VyOS EVPN Ethernet segment identifier")
        mh = bond.setdefault("evpn-mh", {})
        if key in mh and mh[key] != value:
            raise ConfigError("Conflicting VyOS EVPN Ethernet segment identifier")
        mh[key] = value
        return True
    elif len(tail) == 3 and tuple(tail[:2]) == ("evpn", "es-sys-mac"):
        if not _valid_system_mac(tail[2]):
            raise ConfigError("Invalid VyOS EVPN system MAC")
        key, value = "es-sys-mac", tail[2].lower()
    elif len(tail) == 3 and tuple(tail[:2]) == ("evpn", "es-df-pref"):
        raw = tail[2]
        if not re.fullmatch(r"[1-9][0-9]{0,4}", raw) or int(raw) > 65535:
            raise ConfigError("VyOS EVPN DF preference must be at least 1")
        key, value = "es-df-pref", int(raw)
    elif len(tail) == 2 and tuple(tail) == ("evpn", "uplink"):
        key, value = "uplink", True
    else:
        return False
    if key in {"es-sys-mac", "es-df-pref", "uplink"}:
        mh = bond.setdefault("evpn-mh", {})
        if key in mh and mh[key] != value:
            raise ConfigError("Conflicting VyOS EVPN multihoming setting")
        mh[key] = value
        return True
    if key in bond and bond[key] != value:
        raise ConfigError("Conflicting VyOS bonding setting")
    bond[key] = value
    return True


def _unsigned(value: str, maximum: int) -> int:
    if not isinstance(value, str) or not re.fullmatch(r"0|[1-9][0-9]?", value):
        raise ConfigError("Invalid VyOS bond numeric setting")
    result = int(value)
    if result > maximum:
        raise ConfigError("VyOS bond numeric setting out of range")
    return result


def validate_interfaces(rows: list[dict]) -> None:
    owners: dict[str, int] = {}
    member_names: set[str] = set()
    for index, row in enumerate(rows, 1):
        cfg = row["config"]
        bond = cfg.get("vyos-bonding")
        if bond is None:
            continue
        if row["name"] != cfg["name"] or not re.fullmatch(r"bond[0-9]+", row["name"]):
            raise ConfigError("VyOS bonding configuration requires a bondN interface")
        mode = bond.get("mode")
        if mode not in MODES:
            raise ConfigError("VyOS bonding mode must be explicit")
        members = bond.get("bond-member", [])
        names = [entry["interface"] for entry in members]
        if not names or len(names) != len(set(names)):
            raise ConfigError("VyOS bonding requires distinct member interfaces")
        for member in names:
            _member_name(member)
            if member in owners:
                raise ConfigError("A VyOS interface cannot belong to multiple bonds")
            owners[member] = index
            member_names.add(member)
        lacp_only = {"min-links", "lacp-rate", "hash-policy", "system-mac"}
        if mode == "active-backup" and lacp_only.intersection(bond):
            raise ConfigError("LACP settings require 802.3ad mode")
        if mode == "802.3ad" and "primary" in bond:
            raise ConfigError("Primary member is supported only for active-backup")
        if "min-links" in bond:
            minimum = bond["min-links"]
            if type(minimum) is not int or not 0 <= minimum <= 16:
                raise ConfigError("Invalid VyOS min-links value")
        if "primary" in bond and bond["primary"] not in names:
            raise ConfigError("VyOS primary must name a bond member")
        if "hash-policy" in bond and bond["hash-policy"] not in HASH_POLICIES:
            raise ConfigError("Invalid VyOS bond hash policy")
        if "lacp-rate" in bond and bond["lacp-rate"] not in {"slow", "fast"}:
            raise ConfigError("Invalid VyOS LACP rate")
        if "system-mac" in bond and not re.fullmatch(
            r"[0-9a-f]{2}(?::[0-9a-f]{2}){5}", bond["system-mac"]
        ):
            raise ConfigError("Invalid VyOS bond system MAC")
        if "evpn-mh" in bond:
            mh = bond["evpn-mh"]
            if not isinstance(mh, dict) or set(mh) - {
                "es-id",
                "es-sys-mac",
                "es-df-pref",
                "uplink",
            }:
                raise ConfigError("Invalid VyOS EVPN multihoming settings")
            esi = mh.get("es-id")
            system_mac = mh.get("es-sys-mac")
            if "es-id" in mh and esi is None:
                raise ConfigError("Invalid null VyOS EVPN ESI")
            if esi is not None:
                if type(esi) is int:
                    if not 1 <= esi <= 65535 or not _valid_system_mac(system_mac):
                        raise ConfigError("Numeric VyOS EVPN ESI requires a valid system MAC")
                elif isinstance(esi, str) and _valid_esi(esi):
                    if system_mac is not None:
                        raise ConfigError("Explicit VyOS EVPN ESI cannot also use a system MAC")
                else:
                    raise ConfigError("Invalid VyOS EVPN ESI form")
            elif system_mac is not None:
                raise ConfigError("VyOS EVPN system MAC requires a numeric ESI")
            if "es-sys-mac" in mh and not _valid_system_mac(system_mac):
                raise ConfigError("Invalid VyOS EVPN system MAC")
            if "es-df-pref" in mh and (
                type(mh["es-df-pref"]) is not int
                or not 1 <= mh["es-df-pref"] <= 65535
                or esi is None
            ):
                raise ConfigError("VyOS EVPN DF preference requires a complete ESI")
            if "uplink" in mh and mh["uplink"] is not True:
                raise ConfigError("Invalid VyOS EVPN uplink setting")
            if mode != "802.3ad":
                raise ConfigError("VyOS EVPN multihoming requires 802.3ad bonding")
    for row in rows:
        if row["name"] in member_names:
            config = row["config"]
            if config.get("address") or config.get("vrf") or config.get("vyos-bonding"):
                raise ConfigError("Bond members cannot have parent-layer configuration")


def render(base: str, bond: dict) -> list[str]:
    """Render validated native bond-specific settings in stable order."""
    lines = [f"{base} mode {bond['mode']}"]
    if "hash-policy" in bond:
        lines.append(f"{base} hash-policy {bond['hash-policy']}")
    if "lacp-rate" in bond:
        lines.append(f"{base} lacp-rate {bond['lacp-rate']}")
    if "min-links" in bond:
        lines.append(f"{base} min-links {bond['min-links']}")
    if "primary" in bond:
        lines.append(f"{base} primary {bond['primary']}")
    if "system-mac" in bond:
        lines.append(f"{base} system-mac {bond['system-mac']}")
    if mh := bond.get("evpn-mh"):
        if "es-id" in mh:
            lines.append(f"{base} evpn es-id {mh['es-id']}")
        if "es-sys-mac" in mh:
            lines.append(f"{base} evpn es-sys-mac {mh['es-sys-mac']}")
        if "es-df-pref" in mh:
            lines.append(f"{base} evpn es-df-pref {mh['es-df-pref']}")
        if mh.get("uplink"):
            lines.append(f"{base} evpn uplink")
    for member in bond.get("bond-member", []):
        lines.append(f"{base} member interface {member['interface']}")
    return lines
