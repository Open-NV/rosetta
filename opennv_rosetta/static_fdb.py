"""Strict static forwarding database entries for switching profiles."""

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


def _group(mac):
    return int(mac[1], 16) % 2 == 1


def _mac(value, *, group=False):
    if not isinstance(value, str) or not (match := _MAC.fullmatch(value)):
        _fail("Static MAC must use dotted hexadecimal form")
    octets = bytes.fromhex("".join(match.groups()))
    if octets in (bytes(6), b"\xff" * 6) or (not group and _group(value)):
        _fail("Invalid MAC for this static FDB destination")
    return value.lower()


def normalize_mac(value):
    """Retain unicast-only validation for other services, including XR."""
    return _mac(value)


def _native_mac(profile, value):
    if profile == "nxos" and re.fullmatch(r"[A-Fa-f0-9]{1,4}(?:\.[A-Fa-f0-9]{1,4}){2}", value):
        value = ".".join(word.zfill(4) for word in value.split("."))
    return _mac(value, group=True)


def _destinations(profile, text):
    # Iterate from the current position. Never recover a valid prefix or
    # expand unbounded input from a native range.
    ports = []
    pos = 0
    while pos < len(text):
        match = _EOS_PORT.match(text, pos) if profile == "eos" else _CISCO_PORT.match(text, pos)
        if not match:
            _fail("Invalid multicast output port")
        kind, values = match.groups()
        if profile == "eos":
            kind = "Ethernet" if kind.lower() in ("et", "ethernet") else "Port-Channel"
            for item in values.split(","):
                start, sep, last = item.partition("-")
                low, high = int(start), int(last or start)
                if sep and high <= low or high - low >= 4096 - len(ports):
                    _fail("Invalid or excessive multicast port range")
                ports.extend(f"{kind}{n}" for n in range(low, high + 1))
        else:
            ports.append(kind + values)
        pos = match.end()
        if pos < len(text):
            if text[pos] != " " or pos + 1 == len(text):
                _fail("Invalid multicast output list")
            pos += 1
        if len(ports) > 4096:
            _fail("Too many multicast output ports")
    return tuple(ports)


_PHYSICAL = r"[A-Za-z-]+ ?[0-9]+(?:/[0-9]+){0,3}"
_CISCO_PORT = re.compile(r"([a-zA-Z-]+) ?([0-9]+(?:/[0-9]+){0,3})")
_INTERVAL = r"[1-9][0-9]{0,3}(?:-[1-9][0-9]{0,3})?"
_EOS_PORT = re.compile(rf"(?i)(Ethernet|Et|Port-Channel|Po) ?({_INTERVAL}(?:,{_INTERVAL})*)")


@dataclass(frozen=True)
class Entry:
    vlan: int
    mac_address: str
    interface: str | None
    drop: bool = False
    multicast_interfaces: tuple[str, ...] = ()


