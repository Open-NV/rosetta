"""Strict static unicast forwarding database entries for switching profiles."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .model import ConfigError
from .switching import expand

PROFILES = {"ios", "iosxe", "nxos", "eos"}
_MAC = re.compile(r"([0-9A-Fa-f]{4})\.([0-9A-Fa-f]{4})\.([0-9A-Fa-f]{4})")


def _fail(message="Unsupported static FDB configuration"):
    raise ConfigError(message)


def _interface_key(value):
    return re.sub(r"\s+", "", value).casefold() if isinstance(value, str) else None


def normalize_mac(value):
    if not isinstance(value, str) or not (match := _MAC.fullmatch(value)):
        _fail("Static MAC must use dotted hexadecimal form")
    octets = bytes.fromhex("".join(match.groups()))
    if octets == bytes(6) or octets == b"\xff" * 6 or octets[0] & 1:
        _fail("Static FDB supports nonzero unicast MAC addresses only")
    return ".".join(match.group(i).lower() for i in range(1, 4))


@dataclass(frozen=True)
class Entry:
    vlan: int
    mac_address: str
    interface: str | None
    drop: bool = False


def validate(profile, entries, *, vlan_rows=(), interface_rows=()):
    if not isinstance(profile, str) or profile not in PROFILES:
        _fail("Static FDB requires a supported switching profile")
    if not isinstance(entries, (list, tuple)) or not entries:
        _fail("Static FDB requires at least one entry")
    vlans = {
        row.get("config", {}).get("vlan-id")
        for row in vlan_rows
        if isinstance(row, dict) and isinstance(row.get("config"), dict)
    }
    interfaces = {}
    for row in interface_rows:
        if not isinstance(row, dict) or not isinstance(row.get("name"), str):
            _fail("Invalid interface inventory")
        if not isinstance(row.get("config"), dict):
            _fail("Invalid interface configuration")
        name = row["name"]
        folded = _interface_key(name)
        if folded in interfaces and interfaces[folded][0] != name:
            _fail("Ambiguous interface name")
        interfaces[folded] = (name, row["config"])

    seen = set()
    normalized = []
    for row in entries:
        if not isinstance(row, Entry):
            _fail("Invalid static FDB row")
        if isinstance(row.vlan, bool) or not isinstance(row.vlan, int) or not 1 <= row.vlan <= 4094:
            _fail("Invalid static FDB VLAN")
        mac = normalize_mac(row.mac_address)
        if mac != row.mac_address:
            _fail("Use canonical lowercase static MAC addresses")
        if row.vlan not in vlans:
            _fail("Static FDB VLAN must be explicitly defined")
        key = (row.vlan, mac)
        if key in seen:
            _fail("Duplicate static MAC in VLAN")
        seen.add(key)
        if type(row.drop) is not bool:
            _fail("Invalid static FDB action")
        if row.drop:
            if row.interface is not None:
                _fail("Static MAC drop cannot have a forwarding interface")
            normalized.append(row)
            continue
        if not isinstance(row.interface, str) or not row.interface.strip():
            _fail("Static FDB interface is required")
        target = interfaces.get(_interface_key(row.interface))
        if target is None:
            _fail("Static FDB interface must be explicitly modeled")
        interface_name, cfg = target
        if not re.fullmatch(
            r"(?i)(?:[a-z]*Ethernet|Gi|Fa|Eth|Et|Te|Hu|Port-Channel|Po)[0-9]+(?:/[0-9]+){0,3}",
            interface_name,
        ):
            _fail("Static FDB target must be Ethernet or a port channel")
        if profile == "nxos" and not re.fullmatch(
            r"(?i)(?:Ethernet[0-9]+/[0-9]+(?:/[0-9]+)?|port-channel[0-9]+)", interface_name
        ):
            _fail("Use the full NX-OS Ethernet or port-channel identifier")
        # EOS can supply selected VLAN and FDB statements without the
        # switchport declaration. Preserve the omission. A device check
        # flags the unresolved state even on a byte-identical readback.
        partial_eos = profile == "eos" and re.fullmatch(r"Ethernet[0-9]+", interface_name)
        if (
            cfg.get("routed") is True
            or ("routed" not in cfg and not partial_eos)
            or "address" in cfg
            or "vrf" in cfg
        ):
            _fail("Static FDB target must be an explicit Layer 2 interface")
        if cfg.get("channel-group"):
            _fail("Static FDB cannot target a port-channel member")
        if cfg.get("mode") == "trunk":
            if cfg.get("access-vlan") is not None:
                _fail("Trunk target cannot have an access VLAN")
            allowed = cfg.get("trunk-allowed")
            if not isinstance(allowed, str) or row.vlan not in expand(allowed):
                _fail("Static FDB VLAN must be explicitly allowed on the trunk")
        elif cfg.get("access-vlan") is not None:
            if (
                (cfg.get("mode") != "access" and not (partial_eos and "mode" not in cfg))
                or cfg.get("trunk-allowed") is not None
                or cfg["access-vlan"] != row.vlan
            ):
                _fail("Static FDB VLAN does not match the access VLAN")
        else:
            _fail("Static FDB target needs explicit access or trunk VLAN membership")
        normalized.append(Entry(row.vlan, mac, interface_name))
    return tuple(normalized)


def from_candidate(data):
    if not isinstance(data, dict) or set(data) != {"profile", "entry"}:
        _fail("Invalid static FDB candidate")
    rows = data["entry"]
    if not isinstance(rows, (list, tuple)):
        _fail("Invalid static FDB entries")
    entries = []
    for row in rows:
        if not isinstance(row, dict):
            _fail("Invalid static FDB entry")
        if set(row) == {"vlan", "mac-address", "interface"} and isinstance(row["interface"], str):
            entries.append(Entry(row["vlan"], row["mac-address"], row["interface"]))
        elif set(row) == {"vlan", "mac-address", "drop"} and row["drop"] is True:
            entries.append(Entry(row["vlan"], row["mac-address"], None, drop=True))
        else:
            _fail("Expected a single static FDB destination or explicit drop")
    return data["profile"], entries


def render(data, *, profile, vlan_rows=(), interface_rows=()):
    source_profile, entries = from_candidate(data)
    if source_profile != profile:
        _fail("Static FDB requires its source profile")
    normalized = validate(profile, entries, vlan_rows=vlan_rows, interface_rows=interface_rows)
    lines = []
    for row in normalized:
        if row.drop:
            lines.append(f"mac address-table static {row.mac_address} vlan {row.vlan} drop\n")
            continue
        destination = "interface " + row.interface
        if profile == "nxos":
            if row.interface.casefold().startswith("port-channel"):
                destination = "port-channel " + row.interface[len("port-channel") :]
            else:
                destination = "interface ethernet " + row.interface[len("Ethernet") :]
        lines.append(f"mac address-table static {row.mac_address} vlan {row.vlan} {destination}\n")
    return "".join(lines)


@dataclass
class Projection:
    profile: str
    entries: list[Entry]

    @classmethod
    def create(cls, profile):
        return cls(profile, [])

    def cli(self, statement):
        if statement.parents or self.profile not in PROFILES:
            return False
        if drop := re.fullmatch(
            r"mac address-table static (\S+) vlan ([1-9][0-9]{0,3}) drop", statement.command
        ):
            self.entries.append(Entry(int(drop[2]), normalize_mac(drop[1]), None, drop=True))
            return True
        match = re.fullmatch(
            r"mac address-table static (\S+) vlan ([1-9][0-9]{0,3}) interface ([a-zA-Z-]+ ?[0-9]+(?:/[0-9]+){0,3})",
            statement.command,
        )
        if match:
            target = match[3]
            if self.profile == "nxos" and target.casefold().startswith("po"):
                _fail("NX-OS aggregate targets require port-channel syntax")
        elif self.profile == "nxos" and (
            match := re.fullmatch(
                r"mac address-table static (\S+) vlan ([1-9][0-9]{0,3}) port-channel ([1-9][0-9]{0,3})",
                statement.command,
            )
        ):
            target = "port-channel" + match[3]
        else:
            return False
        entry = Entry(int(match[2]), normalize_mac(match[1]), target)
        self.entries.append(entry)
        return True

    def data(self, *, interface_rows=()):
        if not self.entries:
            return {}
        interface_names = {
            _interface_key(row["name"]): row["name"]
            for row in interface_rows
            if isinstance(row, dict) and isinstance(row.get("name"), str)
        }
        return {
            "profile": self.profile,
            "entry": [
                {
                    "vlan": row.vlan,
                    "mac-address": row.mac_address,
                    **(
                        {"drop": True}
                        if row.drop
                        else {
                            "interface": interface_names.get(
                                _interface_key(row.interface), row.interface
                            )
                        }
                    ),
                }
                for row in self.entries
            ],
        }
