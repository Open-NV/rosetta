"""Strict optional adapter for a small FRR RIP/RIPng config-file subset.

This module is independent of platform-native parsers and does not claim that
an operating system packages, starts, or persists either FRR daemon.
"""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass

from .model import ConfigError

_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]{0,63}\Z")
_IFNAME = re.compile(
    r"(?:Ethernet|PortChannel|eth|bond)(?:0|[1-9][0-9]*)(?:\.([1-9][0-9]{0,3}))?\Z"
)
_UINT = re.compile(r"(?:0|[1-9][0-9]{0,9})\Z")
_SEQ = re.compile(r"[1-9][0-9]{0,9}\Z")


@dataclass(frozen=True)
class PrefixEntry:
    sequence: int
    action: str
    prefix: str
    ge: int | None = None
    le: int | None = None


@dataclass(frozen=True)
class PrefixList:
    family: str
    name: str
    entries: tuple[PrefixEntry, ...]


@dataclass(frozen=True)
class DistributeFilter:
    family: str
    prefix_list: str
    direction: str
    interface: str


@dataclass(frozen=True)
class RipProtocol:
    kind: str
    networks: tuple[str, ...]
    passive_interfaces: tuple[str, ...] = ()
    timers: tuple[int, int, int] | None = None
    filters: tuple[DistributeFilter, ...] = ()
    version: int | None = None


@dataclass(frozen=True)
class FpmConfig:
    """Explicit zebra settings shared by a single integrated FRR file."""

    enabled: bool | None = None
    address: str | None = None
    port: int | None = None
    use_next_hop_groups: bool | None = None
    use_route_replace: bool | None = None


@dataclass(frozen=True)
class FrrRipConfig:
    prefix_lists: tuple[PrefixList, ...]
    protocols: tuple[RipProtocol, ...]
    fpm: FpmConfig | None = None


def _bad() -> ConfigError:
    return ConfigError("Invalid or unsupported FRR RIP/RIPng configuration")


def _valid_name(value: object) -> bool:
    return isinstance(value, str) and bool(_NAME.fullmatch(value))


def _valid_interface(value: object) -> bool:
    if not isinstance(value, str) or len(value) > 15:
        return False
    match = _IFNAME.fullmatch(value)
    return bool(match and (match[1] is None or int(match[1]) <= 4094))


def _valid_prefix(value: object, family: str) -> bool:
    if not isinstance(value, str) or "/" not in value or "%" in value:
        return False
    try:
        network = ipaddress.ip_network(value, strict=True)
    except ValueError:
        return False
    return network.version == (4 if family == "ipv4" else 6) and str(network) == value


def _network_or_interface(value: object, family: str) -> bool:
    return _valid_prefix(value, family) or _valid_interface(value)


def _validate_fpm(fpm):
    if not isinstance(fpm, FpmConfig) or fpm == FpmConfig():
        raise _bad()
    for flag in (fpm.enabled, fpm.use_next_hop_groups, fpm.use_route_replace):
        if flag is not None and type(flag) is not bool:
            raise _bad()
    if fpm.enabled is not True:
        if fpm.address is not None or fpm.port is not None:
            raise _bad()
        return
    if not isinstance(fpm.address, str) or "%" in fpm.address:
        raise _bad()
    try:
        address = ipaddress.ip_address(fpm.address)
    except ValueError:
        raise _bad() from None
    if (
        str(address) != fpm.address
        or address.is_multicast
        or address.is_unspecified
        or (address.version == 4 and (address.is_reserved or int(address) < 2**24))
        or (address.version == 6 and (address.is_link_local or address.ipv4_mapped))
    ):
        raise _bad()
    if fpm.port is not None and (type(fpm.port) is not int or not 1 <= fpm.port <= 65535):
        raise _bad()


