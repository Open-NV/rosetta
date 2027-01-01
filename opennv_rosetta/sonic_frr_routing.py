"""Strict YANG-backed JSON adapter for the bounded standalone FRR routing subset."""

from __future__ import annotations

import json
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from .frr_split import (
    FrrSplitConfig,
    IsisInterface,
    IsisPrefixSid,
    IsisRouter,
    NexthopGroup,
    Ospf6Interface,
    Ospf6Router,
    OspfInterface,
    OspfRouter,
    PbrAttachment,
    PbrMap,
    parse_frr_split,
    render_frr_split,
    validate_frr_split,
)
from .model import ConfigError

ROOT = "opennv-sonic-frr-routing:routing-config"
_BAD = "Invalid or unsupported standalone SONiC FRR routing configuration"


def _bad() -> ConfigError:
    return ConfigError(_BAD)


@lru_cache(maxsize=1)
def _schema() -> DataModel:
    folder = Path(__file__).with_name("yang")
    return DataModel.from_file(str(folder / "frr-routing-library.json"), [str(folder)])


def _leaves(record, *, omit=()):
    """FRR dataclass names match the YANG leaves after underscore conversion."""
    return {
        name.replace("_", "-"): list(value) if isinstance(value, tuple) else value
        for name, value in vars(record).items()
        if name not in omit and value is not None and value is not False and value != ()
    }


def _to_json(config: FrrSplitConfig) -> dict:
    body = {
        "ospf6-interface": [_leaves(x) for x in config.ospf6_interfaces],
        "ospf-interface": [_leaves(x) for x in config.ospf_interfaces],
        "isis-interface": [_leaves(x) for x in config.isis_interfaces],
        "nexthop-group": [
            {
                "name": group.name,
                "nexthop": [
                    {"address": address, "interface": interface}
                    for address, interface in group.nexthops
                ],
            }
            for group in config.nexthop_groups
        ],
        "pbr-map": [_leaves(x) for x in config.pbr_maps],
        "pbr-attachment": [_leaves(x) for x in config.pbr_attachments],
    }
    if config.ospf6_router:
        body["ospf6-router"] = _leaves(config.ospf6_router)
    if config.ospf_router:
        body["ospf-router"] = _leaves(config.ospf_router)
    if config.isis_router:
        router = config.isis_router
        row = _leaves(router, omit=("prefix_sids",))
        if router.prefix_sids:
            row["prefix-sid"] = [_leaves(x) for x in router.prefix_sids]
        body["isis-router"] = row
    return {ROOT: {k: v for k, v in body.items() if v}}


def _params(row):
    return {name.replace("-", "_"): value for name, value in row.items()}


def _from_json(candidate: dict) -> FrrSplitConfig:
    body = candidate[ROOT]
    isis = None
    ospf_router = None
    if "ospf-router" in body:
        router = _params(body["ospf-router"])
        router["passive_interfaces"] = tuple(router.get("passive_interfaces", ()))
        ospf_router = OspfRouter(**router)
    if "isis-router" in body:
        router = _params(body["isis-router"])
        sids = tuple(IsisPrefixSid(**sid) for sid in router.pop("prefix_sid", ()))
        isis = IsisRouter(prefix_sids=sids, **router)
    interfaces = []
    for item in body.get("isis-interface", ()):
        fields = _params(item)
        if "lfa_exclude_interfaces" in fields:
            fields["lfa_exclude_interfaces"] = tuple(fields["lfa_exclude_interfaces"])
        # Older Python callers can use the dataclass's implicit IPv4 binding.
        # A structured input must explicitly identify each enabled family.
        fields.setdefault("ipv4", False)
        interfaces.append(IsisInterface(**fields))
    return FrrSplitConfig(
        ospf_interfaces=tuple(
            OspfInterface(**_params(item)) for item in body.get("ospf-interface", ())
        ),
        ospf_router=ospf_router,
        ospf6_interfaces=tuple(
            Ospf6Interface(**_params(item)) for item in body.get("ospf6-interface", ())
        ),
        ospf6_router=(
            Ospf6Router(**_params(body["ospf6-router"])) if "ospf6-router" in body else None
        ),
        isis_interfaces=tuple(interfaces),
        isis_router=isis,
        nexthop_groups=tuple(
            NexthopGroup(
                group["name"], tuple((n["address"], n["interface"]) for n in group["nexthop"])
            )
            for group in body.get("nexthop-group", ())
        ),
        pbr_maps=tuple(PbrMap(**_params(item)) for item in body.get("pbr-map", ())),
        pbr_attachments=tuple(PbrAttachment(**item) for item in body.get("pbr-attachment", ())),
    )


def validate(candidate: object) -> None:
    """Validate exact JSON shape, YANG types, and native FRR invariants."""
    if not isinstance(candidate, dict) or set(candidate) != {ROOT}:
        raise _bad()
    try:
        node = _schema().from_raw(deepcopy(candidate))
        node.validate(ctype=ContentType.config)
        if json.dumps(node.raw_value(), sort_keys=True) != json.dumps(candidate, sort_keys=True):
            raise _bad()
        config = _from_json(candidate)
        validate_frr_split(config)
        if _to_json(config) != candidate:
            raise _bad()
    except (
        YangsonException,
        TypeError,
        AttributeError,
        KeyError,
        ValueError,
        OverflowError,
        RecursionError,
        IndexError,
    ):
        raise _bad() from None


def parse(text: str) -> dict:
    try:
        candidate = _to_json(parse_frr_split(text))
        validate(candidate)
        return candidate
    except (ConfigError, TypeError, ValueError, AttributeError, KeyError, OverflowError):
        raise _bad() from None


def render(candidate: dict) -> str:
    validate(candidate)
    try:
        return render_frr_split(_from_json(candidate))
    except (ConfigError, TypeError, ValueError, AttributeError, KeyError, OverflowError):
        raise _bad() from None
