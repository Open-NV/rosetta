"""Strict typed parser for a small standalone FRR split-daemon syntax subset.

This is syntax and configuration validation only. It does not invoke FRR or
claim platform packaging, daemon startup, persistence, or forwarding behavior.
"""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass

from .model import ConfigError

_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]{0,63}\Z")
_UINT = re.compile(r"(?:0|[1-9][0-9]{0,9})\Z")
_IFNAME = re.compile(r"(?:Ethernet|Loopback|eth|lo)(?:0|[1-9][0-9]{0,7})|PortChannel[0-9]{1,4}")
_TAGGED = re.compile(
    r"(?:Vlan|(?:(?:Ethernet|Eth)(?:0|[1-9][0-9]{0,7})|(?:PortChannel|Po)[0-9]{1,4})\.)"
    r"([1-9][0-9]{0,3})"
)


@dataclass(frozen=True)
class Ospf6Interface:
    name: str
    area: str | None = None
    cost: int | None = None
    passive: bool = False
    network: str | None = None
    hello_interval: int | None = None
    dead_interval: int | None = None


@dataclass(frozen=True)
class Ospf6Router:
    router_id: str


@dataclass(frozen=True)
class OspfInterface:
    name: str
    area: str
    cost: int | None = None


@dataclass(frozen=True)
class OspfRouter:
    router_id: str
    maximum_paths: int | None = None
    passive_interfaces: tuple[str, ...] = ()


@dataclass(frozen=True)
class IsisInterface:
    name: str
    process: str
    ipv6: bool = False
    point_to_point: bool = False
    ipv4: bool | None = None
    passive: bool = False
    metric: int | None = None
    hello_interval: int | None = None
    hello_multiplier: int | None = None
    metric_level1: int | None = None
    metric_level2: int | None = None
    hello_interval_level1: int | None = None
    hello_interval_level2: int | None = None
    hello_multiplier_level1: int | None = None
    hello_multiplier_level2: int | None = None
    lfa_level2: bool = False
    lfa_exclude_interfaces: tuple[str, ...] = ()

    def __post_init__(self):
        # Before dual-stack bindings, ipv6=False selected IPv4 implicitly.
        if self.ipv4 is None:
            object.__setattr__(self, "ipv4", not self.ipv6)


@dataclass(frozen=True)
class IsisRouter:
    name: str
    net: str
    level: str | None = None
    metric_style: str | None = None
    ipv6_unicast: bool = False
    lsp_gen_interval: int | None = None
    lsp_refresh_interval: int | None = None
    max_lsp_lifetime: int | None = None
    segment_routing: bool = False
    srgb_start: int | None = None
    srgb_end: int | None = None
    srlb_start: int | None = None
    srlb_end: int | None = None
    node_msd: int | None = None
    prefix_sids: tuple[IsisPrefixSid, ...] = ()


@dataclass(frozen=True)
class IsisPrefixSid:
    prefix: str
    kind: str
    value: int
    flag: str | None = None


@dataclass(frozen=True)
class NexthopGroup:
    name: str
    nexthops: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class PbrMap:
    name: str
    sequence: int
    match_kind: str
    prefix: str
    action_kind: str
    target: str
    interface: str | None = None


@dataclass(frozen=True)
class PbrAttachment:
    interface: str
    policy: str


@dataclass(frozen=True)
class FrrSplitConfig:
    ospf6_interfaces: tuple[Ospf6Interface, ...] = ()
    ospf6_router: Ospf6Router | None = None
    isis_interfaces: tuple[IsisInterface, ...] = ()
    isis_router: IsisRouter | None = None
    nexthop_groups: tuple[NexthopGroup, ...] = ()
    pbr_maps: tuple[PbrMap, ...] = ()
    pbr_attachments: tuple[PbrAttachment, ...] = ()
    ospf_interfaces: tuple[OspfInterface, ...] = ()
    ospf_router: OspfRouter | None = None


def _bad() -> ConfigError:
    return ConfigError("Invalid or unsupported FRR OSPF/IS-IS/PBR configuration")


def _valid_name(value: object) -> bool:
    return isinstance(value, str) and bool(_NAME.fullmatch(value))


def _valid_interface(value: object) -> bool:
    if not isinstance(value, str) or len(value) > 15:
        return False
    if _IFNAME.fullmatch(value):
        return True
    tagged = _TAGGED.fullmatch(value)
    return tagged is not None and int(tagged[1]) <= 4094


def _valid_ip(value: object, version: int | None = None) -> bool:
    if not isinstance(value, str) or "%" in value:
        return False
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False
    return (version is None or address.version == version) and str(address) == value


def _valid_prefix(value: object) -> bool:
    if not isinstance(value, str) or "%" in value:
        return False
    try:
        prefix = ipaddress.ip_network(value, strict=True)
    except ValueError:
        return False
    return str(prefix) == value