def _consume_fpm(line, fields):
    if line == "no fpm address":
        setting = {"enabled": False}
    elif m := re.fullmatch(r"fpm address (\S+)(?: port ([1-9][0-9]{0,4}))?", line):
        setting = {"enabled": True, "address": m[1]}
        if m[2]:
            setting["port"] = int(m[2])
    elif m := re.fullmatch(r"(no )?fpm (use-next-hop-groups|use-route-replace)", line):
        setting = {m[2].replace("-", "_"): not m[1]}
    else:
        raise _bad()
    if fields.keys() & setting.keys():
        raise _bad()
    fields.update(setting)


def validate_frr_rip(config: FrrRipConfig) -> FrrRipConfig:
    if not isinstance(config, FrrRipConfig):
        raise _bad()
    if not isinstance(config.prefix_lists, tuple) or not isinstance(config.protocols, tuple):
        raise _bad()

    if config.fpm is not None:
        _validate_fpm(config.fpm)
    list_index: dict[tuple[str, str], PrefixList] = {}
    for item in config.prefix_lists:
        if (
            not isinstance(item, PrefixList)
            or not isinstance(item.family, str)
            or item.family not in {"ipv4", "ipv6"}
            or not _valid_name(item.name)
            or not isinstance(item.entries, tuple)
            or not item.entries
            or (item.family, item.name) in list_index
        ):
            raise _bad()
        seen_sequences: set[int] = set()
        for entry in item.entries:
            if (
                not isinstance(entry, PrefixEntry)
                or isinstance(entry.sequence, bool)
                or not isinstance(entry.sequence, int)
                or not 1 <= entry.sequence < 4_294_967_295
                or entry.sequence in seen_sequences
                or not isinstance(entry.action, str)
                or entry.action not in {"permit", "deny"}
                or not _valid_prefix(entry.prefix, item.family)
                or not _valid_prefix_range(entry, item.family)
            ):
                raise _bad()
            seen_sequences.add(entry.sequence)
        list_index[(item.family, item.name)] = item

    protocol_index: dict[str, RipProtocol] = {}
    for protocol in config.protocols:
        if (
            not isinstance(protocol, RipProtocol)
            or not isinstance(protocol.kind, str)
            or protocol.kind not in {"rip", "ripng"}
            or protocol.kind in protocol_index
            or not isinstance(protocol.networks, tuple)
            or not protocol.networks
            or not isinstance(protocol.passive_interfaces, tuple)
            or not isinstance(protocol.filters, tuple)
        ):
            raise _bad()
        family = "ipv4" if protocol.kind == "rip" else "ipv6"
        if protocol.kind == "rip":
            if type(protocol.version) is not int or protocol.version != 2:
                raise _bad()
        elif protocol.version is not None:
            raise _bad()

        if any(not _network_or_interface(item, family) for item in protocol.networks):
            raise _bad()
        if len(set(protocol.networks)) != len(protocol.networks):
            raise _bad()
        interface_networks = {item for item in protocol.networks if _valid_interface(item)}

        if any(not _valid_interface(item) for item in protocol.passive_interfaces):
            raise _bad()
        if len(set(protocol.passive_interfaces)) != len(protocol.passive_interfaces):
            raise _bad()
        if not set(protocol.passive_interfaces).issubset(interface_networks):
            raise _bad()

        if protocol.timers is not None:
            if (
                not isinstance(protocol.timers, tuple)
                or len(protocol.timers) != 3
                or any(
                    isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 65535
                    for value in protocol.timers
                )
            ):
                raise _bad()

        seen_filter_targets: set[tuple[str, str]] = set()
        for item in protocol.filters:
            if (
                not isinstance(item, DistributeFilter)
                or item.family != family
                or not _valid_name(item.prefix_list)
                or not isinstance(item.direction, str)
                or item.direction not in {"in", "out"}
                or not _valid_interface(item.interface)
                or item.interface not in interface_networks
                or (item.direction, item.interface) in seen_filter_targets
                or (family, item.prefix_list) not in list_index
            ):
                raise _bad()
            seen_filter_targets.add((item.direction, item.interface))
        protocol_index[protocol.kind] = protocol

    if not protocol_index:
        raise _bad()
    referenced = {
        (item.family, item.prefix_list)
        for protocol in config.protocols
        for item in protocol.filters
    }
    if set(list_index) != referenced:
        raise _bad()
    return config


