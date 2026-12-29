"""Strict typed helpers for the documented FRR BGP large-community subset.

This module parses and renders configuration text only. It does not invoke
FRR, execute expressions, or translate to SONiC CONFIG_DB.
"""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Collection
from dataclasses import dataclass

from .large_community import triple
from .model import ConfigError

_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]{0,63}\Z")
_UINT = re.compile(r"(?:0|[1-9][0-9]{0,9})\Z")
_SAFE_LINE = re.compile(r"[0-9_:.*^$+(){}\[\],-]{1,128}\Z")
_MAX = 4294967295


@dataclass(frozen=True)
class LargeCommunityListEntry:
    action: str
    value: str


@dataclass(frozen=True)
class LargeCommunityList:
    name: str
    style: str
    entries: tuple[LargeCommunityListEntry, ...]


@dataclass(frozen=True)
class LargeCommunityMatch:
    kind: str  # "literal", "expression", or "list-ref"
    value: str
    exact: bool = False


@dataclass(frozen=True)
class LargeCommunitySet:
    operation: str  # "replace", "add", or "delete"
    values: tuple[str, ...] = ()
    list_ref: str | None = None


@dataclass(frozen=True)
class LargeCommunityRouteMap:
    name: str
    sequence: int
    action: str
    match: LargeCommunityMatch | None = None
    set_action: LargeCommunitySet | None = None


@dataclass(frozen=True)
class LargeCommunityNeighbor:
    address: str
    remote_as: int
    send_large: bool


@dataclass(frozen=True)
class FrrLargeCommunityConfig:
    lists: tuple[LargeCommunityList, ...] = ()
    route_maps: tuple[LargeCommunityRouteMap, ...] = ()
    local_as: int | None = None
    neighbors: tuple[LargeCommunityNeighbor, ...] = ()


def _bad() -> ConfigError:
    return ConfigError("Invalid or unsupported FRR large-community configuration")


def _valid_name(value: object) -> bool:
    return (
        isinstance(value, str)
        and _NAME.fullmatch(value) is not None
        and value
        not in {
            "none",
            "additive",
            "delete",
            "all",
            "exact-match",
        }
    )


def _valid_line(value: object) -> bool:
    return isinstance(value, str) and _SAFE_LINE.fullmatch(value) is not None


def _valid_asn(value: object) -> bool:
    return type(value) is int and 1 <= value <= _MAX


def _valid_neighbor(value: object) -> bool:
    if not isinstance(value, str) or "%" in value:
        return False
    try:
        parsed = ipaddress.ip_address(value)
    except ValueError:
        return False
    return str(parsed) == value


def _classify_match(value: str, exact: bool, list_names: Collection[str]) -> LargeCommunityMatch:
    if value in list_names:
        return LargeCommunityMatch("list-ref", value, exact)
    if re.fullmatch(r"(?:0|[1-9][0-9]{0,9})(?::(?:0|[1-9][0-9]{0,9})){2}", value):
        try:
            return LargeCommunityMatch("literal", triple(value), exact)
        except ConfigError as exc:
            raise _bad() from exc
    if _valid_line(value) and not re.fullmatch(r"[0-9:]+", value):
        return LargeCommunityMatch("expression", value, exact)
    raise _bad()