def _valid_net(value: object) -> bool:
    if not isinstance(value, str):
        return False
    chunks = value.split(".")
    digits = "".join(chunks)
    return (
        all(re.fullmatch(r"(?:[0-9A-Fa-f]{2}|[0-9A-Fa-f]{4})", chunk) for chunk in chunks)
        and len(chunks[0]) == 2
        and chunks[-1] == "00"
        and len(digits) % 2 == 0
        and 16 <= len(digits) <= 40
    )


_ISIS_LEVEL_OPTIONS = {
    "metric": (0, 16777215),
    "hello-interval": (1, 600),
    "hello-multiplier": (2, 100),
}
_ISIS_SUFFIXES = ("", "_level1", "_level2")
_OSPF6_NETWORKS = ("point-to-point", "point-to-multipoint", "broadcast")


def _validate_level_options(item: IsisInterface) -> None:
    """Check both unqualified and per-level values once for text and model inputs."""
    for option, (lo, hi) in _ISIS_LEVEL_OPTIONS.items():
        key = option.replace("-", "_")
        values = [getattr(item, key + suffix) for suffix in _ISIS_SUFFIXES]
        if values[0] is not None and any(v is not None for v in values[1:]):
            raise _bad()
        if any(v is not None and (type(v) is not int or not lo <= v <= hi) for v in values):
            raise _bad()


def _parse_level_option(current: dict[str, object], parts: list[str]) -> None:
    option = "isis_" + parts[1].replace("-", "_")
    if len(parts) == 4 and parts[2] in ("level-1", "level-2"):
        option += "_" + parts[2].replace("-", "")
    elif len(parts) != 3:
        raise _bad()
    if option in current or not _UINT.fullmatch(parts[-1]):
        raise _bad()
    current[option] = int(parts[-1])