def parse_frr_rip(text: str) -> FrrRipConfig:
    """Parse the documented subset used by the 14 isolated FRR syntax cases."""
    if not isinstance(text, str) or not text:
        raise _bad()
    if any(not (" " <= char <= "~" or char in "\r\n") for char in text):
        raise _bad()

    prefix_lists: list[PrefixList] = []
    list_entries: dict[tuple[str, str], list[PrefixEntry]] = {}
    protocols: list[RipProtocol] = []
    current_kind: str | None = None
    current: dict[str, object] | None = None
    saw_router = False
    fpm = {}

    for raw in text.splitlines():
        if not raw.strip() or raw.strip() == "!":
            if raw.strip() == "!" and current is not None:
                protocols.append(_build_protocol(current_kind, current))
                current_kind = None
                current = None
            continue
        if raw.startswith(" "):
            if current is None or raw.startswith("  "):
                raise _bad()
            command = raw[1:]
            if (
                command.startswith("router ")
                or command.startswith("ip prefix-list ")
                or command.startswith("ipv6 prefix-list ")
            ):
                raise _bad()
            _consume_child(command, current_kind, current)
            continue
        if raw != raw.strip():
            raise _bad()
        if raw.startswith(("fpm ", "no fpm ")):
            if current is not None:
                raise _bad()
            _consume_fpm(raw, fpm)
            continue
        if raw in {"router rip", "router ripng"}:
            if current is not None:
                protocols.append(_build_protocol(current_kind, current))
            current_kind = "rip" if raw == "router rip" else "ripng"
            current = {
                "networks": [],
                "passive_interfaces": [],
                "timers": None,
                "filters": [],
                "version": None,
            }
            saw_router = True
            continue
        if saw_router:
            raise _bad()
        family, name, sequence, action, prefix, ge, le = _parse_prefix_line(raw)
        key = (family, name)
        entry = PrefixEntry(sequence, action, prefix, ge, le)
        entries = list_entries.setdefault(key, [])
        if any(existing.sequence == sequence for existing in entries):
            raise _bad()
        entries.append(entry)

    if current is not None:
        protocols.append(_build_protocol(current_kind, current))
    for (family, name), entries in list_entries.items():
        prefix_lists.append(PrefixList(family, name, tuple(entries)))
    return validate_frr_rip(
        FrrRipConfig(tuple(prefix_lists), tuple(protocols), FpmConfig(**fpm) if fpm else None)
    )


def _valid_prefix_range(entry: PrefixEntry, family: str) -> bool:
    network = ipaddress.ip_network(entry.prefix, strict=True)
    maximum = 32 if family == "ipv4" else 128
    for value in (entry.ge, entry.le):
        if value is not None and (isinstance(value, bool) or not isinstance(value, int)):
            return False
        if value is not None and not network.prefixlen <= value <= maximum:
            return False
    return entry.ge is None or entry.le is None or entry.ge <= entry.le


def _parse_prefix_line(line: str) -> tuple[str, str, int, str, str, int | None, int | None]:
    parts = line.split()
    if len(parts) < 7 or parts[0] not in {"ip", "ipv6"} or parts[1] != "prefix-list":
        raise _bad()
    family = "ipv4" if parts[0] == "ip" else "ipv6"
    name, marker, sequence_text, action, prefix = parts[2:7]
    if marker != "seq" or not _valid_name(name) or not _SEQ.fullmatch(sequence_text):
        raise _bad()
    if action not in {"permit", "deny"} or not _valid_prefix(prefix, family):
        raise _bad()
    ge = le = None
    suffix = parts[7:]
    if len(suffix) % 2:
        raise _bad()
    for operator, value_text in zip(suffix[::2], suffix[1::2], strict=True):
        if operator not in {"ge", "le"} or not _UINT.fullmatch(value_text):
            raise _bad()
        value = int(value_text)
        if operator == "ge":
            if ge is not None:
                raise _bad()
            ge = value
        else:
            if le is not None:
                raise _bad()
            le = value
    entry = PrefixEntry(int(sequence_text), action, prefix, ge, le)
    if not _valid_prefix_range(entry, family):
        raise _bad()
    return family, name, int(sequence_text), action, prefix, ge, le


