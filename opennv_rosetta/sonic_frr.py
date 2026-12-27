"""SONiC CONFIG_DB rows handled by frrcfgd. No standalone vtysh input."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .model import ConfigError, ip
from .sonic import interface_table, vrf_name


@dataclass(frozen=True)
class Table:
    collection: str
    keys: tuple[str, ...]
    numbers: tuple[str, ...] = ()
    flags: tuple[str, ...] = ()
    labels: tuple[str, ...] = ()


TABLES = {
    "OSPFV2_ROUTER": Table(
        "sonic-ospf-router",
        ("vrf",),
        (
            "auto-cost-reference-bandwidth",
            "max-metric-on-shutdown",
            "max-metric-on-startup",
            "write-multiplier",
            "lsa-refresh-timer",
            "lsa-min-arrival-timer",
            "lsa-min-interval-timer",
            "spf-initial-delay",
            "spf-maximum-delay",
            "spf-throttle-delay",
            "default-metric",
            "distance-all",
            "distance-external",
            "distance-inter-area",
            "distance-intra-area",
        ),
        ("passive-interface-default", "ospf-rfc1583-compatible", "max-metric-administrative"),
        ("router-id",),
    ),
    "OSPFV2_ROUTER_AREA": Table(
        "sonic-ospf-area",
        ("vrf", "area-id"),
        ("stub-default-cost",),
        flags=("stub", "stub-no-summary"),
        labels=("import-list", "export-list", "filter-list-in", "filter-list-out"),
    ),
    "OSPFV2_ROUTER_AREA_NETWORK": Table("sonic-ospf-network", ("vrf", "area-id", "prefix")),
    "OSPFV2_ROUTER_AREA_POLICY_ADDRESS_RANGE": Table(
        "sonic-ospf-range", ("vrf", "area-id", "prefix"), ("metric",), ("advertise",)
    ),
    "OSPFV2_ROUTER_PASSIVE_INTERFACE": Table("sonic-ospf-passive", ("vrf", "interface", "address")),
    "OSPFV2_INTERFACE": Table(
        "sonic-ospf-link",
        ("interface", "address"),
        (
            "metric",
            "dead-interval",
            "hello-interval",
            "priority",
            "transmit-delay",
            "retransmission-interval",
        ),
        ("bfd-enable",),
        ("area-id", "network-type", "vrf_name"),
    ),
    "PIM_GLOBALS": Table(
        "sonic-pim-global",
        ("vrf", "family"),
        ("join-prune-interval", "keep-alive-timer"),
        ("ecmp-enabled", "ecmp-rebalance-enabled"),
        ("ssm-ranges",),
    ),
    "PIM_INTERFACE": Table(
        "sonic-pim-link",
        ("vrf", "family", "interface"),
        ("dr-priority",),
        ("bfd-enabled",),
        ("mode",),
    ),
    "IGMP_INTERFACE_QUERY": Table(
        "sonic-igmp-query",
        ("interface",),
        (
            "version",
            "query-interval",
            "query-max-response-time",
            "last-member-query-count",
            "last-member-query-interval",
        ),
        ("enabled",),
    ),
}
SPF = {"spf-initial-delay", "spf-maximum-delay", "spf-throttle-delay"}


def _decode(table, raw_name, value):
    if not isinstance(value, str):
        raise ConfigError("Expected SONiC FRR field strings")
    if raw_name in table.numbers:
        if not re.fullmatch(r"0|[1-9][0-9]{0,9}", value):
            raise ConfigError("Expected canonical unsigned SONiC FRR field")
        return int(value)
    if raw_name in table.flags and value in ("true", "false"):
        return value == "true"
    if raw_name in table.labels:
        return value
    raise ConfigError("Unsupported SONiC FRR field or value")


def consume(data, name, key, fields):
    if name not in TABLES:
        return False
    table = TABLES[name]
    pieces = key.split("|")
    if len(pieces) != len(table.keys) or any(not piece for piece in pieces):
        raise ConfigError("Incorrect composite SONiC FRR key")
    row = dict(zip(table.keys, pieces, strict=True))
    if fields:
        row["config"] = {
            native.replace("_", "-"): _decode(table, native, value)
            for native, value in fields.items()
        }
    data.setdefault(table.collection, []).append(row)
    return True


def validate(data):
    for table in TABLES.values():
        for row in data.get(table.collection, []):
            cfg = row.get("config", {})
            if not cfg and table.collection not in {
                "sonic-ospf-network",
                "sonic-ospf-passive",
                "sonic-ospf-range",
            }:
                raise ConfigError("Missing SONiC FRR attributes")
            if "vrf" in row:
                vrf_name(row["vrf"])
            if "vrf-name" in cfg:
                vrf_name(cfg["vrf-name"])
            if "interface" in row:
                interface_table(row["interface"])
            for obj, field in (
                (row, "address"),
                (row, "area-id"),
                (cfg, "router-id"),
                (cfg, "area-id"),
            ):
                if field in obj and ip(obj[field], family=4) != obj[field]:
                    raise ConfigError("Expected dotted-quad SONiC FRR address or area")
            if "prefix" in row and ip(row["prefix"], "network", 4) != row["prefix"]:
                raise ConfigError("Noncanonical SONiC OSPF network")
            if "stub" in cfg and "stub-no-summary" in cfg:
                raise ConfigError("Choose a single SONiC stub area mode")
            if "metric" in cfg and cfg.get("advertise") is False:
                raise ConfigError("A SONiC suppressed summary cannot also set metric")
            if cfg.keys() & SPF and not cfg.keys() >= SPF:
                raise ConfigError("SONiC SPF throttling requires all three timer fields")
            if "dead-interval" in cfg and cfg.get("hello-interval", 0) >= cfg["dead-interval"]:
                raise ConfigError("OSPF dead interval must exceed hello interval")
            if cfg.get("ecmp-rebalance-enabled") and cfg.get("ecmp-enabled") is False:
                raise ConfigError("Cannot rebalance PIM with ECMP explicitly disabled")


def render(data):
    db = {}
    for name, table in TABLES.items():
        for row in data.get(table.collection, []):
            key = "|".join(row[k] for k in table.keys)
            attrs = {}
            for field, value in row.get("config", {}).items():
                native = "vrf_name" if field == "vrf-name" else field
                attrs[native] = str(value).lower() if type(value) is bool else str(value)
            db.setdefault(name, {})[key] = attrs
    return db