def validate_frr_split(config: FrrSplitConfig) -> FrrSplitConfig:
    if not isinstance(config, FrrSplitConfig):
        raise _bad()
    fields = (
        config.ospf_interfaces,
        config.ospf6_interfaces,
        config.isis_interfaces,
        config.nexthop_groups,
        config.pbr_maps,
        config.pbr_attachments,
    )
    if any(not isinstance(value, tuple) for value in fields):
        raise _bad()

    ospf_names: set[str] = set()
    for item in config.ospf_interfaces:
        if (
            not isinstance(item, OspfInterface)
            or not _valid_interface(item.name)
            or item.name in ospf_names
            or not _valid_ip(item.area, 4)
            or (
                item.cost is not None
                and (type(item.cost) is not int or not 1 <= item.cost <= 65535)
            )
        ):
            raise _bad()
        ospf_names.add(item.name)
    if config.ospf_router is not None:
        router = config.ospf_router
        if (
            not isinstance(router, OspfRouter)
            or not _valid_ip(router.router_id, 4)
            or (
                router.maximum_paths is not None
                and (type(router.maximum_paths) is not int or not 1 <= router.maximum_paths <= 64)
            )
            or not isinstance(router.passive_interfaces, tuple)
            or any(not _valid_interface(name) for name in router.passive_interfaces)
            or len(set(router.passive_interfaces)) != len(router.passive_interfaces)
            or any(name not in ospf_names for name in router.passive_interfaces)
            or not config.ospf_interfaces
        ):
            raise _bad()
    elif config.ospf_interfaces:
        raise _bad()

    ospf6_names: set[str] = set()
    for item in config.ospf6_interfaces:
        if (
            not isinstance(item, Ospf6Interface)
            or not _valid_interface(item.name)
            or item.name in ospf6_names
            or (item.area is not None and not _valid_ip(item.area, 4))
            or (
                item.cost is not None
                and (type(item.cost) is not int or not 1 <= item.cost <= 65535)
            )
            or type(item.passive) is not bool
            or (
                item.area is None
                and item.cost is None
                and not item.passive
                and item.network is None
                and item.hello_interval is None
                and item.dead_interval is None
            )
            or (
                item.network is not None
                and (not isinstance(item.network, str) or item.network not in _OSPF6_NETWORKS)
            )
            or any(
                value is not None and (type(value) is not int or not 1 <= value <= 65535)
                for value in (item.hello_interval, item.dead_interval)
            )
        ):
            raise _bad()
        ospf6_names.add(item.name)
    if config.ospf6_router is not None:
        if not isinstance(config.ospf6_router, Ospf6Router) or not _valid_ip(
            config.ospf6_router.router_id, 4
        ):
            raise _bad()
        if not config.ospf6_interfaces:
            raise _bad()
    elif config.ospf6_interfaces:
        raise _bad()

    if config.isis_router is not None:
        router = config.isis_router
        if (
            not isinstance(router, IsisRouter)
            or not _valid_name(router.name)
            or not _valid_net(router.net)
            or (
                router.level is not None
                and (
                    not isinstance(router.level, str)
                    or router.level not in {"level-1", "level-2-only", "level-1-2"}
                )
            )
            or (
                router.metric_style is not None
                and (
                    not isinstance(router.metric_style, str)
                    or router.metric_style not in {"narrow", "transition", "wide"}
                )
            )
            or type(router.ipv6_unicast) is not bool
            or (
                router.lsp_gen_interval is not None
                and (
                    type(router.lsp_gen_interval) is not int
                    or not 1 <= router.lsp_gen_interval <= 120
                )
            )
            or (
                router.lsp_refresh_interval is not None
                and (
                    type(router.lsp_refresh_interval) is not int
                    or not 1 <= router.lsp_refresh_interval <= 65235
                )
            )
            or (
                router.max_lsp_lifetime is not None
                and (
                    type(router.max_lsp_lifetime) is not int
                    or not 350 <= router.max_lsp_lifetime <= 65535
                )
            )
            or ((router.lsp_refresh_interval is None) != (router.max_lsp_lifetime is None))
            or (router.lsp_refresh_interval is not None and router.lsp_gen_interval is None)
            or (
                router.lsp_refresh_interval is not None
                and router.max_lsp_lifetime is not None
                and router.lsp_refresh_interval >= router.max_lsp_lifetime
            )
            or type(router.segment_routing) is not bool
            or not isinstance(router.prefix_sids, tuple)
        ):
            raise _bad()
        srgb_values = (router.srgb_start, router.srgb_end)
        srlb_values = (router.srlb_start, router.srlb_end)
        if (router.srgb_start is None) != (router.srgb_end is None):
            raise _bad()
        if (router.srlb_start is None) != (router.srlb_end is None):
            raise _bad()
        if router.segment_routing:
            # FRR's standard default SRGB is 16000-23999 when no global block
            # is configured. Keep it implicit in the rendered configuration.
            if router.srlb_start is not None and router.srgb_start is None:
                raise _bad()
            effective_srgb_start = 16000 if router.srgb_start is None else router.srgb_start
            effective_srgb_end = 23999 if router.srgb_end is None else router.srgb_end
        elif (
            any(value is not None for value in (*srgb_values, *srlb_values, router.node_msd))
            or router.prefix_sids
        ):
            raise _bad()
        for start, end in (srgb_values, srlb_values):
            if start is None:
                continue
            if (
                type(start) is not int
                or type(end) is not int
                or not 16 <= start < end <= 1048575
                or end - start + 1 > 65535
            ):
                raise _bad()
        if router.segment_routing:
            # frr-isisd.yang supplies the local block even when it is omitted.
            local_low = 15000 if router.srlb_start is None else router.srlb_start
            local_high = 15999 if router.srlb_end is None else router.srlb_end
            if not (effective_srgb_end < local_low or local_high < effective_srgb_start):
                raise _bad()
        if router.node_msd is not None and (
            type(router.node_msd) is not int or not 1 <= router.node_msd <= 16
        ):
            raise _bad()
        seen_prefixes: set[str] = set()
        seen_sids: set[int] = set()
        for sid in router.prefix_sids:
            if (
                not isinstance(sid, IsisPrefixSid)
                or not _valid_prefix(sid.prefix)
                or sid.prefix in seen_prefixes
                or not isinstance(sid.kind, str)
                or sid.kind not in {"index", "absolute"}
                or type(sid.value) is not int
                or (sid.flag is not None and not isinstance(sid.flag, str))
                or sid.flag not in {None, "no-php-flag", "explicit-null"}
            ):
                raise _bad()
            if sid.kind == "index":
                if (
                    not 0 <= sid.value <= 65535
                    or sid.value > effective_srgb_end - effective_srgb_start
                ):
                    raise _bad()
            elif not effective_srgb_start <= sid.value <= effective_srgb_end:
                raise _bad()
            key = sid.value if sid.kind == "absolute" else effective_srgb_start + sid.value
            if key in seen_sids:
                raise _bad()
            seen_prefixes.add(sid.prefix)
            seen_sids.add(key)
    if bool(config.isis_interfaces) != (config.isis_router is not None):
        raise _bad()
    isis_names: set[str] = set()
    for item in config.isis_interfaces:
        if (
            not isinstance(item, IsisInterface)
            or not _valid_interface(item.name)
            or item.name in isis_names
            or not _valid_name(item.process)
            or item.process != config.isis_router.name
            or type(item.ipv6) is not bool
            or type(item.point_to_point) is not bool
            or type(item.ipv4) is not bool
            or type(item.passive) is not bool
            or type(item.lfa_level2) is not bool
            or not isinstance(item.lfa_exclude_interfaces, tuple)
            or any(
                not _valid_interface(name) or name == item.name
                for name in item.lfa_exclude_interfaces
            )
            or len(set(item.lfa_exclude_interfaces)) != len(item.lfa_exclude_interfaces)
            or (item.lfa_exclude_interfaces and not item.lfa_level2)
            or (item.lfa_level2 and (item.passive or config.isis_router.level == "level-1"))
            or not (item.ipv4 or item.ipv6)
        ):
            raise _bad()
        _validate_level_options(item)
        isis_names.add(item.name)

    group_index: dict[str, NexthopGroup] = {}
    for group in config.nexthop_groups:
        if (
            not isinstance(group, NexthopGroup)
            or not _valid_name(group.name)
            or group.name in group_index
            or not isinstance(group.nexthops, tuple)
            or not group.nexthops
        ):
            raise _bad()
        for hop in group.nexthops:
            if (
                not isinstance(hop, tuple)
                or len(hop) != 2
                or not _valid_ip(hop[0])
                or not _valid_interface(hop[1])
            ):
                raise _bad()
        if len(set(group.nexthops)) != len(group.nexthops):
            raise _bad()
        group_index[group.name] = group

    map_index: dict[str, set[int]] = {}
    for item in config.pbr_maps:
        if (
            not isinstance(item, PbrMap)
            or not _valid_name(item.name)
            or type(item.sequence) is not int
            or not 1 <= item.sequence <= 700
            or not isinstance(item.match_kind, str)
            or item.match_kind not in {"src-ip", "dst-ip"}
            or not _valid_prefix(item.prefix)
            or not isinstance(item.action_kind, str)
            or item.action_kind not in {"nexthop-group", "nexthop"}
            or not isinstance(item.target, str)
        ):
            raise _bad()
        if item.action_kind == "nexthop-group":
            if item.target not in group_index or item.interface is not None:
                raise _bad()
        elif not _valid_ip(item.target) or not _valid_interface(item.interface):
            raise _bad()
        sequences = map_index.setdefault(item.name, set())
        if item.sequence in sequences:
            raise _bad()
        sequences.add(item.sequence)
        version = ipaddress.ip_network(item.prefix).version
        hops = (
            [hop[0] for hop in group_index[item.target].nexthops]
            if item.action_kind == "nexthop-group"
            else [item.target]
        )
        if any(ipaddress.ip_address(hop).version != version for hop in hops):
            raise _bad()
    if bool(config.pbr_maps) != bool(config.pbr_attachments):
        raise _bad()
    attachment_names: set[str] = set()
    for attachment in config.pbr_attachments:
        if (
            not isinstance(attachment, PbrAttachment)
            or not _valid_interface(attachment.interface)
            or attachment.interface in attachment_names
            or not _valid_name(attachment.policy)
            or attachment.policy not in map_index
        ):
            raise _bad()
        attachment_names.add(attachment.interface)
    if not any((config.ospf_router, config.ospf6_router, config.isis_router, config.pbr_maps)):
        raise _bad()
    return config