def _target(profile, interfaces, port, vlan, *, group=False):
    if not isinstance(port, str) or not port.strip():
        _fail("Static FDB interface is required")
    target = interfaces.get(_interface_key(port))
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
    partial_eos = profile == "eos" and (
        re.fullmatch(r"Ethernet[0-9]+", interface_name)
        or (
            group
            and cfg.get("mode") == "trunk"
            and re.fullmatch(r"Port-Channel[1-9][0-9]{0,3}", interface_name)
        )
    )
    if (
        group
        and profile == "eos"
        and not re.fullmatch(r"(?:Ethernet|Port-Channel)[1-9][0-9]{0,3}", interface_name)
    ):
        _fail("Expected full EOS multicast interface identifier")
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
        if not isinstance(allowed, str) or vlan not in expand(allowed):
            _fail("Static FDB VLAN must be explicitly allowed on the trunk")
    elif cfg.get("access-vlan") is not None:
        if (
            (cfg.get("mode") != "access" and not (partial_eos and "mode" not in cfg))
            or cfg.get("trunk-allowed") is not None
            or cfg["access-vlan"] != vlan
        ):
            _fail("Static FDB VLAN does not match the access VLAN")
    else:
        _fail("Static FDB target needs explicit access or trunk VLAN membership")
    return interface_name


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
        if not isinstance(row.multicast_interfaces, tuple):
            _fail("Invalid static multicast port list")
        mac = _mac(row.mac_address, group=bool(row.multicast_interfaces))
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
            if row.interface is not None or row.multicast_interfaces:
                _fail("Static MAC drop cannot have a forwarding interface")
            normalized.append(row)
            continue
        if row.multicast_interfaces:
            if not _group(mac) or row.interface is not None or profile == "nxos":
                _fail("Expected a supported multicast entry")
            if profile == "eos" and (mac.startswith("3333.") or re.match(r"0100\.5e[0-7]", mac)):
                _fail("EOS IP-mapped group MACs require separate snooping and forwarding evidence")
            if mac.startswith("0100.5e00.00") or mac.startswith("0180.c200.000"):
                _fail("Reserved control multicast requires an explicit platform review")
            if len(row.multicast_interfaces) > 4096:
                _fail("Too many static multicast destinations")
            names = tuple(
                _target(profile, interfaces, port, row.vlan, group=True)
                for port in row.multicast_interfaces
            )
            if names != row.multicast_interfaces or sorted(names, key=str.casefold) != list(names):
                _fail("Use canonical sorted static multicast port names")
            if len(set(names)) != len(names):
                _fail("Duplicate multicast port")
            normalized.append(Entry(row.vlan, mac, None, multicast_interfaces=names))
            continue
        interface_name = _target(profile, interfaces, row.interface, row.vlan)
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
        elif set(row) == {"vlan", "mac-address", "multicast-interface"}:
            ports = row["multicast-interface"]
            if (
                not isinstance(ports, list)
                or not ports
                or not all(isinstance(port, str) for port in ports)
            ):
                _fail("Expected multicast interface list")
            entries.append(
                Entry(row["vlan"], row["mac-address"], None, multicast_interfaces=tuple(ports))
            )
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
        destination = "interface " + (
            " ".join(row.multicast_interfaces) if row.multicast_interfaces else row.interface
        )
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
            self.entries.append(
                Entry(int(drop[2]), _native_mac(self.profile, drop[1]), None, drop=True)
            )
            return True
        command = statement.command
        hyphenated = self.profile == "ios" and command.startswith("mac-address-table static ")
        if hyphenated:
            command = command.replace("mac-address-table", "mac address-table", 1)
        match = re.fullmatch(
            r"mac address-table static (\S+) vlan ([1-9][0-9]{0,3}) interface (.+)",
            command,
        )
        if match:
            target = match[3]
            mac = _native_mac(self.profile, match[1])
            if _group(mac):
                ports = _destinations(self.profile, target)
                self.entries.append(Entry(int(match[2]), mac, None, multicast_interfaces=ports))
                return True
            if hyphenated or not re.fullmatch(_PHYSICAL, target):
                _fail("Static unicast requires one port")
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
        entry = Entry(int(match[2]), _native_mac(self.profile, match[1]), target)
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

        def resolved(port):
            return interface_names.get(_interface_key(port), port)

        # cEOS saves mixed media as multiple records for one group. The
        # rows are additive. Keep duplication visible for validation.
        entries = {}
        for row in self.entries:
            key = row.vlan, row.mac_address
            if key in entries and not (
                self.profile == "eos"
                and row.multicast_interfaces
                and "multicast-interface" in entries[key]
            ):
                _fail("Duplicate static MAC in VLAN")
            entry = entries.setdefault(key, {"vlan": row.vlan, "mac-address": row.mac_address})
            if row.drop:
                entry["drop"] = True
            elif row.multicast_interfaces:
                outputs = entry.setdefault("multicast-interface", [])
                if len(outputs) + len(row.multicast_interfaces) > 4096:
                    _fail("Too many multicast ports")
                outputs.extend(resolved(name) for name in row.multicast_interfaces)
            else:
                entry["interface"] = resolved(row.interface)
        for entry in entries.values():
            if "multicast-interface" in entry:
                entry["multicast-interface"].sort(key=str.casefold)
        return {"profile": self.profile, "entry": list(entries.values())}