def validate_frr_large_community(config: FrrLargeCommunityConfig) -> FrrLargeCommunityConfig:
    if not isinstance(config, FrrLargeCommunityConfig):
        raise _bad()
    if not all(
        isinstance(items, tuple) for items in (config.lists, config.route_maps, config.neighbors)
    ):
        raise _bad()

    list_index: dict[str, LargeCommunityList] = {}
    for item in config.lists:
        if (
            not isinstance(item, LargeCommunityList)
            or not _valid_name(item.name)
            or item.name in list_index
            or not isinstance(item.style, str)
            or item.style not in {"standard", "expanded"}
            or not isinstance(item.entries, tuple)
            or not item.entries
        ):
            raise _bad()
        for entry in item.entries:
            if (
                not isinstance(entry, LargeCommunityListEntry)
                or not isinstance(entry.action, str)
                or entry.action not in {"permit", "deny"}
            ):
                raise _bad()
            if item.style == "standard":
                try:
                    triple(entry.value)
                except ConfigError as exc:
                    raise _bad() from exc
            elif not _valid_line(entry.value):
                raise _bad()
        if len(set(item.entries)) != len(item.entries):
            raise _bad()
        list_index[item.name] = item

    map_index: set[tuple[str, int]] = set()
    for item in config.route_maps:
        if (
            not isinstance(item, LargeCommunityRouteMap)
            or not _valid_name(item.name)
            or type(item.sequence) is not int
            or not 1 <= item.sequence <= 65535
            or not isinstance(item.action, str)
            or item.action not in {"permit", "deny"}
            or (item.name, item.sequence) in map_index
            or (item.match is None and item.set_action is None)
        ):
            raise _bad()
        map_index.add((item.name, item.sequence))
        if item.match is not None:
            match = item.match
            if (
                not isinstance(match, LargeCommunityMatch)
                or type(match.exact) is not bool
                or not isinstance(match.kind, str)
                or match.kind not in {"literal", "expression", "list-ref"}
            ):
                raise _bad()
            if (
                not isinstance(match.value, str)
                or _classify_match(match.value, match.exact, list_index.keys()) != match
            ):
                raise _bad()
        if item.set_action is not None:
            setting = item.set_action
            if item.action != "permit":
                raise _bad()
            if (
                not isinstance(setting, LargeCommunitySet)
                or not isinstance(setting.operation, str)
                or setting.operation not in {"replace", "add", "delete"}
            ):
                raise _bad()
            if setting.operation == "delete":
                if (
                    not _valid_name(setting.list_ref)
                    or setting.list_ref not in list_index
                    or setting.values != ()
                ):
                    raise _bad()
            else:
                if setting.list_ref is not None or not isinstance(setting.values, tuple):
                    raise _bad()
                if not 1 <= len(setting.values) <= 32:
                    raise _bad()
                seen: set[str] = set()
                for value in setting.values:
                    try:
                        triple(value)
                    except ConfigError as exc:
                        raise _bad() from exc
                    if value in seen:
                        raise _bad()
                    seen.add(value)

    if config.local_as is None:
        if config.neighbors:
            raise _bad()
    elif not _valid_asn(config.local_as):
        raise _bad()
    seen_neighbors: set[str] = set()
    for neighbor in config.neighbors:
        if (
            not isinstance(neighbor, LargeCommunityNeighbor)
            or not _valid_neighbor(neighbor.address)
            or neighbor.address in seen_neighbors
            or not _valid_asn(neighbor.remote_as)
            or type(neighbor.send_large) is not bool
        ):
            raise _bad()
        seen_neighbors.add(neighbor.address)

    if not (config.lists or config.route_maps or config.local_as is not None):
        raise _bad()
    return config