def parse_frr_split(text: str) -> FrrSplitConfig:
    """Parse the strict subset represented by ``lab/sonic/split/cases.json``."""
    if (
        not isinstance(text, str)
        or not text
        or any(not (" " <= char <= "~" or char in "\r\n") for char in text)
    ):
        raise _bad()

    ospf_interfaces: dict[str, dict[str, object]] = {}
    ospfv2_interfaces: dict[str, dict[str, object]] = {}
    isis_interfaces: dict[str, dict[str, object]] = {}
    pbr_attachments: dict[str, str] = {}
    ospf_router: dict[str, object] | None = None
    ospfv2_router: dict[str, object] | None = None
    isis_router: dict[str, object] | None = None
    groups: dict[str, list[tuple[str, str]]] = {}
    maps: dict[tuple[str, int], dict[str, object]] = {}
    current_type: str | None = None
    current_name: str | None = None
    current: dict[str, object] | list[tuple[str, str]] | None = None

    def finish() -> None:
        nonlocal current, current_type, current_name
        if current_type == "interface" and isinstance(current, dict) and current_name is not None:
            if not current:
                raise _bad()
            if current.keys() & {
                "area",
                "cost",
                "ospf6",
                "network",
                "hello_interval",
                "dead_interval",
            }:
                if current_name in ospf_interfaces:
                    raise _bad()
                ospf_interfaces[current_name] = current.copy()
            if current.keys() & {"ospfv2_area", "ospfv2_cost"}:
                if current_name in ospfv2_interfaces or "ospfv2_area" not in current:
                    raise _bad()
                ospfv2_interfaces[current_name] = current.copy()
            if "point_to_point" in current or any(k.startswith("isis_") for k in current):
                if "isis_name" not in current or current_name in isis_interfaces:
                    raise _bad()
                isis_interfaces[current_name] = current.copy()
            if "pbr" in current:
                if current_name in pbr_attachments:
                    raise _bad()
                pbr_attachments[current_name] = str(current["pbr"])
        if current_type == "router-ospf6" and isinstance(current, dict):
            if set(current) != {"router_id"}:
                raise _bad()
        if current_type == "router-ospf" and isinstance(current, dict):
            if "router_id" not in current:
                raise _bad()
        if current_type == "router-isis" and isinstance(current, dict):
            if "net" not in current:
                raise _bad()
        if current_type == "pbr-map" and isinstance(current, dict):
            if set(current) != {"match", "action"}:
                raise _bad()
        current = None
        current_type = None
        current_name = None

    for raw in text.splitlines():
        if not raw.strip():
            continue
        if raw.strip() == "!":
            finish()
            continue
        if raw.strip() == "exit":
            if current is None:
                raise _bad()
            finish()
            continue
        if raw.startswith(" "):
            if current is None or raw.startswith("  "):
                raise _bad()
            command = raw[1:]
            parts = command.split()
            if not parts or command != " ".join(parts):
                raise _bad()
            if current_type == "interface":
                assert isinstance(current, dict)
                if parts == ["ipv6", "ospf6", "passive"] and "ospf6" not in current:
                    current["ospf6"] = True
                elif len(parts) == 4 and parts[:3] == ["ip", "ospf", "area"]:
                    if "ospfv2_area" in current or not _valid_ip(parts[3], 4):
                        raise _bad()
                    current["ospfv2_area"] = parts[3]
                elif len(parts) == 4 and parts[:3] == ["ip", "ospf", "cost"]:
                    if (
                        "ospfv2_cost" in current
                        or not _UINT.fullmatch(parts[3])
                        or not 1 <= int(parts[3]) <= 65535
                    ):
                        raise _bad()
                    current["ospfv2_cost"] = int(parts[3])
                elif (
                    len(parts) == 4
                    and parts[:3] == ["ipv6", "ospf6", "network"]
                    and parts[3] in _OSPF6_NETWORKS
                    and "network" not in current
                ):
                    current["network"] = parts[3]
                elif (
                    len(parts) == 4
                    and parts[:2] == ["ipv6", "ospf6"]
                    and parts[2] in {"hello-interval", "dead-interval"}
                ):
                    key = parts[2].replace("-", "_")
                    if (
                        key in current
                        or not _UINT.fullmatch(parts[3])
                        or not 1 <= int(parts[3]) <= 65535
                    ):
                        raise _bad()
                    current[key] = int(parts[3])
                elif len(parts) == 4 and parts[:2] == ["ipv6", "ospf6"]:
                    field, value = parts[2:]
                    if field not in {"area", "cost"} or field in current:
                        raise _bad()
                    if field == "area":
                        if not _valid_ip(value, 4):
                            raise _bad()
                        current[field] = value
                    else:
                        if not _UINT.fullmatch(value) or not 1 <= int(value) <= 65535:
                            raise _bad()
                        current[field] = int(value)
                elif (
                    len(parts) == 4
                    and parts[:2] in (["ip", "router"], ["ipv6", "router"])
                    and parts[2] == "isis"
                ):
                    name = parts[3]
                    if not _valid_name(name):
                        raise _bad()
                    key = "isis_ipv6" if parts[0] == "ipv6" else "isis_ipv4"
                    if key in current or ("isis_name" in current and current["isis_name"] != name):
                        raise _bad()
                    current[key] = True
                    current["isis_name"] = name
                elif (
                    parts == ["isis", "network", "point-to-point"]
                    and "point_to_point" not in current
                ):
                    current["point_to_point"] = True
                elif parts == ["isis", "passive"] and "isis_passive" not in current:
                    current["isis_passive"] = True
                elif parts == ["isis", "fast-reroute", "lfa", "level-2"]:
                    if "isis_lfa_level2" in current:
                        raise _bad()
                    current["isis_lfa_level2"] = True
                elif (
                    len(parts) == 7
                    and parts[:5] == ["isis", "fast-reroute", "lfa", "level-2", "exclude"]
                    and parts[5] == "interface"
                    and _valid_interface(parts[6])
                ):
                    excludes = current.setdefault("isis_lfa_exclude_interfaces", [])
                    if not isinstance(excludes, list) or parts[6] in excludes:
                        raise _bad()
                    excludes.append(parts[6])
                elif len(parts) >= 2 and parts[0] == "isis" and parts[1] in _ISIS_LEVEL_OPTIONS:
                    _parse_level_option(current, parts)
                elif len(parts) == 2 and parts[0] == "pbr-policy" and "pbr" not in current:
                    if not _valid_name(parts[1]):
                        raise _bad()
                    current["pbr"] = parts[1]
                else:
                    raise _bad()
            elif current_type == "router-ospf6":
                assert isinstance(current, dict)
                if len(parts) != 3 or parts[:2] != ["ospf6", "router-id"] or "router_id" in current:
                    raise _bad()
                if not _valid_ip(parts[2], 4):
                    raise _bad()
                current["router_id"] = parts[2]
            elif current_type == "router-ospf":
                assert isinstance(current, dict)
                if len(parts) == 3 and parts[:2] == ["ospf", "router-id"]:
                    if "router_id" in current or not _valid_ip(parts[2], 4):
                        raise _bad()
                    current["router_id"] = parts[2]
                elif len(parts) == 2 and parts[0] == "maximum-paths":
                    if (
                        "maximum_paths" in current
                        or not _UINT.fullmatch(parts[1])
                        or not 1 <= int(parts[1]) <= 64
                    ):
                        raise _bad()
                    current["maximum_paths"] = int(parts[1])
                elif len(parts) == 2 and parts[0] == "passive-interface":
                    if not _valid_interface(parts[1]):
                        raise _bad()
                    passive = current.setdefault("passive_interfaces", [])
                    if not isinstance(passive, list) or parts[1] in passive:
                        raise _bad()
                    passive.append(parts[1])
                else:
                    raise _bad()
            elif current_type == "router-isis":
                assert isinstance(current, dict)
                if len(parts) == 2 and parts[0] == "net" and "net" not in current:
                    if not _valid_net(parts[1]):
                        raise _bad()
                    current["net"] = parts[1]
                elif len(parts) == 2 and parts[0] == "is-type" and "level" not in current:
                    if parts[1] not in {"level-1", "level-2-only", "level-1-2"}:
                        raise _bad()
                    current["level"] = parts[1]
                elif (
                    len(parts) == 2
                    and parts[0] == "metric-style"
                    and parts[1] in {"narrow", "transition", "wide"}
                    and "metric_style" not in current
                ):
                    current["metric_style"] = parts[1]
                elif parts == ["segment-routing", "on"] and "segment_routing" not in current:
                    current["segment_routing"] = True
                elif parts[:2] == ["segment-routing", "global-block"]:
                    if "srgb_start" in current or len(parts) not in {4, 7}:
                        raise _bad()
                    nums = parts[2:4]
                    if not all(_UINT.fullmatch(value) for value in nums):
                        raise _bad()
                    start, end = map(int, nums)
                    if not 16 <= start < end <= 1048575 or end - start + 1 > 65535:
                        raise _bad()
                    current.update(srgb_start=start, srgb_end=end)
                    if len(parts) == 7:
                        if parts[4] != "local-block" or not all(
                            _UINT.fullmatch(v) for v in parts[5:7]
                        ):
                            raise _bad()
                        local_start, local_end = map(int, parts[5:7])
                        if (
                            not 16 <= local_start < local_end <= 1048575
                            or local_end - local_start + 1 > 65535
                            or not (end < local_start or local_end < start)
                        ):
                            raise _bad()
                        current.update(srlb_start=local_start, srlb_end=local_end)
                elif (
                    len(parts) == 3
                    and parts[:2] == ["segment-routing", "node-msd"]
                    and "node_msd" not in current
                    and _UINT.fullmatch(parts[2])
                    and 1 <= int(parts[2]) <= 16
                ):
                    current["node_msd"] = int(parts[2])
                elif parts[:2] == ["segment-routing", "prefix"]:
                    if len(parts) not in {5, 6} or not _valid_prefix(parts[2]):
                        raise _bad()
                    if parts[3] == "index" and _UINT.fullmatch(parts[4]):
                        kind, value = "index", int(parts[4])
                    elif parts[3] == "absolute" and _UINT.fullmatch(parts[4]):
                        kind, value = "absolute", int(parts[4])
                    else:
                        raise _bad()
                    flag = parts[5] if len(parts) == 6 else None
                    if flag not in {None, "no-php-flag", "explicit-null"}:
                        raise _bad()
                    sids = current.setdefault("prefix_sids", [])
                    assert isinstance(sids, list)
                    sids.append(IsisPrefixSid(parts[2], kind, value, flag))
                elif parts == ["topology", "ipv6-unicast"] and "ipv6_unicast" not in current:
                    current["ipv6_unicast"] = True
                elif (
                    len(parts) == 2
                    and parts[0] == "lsp-gen-interval"
                    and "lsp_gen_interval" not in current
                    and "lsp_timers" not in current
                ):
                    if not _UINT.fullmatch(parts[1]) or not 1 <= int(parts[1]) <= 120:
                        raise _bad()
                    current["lsp_gen_interval"] = int(parts[1])
                elif parts[:1] == ["lsp-timers"]:
                    if (
                        len(parts) != 7
                        or parts[1] != "gen-interval"
                        or parts[3] != "refresh-interval"
                        or parts[5] != "max-lifetime"
                        or "lsp_timers" in current
                        or "lsp_gen_interval" in current
                        or not all(
                            _UINT.fullmatch(value) for value in (parts[2], parts[4], parts[6])
                        )
                    ):
                        raise _bad()
                    gen, refresh, lifetime = int(parts[2]), int(parts[4]), int(parts[6])
                    if (
                        not 1 <= gen <= 120
                        or not 1 <= refresh <= 65235
                        or not 350 <= lifetime <= 65535
                        or refresh >= lifetime
                    ):
                        raise _bad()
                    current["lsp_timers"] = True
                    current["lsp_gen_interval"] = gen
                    current["lsp_refresh_interval"] = refresh
                    current["max_lsp_lifetime"] = lifetime
                else:
                    raise _bad()
            elif current_type == "nexthop-group":
                assert isinstance(current, list)
                if (
                    len(parts) != 3
                    or parts[0] != "nexthop"
                    or not _valid_ip(parts[1])
                    or not _valid_interface(parts[2])
                ):
                    raise _bad()
                current.append((parts[1], parts[2]))
            elif current_type == "pbr-map":
                assert isinstance(current, dict)
                if (
                    len(parts) == 3
                    and parts[0] == "match"
                    and parts[1] in {"src-ip", "dst-ip"}
                    and "match" not in current
                ):
                    if not _valid_prefix(parts[2]):
                        raise _bad()
                    current["match"] = (parts[1], parts[2])
                elif (
                    len(parts) == 3
                    and parts[:2] == ["set", "nexthop-group"]
                    and "action" not in current
                ):
                    if not _valid_name(parts[2]):
                        raise _bad()
                    current["action"] = ("nexthop-group", parts[2], None)
                elif (
                    len(parts) == 4 and parts[:2] == ["set", "nexthop"] and "action" not in current
                ):
                    if not _valid_ip(parts[2]) or not _valid_interface(parts[3]):
                        raise _bad()
                    current["action"] = ("nexthop", parts[2], parts[3])
                else:
                    raise _bad()
            else:
                raise _bad()
            continue

        if raw != raw.strip() or raw != " ".join(raw.split()):
            raise _bad()
        finish()
        parts = raw.split()
        if len(parts) == 2 and parts[0] == "interface" and _valid_interface(parts[1]):
            current_type, current_name, current = "interface", parts[1], {}
        elif raw == "router ospf6":
            if ospf_router is not None:
                raise _bad()
            ospf_router = {}
            current_type, current = "router-ospf6", ospf_router
        elif raw == "router ospf":
            if ospfv2_router is not None:
                raise _bad()
            ospfv2_router = {}
            current_type, current = "router-ospf", ospfv2_router
        elif len(parts) == 3 and parts[:2] == ["router", "isis"] and _valid_name(parts[2]):
            if isis_router is not None:
                raise _bad()
            isis_router = {"name": parts[2]}
            current_type, current_name, current = "router-isis", parts[2], isis_router
        elif len(parts) == 2 and parts[0] == "nexthop-group" and _valid_name(parts[1]):
            if parts[1] in groups:
                raise _bad()
            groups[parts[1]] = []
            current_type, current_name, current = "nexthop-group", parts[1], groups[parts[1]]
        elif (
            len(parts) == 4
            and parts[0] == "pbr-map"
            and parts[2] == "seq"
            and _valid_name(parts[1])
            and _UINT.fullmatch(parts[3])
        ):
            seq = int(parts[3])
            key = (parts[1], seq)
            if not 1 <= seq <= 700 or key in maps:
                raise _bad()
            maps[key] = {}
            current_type, current = "pbr-map", maps[key]
        else:
            raise _bad()
    finish()

    ospf_items = tuple(
        Ospf6Interface(
            name,
            data.get("area"),
            data.get("cost"),
            data.get("ospf6") is True,
            data.get("network"),
            data.get("hello_interval"),
            data.get("dead_interval"),
        )
        for name, data in sorted(ospf_interfaces.items())
    )
    if ospf_router is not None and set(ospf_router) != {"router_id"}:
        raise _bad()
    ospf_typed = Ospf6Router(str(ospf_router["router_id"])) if ospf_router is not None else None
    ospfv2_items = tuple(
        OspfInterface(name, str(data["ospfv2_area"]), data.get("ospfv2_cost"))
        for name, data in sorted(ospfv2_interfaces.items())
    )
    ospfv2_typed = None
    if ospfv2_router is not None:
        ospfv2_typed = OspfRouter(
            str(ospfv2_router["router_id"]),
            ospfv2_router.get("maximum_paths"),
            tuple(sorted(ospfv2_router.get("passive_interfaces", []))),
        )

    isis_typed = None
    if isis_router is not None:
        isis_typed = IsisRouter(
            str(isis_router["name"]),
            str(isis_router["net"]),
            isis_router.get("level"),
            isis_router.get("metric_style"),
            isis_router.get("ipv6_unicast") is True,
            isis_router.get("lsp_gen_interval"),
            isis_router.get("lsp_refresh_interval"),
            isis_router.get("max_lsp_lifetime"),
            isis_router.get("segment_routing") is True,
            isis_router.get("srgb_start"),
            isis_router.get("srgb_end"),
            isis_router.get("srlb_start"),
            isis_router.get("srlb_end"),
            isis_router.get("node_msd"),
            tuple(isis_router.get("prefix_sids", [])),
        )
    isis_items = tuple(
        IsisInterface(
            name,
            str(data["isis_name"]),
            ipv6=data.get("isis_ipv6") is True,
            point_to_point=data.get("point_to_point") is True,
            ipv4=data.get("isis_ipv4") is True,
            passive=data.get("isis_passive") is True,
            lfa_level2=data.get("isis_lfa_level2") is True,
            lfa_exclude_interfaces=tuple(data.get("isis_lfa_exclude_interfaces", [])),
            **{
                key.removeprefix("isis_"): value
                for key, value in data.items()
                if key.startswith(("isis_metric", "isis_hello_"))
            },
        )
        for name, data in sorted(isis_interfaces.items())
    )
    group_items = tuple(NexthopGroup(name, tuple(hops)) for name, hops in sorted(groups.items()))
    map_items = tuple(
        PbrMap(
            name,
            seq,
            data["match"][0],
            data["match"][1],
            data["action"][0],
            data["action"][1],
            data["action"][2],
        )
        for (name, seq), data in sorted(maps.items())
    )
    attachment_items = tuple(
        PbrAttachment(name, policy) for name, policy in sorted(pbr_attachments.items())
    )
    return validate_frr_split(
        FrrSplitConfig(
            ospf_items,
            ospf_typed,
            isis_items,
            isis_typed,
            group_items,
            map_items,
            attachment_items,
            ospfv2_items,
            ospfv2_typed,
        )
    )


