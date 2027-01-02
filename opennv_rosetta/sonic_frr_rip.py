"""Offline YANG-validated adapter for the FRR RIP/RIPng file subset.

The model describes FRR daemon configuration only. It is not SONiC
CONFIG_DB, and it makes no claim that a SONiC distribution runs FRR.
"""

from __future__ import annotations

import json
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from .frr_rip import (
    DistributeFilter,
    FpmConfig,
    FrrRipConfig,
    PrefixEntry,
    PrefixList,
    RipProtocol,
    SplitHorizon,
    parse_frr_rip,
    render_frr_rip,
    validate_frr_rip,
)
from .model import ConfigError

ROOT = "opennv-sonic-frr-rip:rip-config"


def _bad() -> ConfigError:
    return ConfigError("Invalid FRR RIP YANG data")


@lru_cache(maxsize=1)
def _schema() -> DataModel:
    folder = Path(__file__).with_name("yang")
    return DataModel.from_file(str(folder / "frr-rip-library.json"), [str(folder)])


def _typed(candidate: dict) -> FrrRipConfig:
    data = candidate[ROOT]
    prefix_lists = tuple(
        PrefixList(
            family=row["family"],
            name=row["name"],
            entries=tuple(
                PrefixEntry(
                    sequence=entry["sequence"],
                    action=entry["action"],
                    prefix=entry["prefix"],
                    ge=entry.get("ge"),
                    le=entry.get("le"),
                )
                for entry in row["entry"]
            ),
        )
        for row in data.get("prefix-list", [])
    )
    protocols = tuple(
        RipProtocol(
            kind=row["kind"],
            networks=tuple(row["network"]),
            passive_interfaces=tuple(row.get("passive-interface", [])),
            timers=(
                tuple(row["timers"][key] for key in ("update", "timeout", "garbage"))
                if "timers" in row
                else None
            ),
            filters=tuple(
                DistributeFilter(
                    family="ipv4" if row["kind"] == "rip" else "ipv6",
                    prefix_list=item["prefix-list"],
                    direction=item["direction"],
                    interface=item["interface"],
                )
                for item in row.get("filter", [])
            ),
            version=row.get("version"),
            split_horizon=tuple(
                SplitHorizon(interface=item["interface"], mode=item["mode"])
                for item in row.get("split-horizon", [])
            ),
        )
        for row in data["protocol"]
    )
    fpm = None
    if "fpm" in data:
        fpm = FpmConfig(**{key.replace("-", "_"): value for key, value in data["fpm"].items()})
    return FrrRipConfig(prefix_lists=prefix_lists, protocols=protocols, fpm=fpm)


def validate(candidate: object) -> dict:
    """Return a copy of strict YANG and FRR-subset validated JSON data."""
    if not isinstance(candidate, dict) or set(candidate) != {ROOT}:
        raise _bad()
    try:
        node = _schema().from_raw(deepcopy(candidate))
        node.validate(ctype=ContentType.config)
        checked = node.raw_value()
        if json.dumps(checked, sort_keys=True) != json.dumps(candidate, sort_keys=True):
            raise _bad()
        config = validate_frr_rip(_typed(checked))
        # Omitted optional lists have no FRR command. Never silently discard an
        # explicit empty list when converting JSON back into a routing file.
        if _model(config) != checked:
            raise _bad()
    except ConfigError:
        raise _bad() from None
    except (
        YangsonException,
        TypeError,
        AttributeError,
        ValueError,
        KeyError,
        IndexError,
        RecursionError,
    ):
        raise _bad() from None
    return checked


def _model(config: FrrRipConfig) -> dict:
    prefix_lists = []
    for item in config.prefix_lists:
        prefix_lists.append(
            {
                "family": item.family,
                "name": item.name,
                "entry": [
                    {
                        "sequence": entry.sequence,
                        "action": entry.action,
                        "prefix": entry.prefix,
                        **({"ge": entry.ge} if entry.ge is not None else {}),
                        **({"le": entry.le} if entry.le is not None else {}),
                    }
                    for entry in item.entries
                ],
            }
        )
    protocols = []
    for item in config.protocols:
        row = {"kind": item.kind, "network": list(item.networks)}
        if item.passive_interfaces:
            row["passive-interface"] = list(item.passive_interfaces)
        if item.timers is not None:
            row["timers"] = dict(zip(("update", "timeout", "garbage"), item.timers, strict=True))
        if item.version is not None:
            row["version"] = item.version
        if item.filters:
            row["filter"] = [
                {
                    "direction": filter_item.direction,
                    "interface": filter_item.interface,
                    "prefix-list": filter_item.prefix_list,
                }
                for filter_item in item.filters
            ]
        if item.split_horizon:
            row["split-horizon"] = [
                {"interface": horizon.interface, "mode": horizon.mode}
                for horizon in item.split_horizon
            ]
        protocols.append(row)
    result = {"protocol": protocols}
    if config.fpm is not None:
        result["fpm"] = {
            key.replace("_", "-"): value
            for key, value in vars(config.fpm).items()
            if value is not None
        }
    if prefix_lists:
        result["prefix-list"] = prefix_lists
    return {ROOT: result}


def parse(text: str) -> dict:
    """Parse FRR RIP/RIPng config text into the validated YANG JSON model."""
    try:
        return validate(_model(parse_frr_rip(text)))
    except ConfigError:
        raise _bad() from None
    except (TypeError, ValueError, AttributeError, KeyError, IndexError):
        raise _bad() from None


def render(candidate: object) -> str:
    """Render validated YANG JSON to canonical FRR configuration text."""
    return render_frr_rip(_typed(validate(candidate)))