def _consume_child(command: str, kind: str | None, current: dict[str, object]) -> None:
    if kind is None or not command or any(char in command for char in "\r\n"):
        raise _bad()
    parts = command.split()
    if not parts:
        raise _bad()
    if kind == "rip":
        if parts == ["version", "2"]:
            if current["version"] is not None:
                raise _bad()
            current["version"] = 2
            return
        if parts[0] == "distribute-list" and len(parts) == 5 and parts[1] == "prefix":
            name, direction, interface = parts[2:]
            current["filters"].append(DistributeFilter("ipv4", name, direction, interface))
            return
    elif kind == "ripng":
        if parts[0:3] == ["ipv6", "distribute-list", "prefix"] and len(parts) == 6:
            name, direction, interface = parts[3:]
            current["filters"].append(DistributeFilter("ipv6", name, direction, interface))
            return
    if len(parts) == 2 and parts[0] == "network":
        current["networks"].append(parts[1])
        return
    if len(parts) == 2 and parts[0] == "passive-interface":
        current["passive_interfaces"].append(parts[1])
        return
    if len(parts) == 5 and parts[:2] == ["timers", "basic"]:
        if current["timers"] is not None or any(not _UINT.fullmatch(value) for value in parts[2:]):
            raise _bad()
        current["timers"] = tuple(int(value) for value in parts[2:])
        return
    raise _bad()


def _build_protocol(kind: str | None, current: dict[str, object]) -> RipProtocol:
    if kind is None:
        raise _bad()
    return RipProtocol(
        kind=kind,
        networks=tuple(current["networks"]),
        passive_interfaces=tuple(current["passive_interfaces"]),
        timers=current["timers"],
        filters=tuple(current["filters"]),
        version=current["version"],
    )


def render_frr_rip(config: FrrRipConfig) -> str:
    """Render the exact supported subset in stable, context-scoped form."""
    validate_frr_rip(config)
    lines: list[str] = []
    if fpm := config.fpm:
        if fpm.enabled is False:
            lines.append("no fpm address")
        for name, value in (
            ("use-next-hop-groups", fpm.use_next_hop_groups),
            ("use-route-replace", fpm.use_route_replace),
        ):
            if value is not None:
                lines.append(("" if value else "no ") + "fpm " + name)
        if fpm.enabled:
            lines.append(f"fpm address {fpm.address}" + (f" port {fpm.port}" if fpm.port else ""))
    for item in config.prefix_lists:
        command = "ip" if item.family == "ipv4" else "ipv6"
        for entry in item.entries:
            lines.append(
                f"{command} prefix-list {item.name} seq {entry.sequence} "
                f"{entry.action} {entry.prefix}"
                f"{' ge ' + str(entry.ge) if entry.ge is not None else ''}"
                f"{' le ' + str(entry.le) if entry.le is not None else ''}"
            )
    for protocol in config.protocols:
        lines.append(f"router {protocol.kind}")
        if protocol.version is not None:
            lines.append(f" version {protocol.version}")
        for network in protocol.networks:
            lines.append(f" network {network}")
        for interface in protocol.passive_interfaces:
            lines.append(f" passive-interface {interface}")
        if protocol.timers is not None:
            lines.append(" timers basic " + " ".join(str(value) for value in protocol.timers))
        for item in protocol.filters:
            command = (
                "distribute-list prefix" if item.family == "ipv4" else "ipv6 distribute-list prefix"
            )
            lines.append(f" {command} {item.prefix_list} {item.direction} {item.interface}")
    return "\n".join(lines) + "\n"
