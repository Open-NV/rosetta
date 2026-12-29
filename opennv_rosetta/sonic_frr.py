"""SONiC CONFIG_DB rows handled by frrcfgd. No standalone vtysh input."""

from __future__ import annotations

import re
from dataclasses import dataclass
from ipaddress import IPv4Address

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
    "IGMP_INTERFACE": Table("sonic-igmp-join", ("interface", "group", "source"), flags=("enable",)),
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
    incompatible = set()
    for query in data.get("sonic-igmp-query", []):
        settings = query.get("config", {})
        if settings.get("version") == 2 or settings.get("enabled") is False:
            incompatible.add(query["interface"])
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
            if table.collection == "sonic-igmp-join":
                if row["interface"] in incompatible:
                    raise ConfigError("A source-specific join requires IGMPv3 on its interface")
                if cfg != {"enable": True} or cfg["enable"] is not True:
                    raise ConfigError("Only explicit positive IGMP joins are modeled")
                group = IPv4Address(ip(row["group"], family=4))
                source = IPv4Address(ip(row["source"], family=4))
                if not group.is_multicast or str(group) != row["group"]:
                    raise ConfigError("Expected a canonical IPv4 multicast group")
                if (
                    str(source) != row["source"]
                    or source.packed[0] in {0, 127}
                    or source.packed[0] >= 224
                ):
                    raise ConfigError("Expected a unicast IGMP source")
            if table.collection == "sonic-igmp-query":
                if "version" in cfg and cfg["version"] not in (2, 3):
                    raise ConfigError("SONiC IGMP version must be 2 or 3")
                for field, lower, upper in (
                    ("query-interval", 1, 65535),
                    ("query-max-response-time", 1, 65535),
                    ("last-member-query-count", 1, 255),
                    ("last-member-query-interval", 1, 65535),
                ):
                    if field in cfg and not lower <= cfg[field] <= upper:
                        raise ConfigError(
                            "SONiC IGMP timer or count is outside the FRR 10.7.1 range"
                        )
                query_interval = cfg.get("query-interval", 125)
                query_max_response_time = cfg.get("query-max-response-time", 100)
                if query_interval * 10 <= query_max_response_time:
                    raise ConfigError("SONiC IGMP query interval must exceed query response time")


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


def check_ospf_template(text: str) -> dict:
    """Reject known hazards in the specific SONiC static OSPF template path.

    This does not evaluate a daemon, dynamic updates, or other CONFIG_DB tables.
    Return structural issue codes only, without copying VRFs or address values.
    """
    import json

    from .model import ROOT
    from .native import decode_json
    from .parsers import parse

    source = decode_json(text)
    if not isinstance(source, dict):
        raise ConfigError("Expected an OSPF CONFIG_DB object")
    chosen = {name: value for name, value in source.items() if "OSPF" in name.upper()}
    if not chosen or not all(name in TABLES and name.startswith("OSPFV2_") for name in chosen):
        raise ConfigError("Expected only modeled OSPFv2 tables in the OSPF subset")
    projection = parse("sonic", json.dumps(chosen))[ROOT].get("routing", {}).get("sonic-frr")
    if not projection:
        raise ConfigError("Expected populated OSPFv2 tables")
    issues = ospf_template_issues(projection)
    return {
        "template_revision": "cbd805516d447590cbfaa934ee0a444a66673b2f",
        "checked_ospf_tables": len(chosen),
        "unchecked_other_tables": len(source) - len(chosen),
        "issues": sorted(issues),
        "passed_known_checks": not issues,
        "effective_behavior_verified": False,
    }


def ospf_template_issues(projection: dict) -> set[str]:
    """Inspect validated SONiC FRR rows together, including after a model overlay."""
    routers = projection.get("sonic-ospf-router", [])
    instances = {r["vrf"] for r in routers}
    issues = set()
    if not instances:
        issues.add("missing-router")
    for row in routers:
        cfg = row["config"]
        if cfg.get("passive-interface-default") is False:
            issues.add("false-passive-rendered-enabled")
        if "spf-throttle-delay" in cfg:
            issues.add("spf-argument-order-needs-review")
    for name in ("sonic-ospf-area", "sonic-ospf-network", "sonic-ospf-range", "sonic-ospf-passive"):
        for row in projection.get(name, []):
            # This template iterates every scoped child for every instance.
            if row["vrf"] not in instances:
                issues.add("unresolved-router")
            if instances - {row["vrf"]}:
                issues.add("child-repeated-across-vrfs")
    for row in projection.get("sonic-ospf-link", []):
        cfg = row["config"]
        instance = cfg.get("vrf-name", "default")
        if instance not in instances:
            issues.add("unresolved-interface-router")
        if instance != "default" or len(instances) > 1:
            issues.add("interface-vrf-not-in-template")
        if row["address"] != "0.0.0.0" and "bfd-enable" in cfg:
            issues.add("interface-bfd-address-not-in-template")
    return issues