def render_frr_split(config: FrrSplitConfig) -> str:
    """Render a validated config in deterministic canonical order."""
    validate_frr_split(config)
    lines: list[str] = []
    for item in config.ospf_interfaces:
        lines.append(f"interface {item.name}")
        lines.append(f" ip ospf area {item.area}")
        if item.cost is not None:
            lines.append(f" ip ospf cost {item.cost}")
        lines.append("!")
    if config.ospf_router is not None:
        router = config.ospf_router
        lines.extend(("router ospf", f" ospf router-id {router.router_id}"))
        if router.maximum_paths is not None:
            lines.append(f" maximum-paths {router.maximum_paths}")
        lines.extend(f" passive-interface {name}" for name in router.passive_interfaces)
        lines.append("!")
    for item in config.ospf6_interfaces:
        lines.append(f"interface {item.name}")
        if item.area is not None:
            lines.append(f" ipv6 ospf6 area {item.area}")
        if item.cost is not None:
            lines.append(f" ipv6 ospf6 cost {item.cost}")
        if item.passive:
            lines.append(" ipv6 ospf6 passive")
        if item.network is not None:
            lines.append(f" ipv6 ospf6 network {item.network}")
        if item.hello_interval is not None:
            lines.append(f" ipv6 ospf6 hello-interval {item.hello_interval}")
        if item.dead_interval is not None:
            lines.append(f" ipv6 ospf6 dead-interval {item.dead_interval}")
        lines.append("!")
    if config.ospf6_router is not None:
        lines.extend(("router ospf6", f" ospf6 router-id {config.ospf6_router.router_id}", "!"))
    for item in config.isis_interfaces:
        lines.extend((f"interface {item.name}",))
        if item.ipv4:
            lines.append(f" ip router isis {item.process}")
        if item.ipv6:
            lines.append(f" ipv6 router isis {item.process}")
        if item.point_to_point:
            lines.append(" isis network point-to-point")
        if item.passive:
            lines.append(" isis passive")
        if item.lfa_level2:
            lines.append(" isis fast-reroute lfa level-2")
            for excluded in item.lfa_exclude_interfaces:
                lines.append(f" isis fast-reroute lfa level-2 exclude interface {excluded}")
        for option in _ISIS_LEVEL_OPTIONS:
            for suffix, level in zip(_ISIS_SUFFIXES, ("", " level-1", " level-2"), strict=True):
                value = getattr(item, option.replace("-", "_") + suffix)
                if value is not None:
                    lines.append(f" isis {option}{level} {value}")
        lines.append("!")
    if config.isis_router is not None:
        router = config.isis_router
        lines.extend((f"router isis {router.name}", f" net {router.net}"))
        if router.level is not None:
            lines.append(f" is-type {router.level}")
        if router.metric_style is not None:
            lines.append(f" metric-style {router.metric_style}")
        if router.ipv6_unicast:
            lines.append(" topology ipv6-unicast")
        if router.segment_routing:
            lines.append(" segment-routing on")
            if router.srgb_start is not None:
                lines.append(
                    f" segment-routing global-block {router.srgb_start} {router.srgb_end}"
                    + (
                        f" local-block {router.srlb_start} {router.srlb_end}"
                        if router.srlb_start is not None
                        else ""
                    )
                )
            if router.node_msd is not None:
                lines.append(f" segment-routing node-msd {router.node_msd}")
            for sid in sorted(
                router.prefix_sids, key=lambda value: (value.prefix, value.kind, value.value)
            ):
                command = f" segment-routing prefix {sid.prefix} {sid.kind} {sid.value}"
                if sid.flag is not None:
                    command += f" {sid.flag}"
                lines.append(command)
        if router.lsp_gen_interval is not None:
            if router.lsp_refresh_interval is None and router.max_lsp_lifetime is None:
                lines.append(f" lsp-gen-interval {router.lsp_gen_interval}")
            else:
                lines.append(
                    " lsp-timers gen-interval "
                    f"{router.lsp_gen_interval} refresh-interval {router.lsp_refresh_interval} "
                    f"max-lifetime {router.max_lsp_lifetime}"
                )
        lines.append("!")
    for group in config.nexthop_groups:
        lines.append(f"nexthop-group {group.name}")
        lines.extend(f" nexthop {address} {interface}" for address, interface in group.nexthops)
        lines.append("!")
    for item in config.pbr_maps:
        lines.extend(
            (f"pbr-map {item.name} seq {item.sequence}", f" match {item.match_kind} {item.prefix}")
        )
        if item.action_kind == "nexthop-group":
            lines.append(f" set nexthop-group {item.target}")
        else:
            lines.append(f" set nexthop {item.target} {item.interface}")
        lines.append("!")
    for attachment in config.pbr_attachments:
        lines.extend((f"interface {attachment.interface}", f" pbr-policy {attachment.policy}", "!"))
    return "\n".join(lines) + "\n"