def parse_frr_large_community(text: str) -> FrrLargeCommunityConfig:
    """Parse documented list, route-map and BGP neighbor large-community forms."""
    if (
        not isinstance(text, str)
        or not text
        or any(not (" " <= char <= "~" or char in "\r\n") for char in text)
    ):
        raise _bad()

    definitions: dict[str, tuple[str, list[LargeCommunityListEntry]]] = {}
    maps: dict[tuple[str, int], dict[str, object]] = {}
    current_map: tuple[str, int] | None = None
    local_as: int | None = None
    neighbors: dict[str, dict[str, object]] = {}
    in_router = False
    router_closed = False

    def close_context() -> None:
        nonlocal current_map, in_router, router_closed
        current_map = None
        if in_router:
            in_router = False
            router_closed = True

    for raw in text.splitlines():
        if not raw.strip():
            continue
        if raw.strip() == "!":
            close_context()
            continue
        if raw.startswith(" "):
            if raw.startswith("  ") or raw != raw.rstrip() or "\t" in raw:
                raise _bad()
            parts = raw[1:].split(" ")
            if not parts or "" in parts or " ".join(parts) != raw[1:]:
                raise _bad()
            if current_map is not None:
                row = maps[current_map]
                if len(parts) == 3 and parts[0] == "match" and parts[1] == "large-community":
                    if "match_value" in row:
                        raise _bad()
                    if parts[-1] == "exact-match":
                        raise _bad()
                    row["match_value"] = parts[2]
                    row["match_exact"] = False
                elif (
                    len(parts) == 4
                    and parts[:2] == ["match", "large-community"]
                    and parts[3] == "exact-match"
                ):
                    if "match_value" in row:
                        raise _bad()
                    row["match_value"] = parts[2]
                    row["match_exact"] = True
                elif parts[:2] == ["set", "large-community"]:
                    if "set_action" in row:
                        raise _bad()
                    values = parts[2:]
                    operation = "replace"
                    if values and values[-1] == "additive":
                        operation = "add"
                        values = values[:-1]
                    if not values or any(
                        v in {"none", "all", "delete", "additive"} for v in values
                    ):
                        raise _bad()
                    row["set_action"] = LargeCommunitySet(operation, tuple(values))
                elif len(parts) == 4 and parts[:3] == ["set", "large-comm-list", "delete"]:
                    if "set_action" in row:
                        raise _bad()
                    row["set_action"] = LargeCommunitySet("delete", (), parts[3])
                else:
                    raise _bad()
            elif in_router:
                if len(parts) == 4 and parts[0] == "neighbor" and parts[2] == "remote-as":
                    address = parts[1]
                    if "remote_as" in neighbors.get(address, {}) or not _UINT.fullmatch(parts[3]):
                        raise _bad()
                    neighbors.setdefault(address, {})["remote_as"] = int(parts[3])
                elif (
                    len(parts) == 4
                    and parts[0] == "neighbor"
                    and parts[2] == "send-community"
                    and parts[3] == "large"
                ):
                    address = parts[1]
                    if address in neighbors and "send_large" in neighbors[address]:
                        raise _bad()
                    neighbors.setdefault(address, {})["send_large"] = True
                else:
                    raise _bad()
            else:
                raise _bad()
            continue

        if raw != raw.strip() or raw != raw.rstrip() or "\t" in raw:
            raise _bad()
        parts = raw.split(" ")
        if "" in parts or " ".join(parts) != raw:
            raise _bad()
        if parts[0] == "bgp":
            if (
                in_router
                or current_map is not None
                or len(parts) != 6
                or parts[:2] != ["bgp", "large-community-list"]
            ):
                raise _bad()
            style, name, action = parts[2:5]
            value = " ".join(parts[5:])
            if (
                style not in {"standard", "expanded"}
                or not _valid_name(name)
                or action not in {"permit", "deny"}
            ):
                raise _bad()
            if style == "standard":
                try:
                    triple(value)
                except ConfigError as exc:
                    raise _bad() from exc
            elif not _valid_line(value):
                raise _bad()
            if name in definitions and definitions[name][0] != style:
                raise _bad()
            definitions.setdefault(name, (style, []))[1].append(
                LargeCommunityListEntry(action, value)
            )
        elif parts[0] == "route-map":
            if (
                in_router
                or current_map is not None
                or len(parts) != 4
                or parts[2] not in {"permit", "deny"}
            ):
                raise _bad()
            name, action = parts[1], parts[2]
            if not _valid_name(name) or not _UINT.fullmatch(parts[3]):
                raise _bad()
            sequence = int(parts[3])
            key = (name, sequence)
            if not 1 <= sequence <= 65535 or key in maps:
                raise _bad()
            maps[key] = {"action": action}
            current_map = key
        elif parts[0] == "router":
            if (
                in_router
                or current_map is not None
                or router_closed
                or len(parts) != 3
                or parts[1] != "bgp"
                or not _UINT.fullmatch(parts[2])
            ):
                raise _bad()
            local_as = int(parts[2])
            in_router = True
        else:
            raise _bad()

    if in_router:
        in_router = False
    list_models = tuple(
        LargeCommunityList(name, style, tuple(entries))
        for name, (style, entries) in definitions.items()
    )
    list_names = set(definitions)
    route_models: list[LargeCommunityRouteMap] = []
    for (name, sequence), row in maps.items():
        match = None
        if "match_value" in row:
            match = _classify_match(str(row["match_value"]), bool(row["match_exact"]), list_names)
        setting = row.get("set_action")
        route_models.append(
            LargeCommunityRouteMap(
                name,
                sequence,
                str(row["action"]),
                match,
                setting if isinstance(setting, LargeCommunitySet) else None,
            )
        )
    neighbor_models: list[LargeCommunityNeighbor] = []
    for address, row in neighbors.items():
        if "remote_as" not in row:
            raise _bad()
        neighbor_models.append(
            LargeCommunityNeighbor(address, row["remote_as"], bool(row.get("send_large", False)))
        )
    config = FrrLargeCommunityConfig(
        list_models, tuple(route_models), local_as, tuple(neighbor_models)
    )
    return validate_frr_large_community(config)


def render_frr_large_community(config: FrrLargeCommunityConfig) -> str:
    """Render a validated config using canonical FRR indentation and ordering."""
    validate_frr_large_community(config)
    lines: list[str] = []
    for item in config.lists:
        for entry in item.entries:
            lines.append(
                f"bgp large-community-list {item.style} {item.name} {entry.action} {entry.value}"
            )
    if config.local_as is not None:
        lines.append(f"router bgp {config.local_as}")
        for neighbor in config.neighbors:
            lines.append(f" neighbor {neighbor.address} remote-as {neighbor.remote_as}")
            if neighbor.send_large:
                lines.append(f" neighbor {neighbor.address} send-community large")
        lines.append("!")
    for item in config.route_maps:
        lines.append(f"route-map {item.name} {item.action} {item.sequence}")
        if item.match is not None:
            lines.append(f" match large-community {item.match.value}")
            if item.match.exact:
                lines[-1] += " exact-match"
        if item.set_action is not None:
            setting = item.set_action
            if setting.operation == "delete":
                lines.append(f" set large-comm-list delete {setting.list_ref}")
            else:
                suffix = " additive" if setting.operation == "add" else ""
                lines.append(f" set large-community {' '.join(setting.values)}{suffix}")
        lines.append("!")
    if not lines:
        raise _bad()
    return "\n".join(lines) + "\n"
