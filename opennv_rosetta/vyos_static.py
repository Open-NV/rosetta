"""VyOS static IP paths and discard actions, scoped independently per destination table."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from ipaddress import ip_address, ip_network

from .model import ConfigError, ip
from .vyos_interface_route import check_interface, check_vrf_name

DISCARD = {"blackhole", "reject"}
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


def _number(text, limit):
    if not re.fullmatch(r"[1-9][0-9]{0,9}", text) or int(text) > limit:
        raise ConfigError("Invalid static path number")
    return int(text)


def _setting(parts, family):
    match parts:
        case []:
            return "path", None
        case ["disable"]:
            return "disabled", True
        case ["distance", value]:
            return "distance", _number(value, 255)
        case ["tag", value]:
            return "tag", _number(value, 4294967295)
        case ["interface", name]:
            return "interface", name
        case ["vrf", name]:
            return "next-hop-vrf", name
        case ["bfd"]:
            return "bfd", {}
        case ["bfd", "profile", name]:
            return "profile-name", name
        case ["bfd", "multi-hop", "source-address", addr]:
            return "multi-hop-source", ip(addr, family=family)
    raise ConfigError("Unsupported VyOS static path option")


@dataclass
class Projection:
    # Index by canonical IP keys. Keep encounter order for both global and scoped routes.
    paths: dict = field(default_factory=dict)
    seen: set = field(default_factory=set)

    def consume(self, rows, vrf, kind, prefix, parts):
        family = 4 if kind == "route" else 6
        match parts:
            case ["next-hop", address, *tail]:
                hop = ip(address, family=family)
            case [("blackhole" | "reject") as hop, *tail]:
                pass
            case _:
                return False
        network = ip(prefix, "network", family)
        key = (vrf, network, hop)
        leaf, value = _setting(tail, family)
        row = self.paths.get(key)
        if row is None:
            row = self.paths[key] = {"prefix": network, "next-hop": hop}
            if vrf is not None:
                row["vrf"] = vrf
                if hop in DISCARD:
                    row["profile"] = "vyos"
            rows.append(row)
        elif leaf == "path" or (key, "path") in self.seen or (key, leaf) in self.seen:
            raise ConfigError("Duplicate or ambiguous VyOS static path")
        self.seen.add((key, leaf))
        if leaf == "path":
            return True
        row["profile"] = "vyos"
        if leaf == "distance":
            row[leaf] = value
            return True
        data = row.setdefault("vyos-options", {})
        if leaf in {"profile-name", "multi-hop-source"}:
            if (key, "bfd") in self.seen:
                raise ConfigError("Redundant bare BFD path")
            data.setdefault("bfd", {})[leaf] = value
        else:
            if leaf == "bfd" and leaf in data:
                raise ConfigError("Redundant bare BFD path")
            data[leaf] = value
        return True


def validate(row):
    hop = row["next-hop"]
    discard = hop in DISCARD
    if "vrf" in row:
        check_vrf_name(row["vrf"], "destination VRF")
        if row["vrf"] == "default":
            raise ConfigError("Use global routing syntax for the default table")
    if (
        row.get("profile") != "vyos"
        or hop == "Null0"
        or row.keys() - {"profile", "prefix", "next-hop", "vrf", "distance", "vyos-options"}
        or not (discard and "vrf" in row or {"distance", "vyos-options"} & row.keys())
    ):
        raise ConfigError("Invalid VyOS route profile or options")
    if "distance" in row and (type(row["distance"]) is not int or not 1 <= row["distance"] <= 255):
        raise ConfigError("Invalid VyOS static distance")
    options = row.get("vyos-options", {})
    if not isinstance(options, dict) or ("vyos-options" in row and not options):
        raise ConfigError("Empty VyOS route options")
    if "disabled" in options and options["disabled"] is not True:
        raise ConfigError("VyOS disable is an explicit flag")
    if discard:
        if options.keys() - {"disabled", "tag"} or (
            "tag" in options
            and (type(options["tag"]) is not int or not 1 <= options["tag"] <= 4294967295)
        ):
            raise ConfigError("Invalid discard path settings")
        return
    if options.keys() - {"disabled", "interface", "next-hop-vrf", "bfd"}:
        raise ConfigError("Invalid next-hop settings")
    if "interface" in options:
        check_interface(options["interface"])
    if "next-hop-vrf" in options:
        check_vrf_name(options["next-hop-vrf"], "next-hop VRF")
    bfd = options.get("bfd", {})
    if not isinstance(bfd, dict) or bfd.keys() - {"profile-name", "multi-hop-source"}:
        raise ConfigError("Unexpected static BFD options")
    if "profile-name" in bfd and not NAME.fullmatch(bfd["profile-name"]):
        raise ConfigError("Invalid VyOS static BFD profile")
    family = ip_network(row["prefix"]).version
    if "bfd" in options:
        for value in (hop, bfd.get("multi-hop-source", hop)):
            address = ip_address(ip(value, family=family))
            if (
                str(address) != value
                or address.is_multicast
                or address.is_unspecified
                or address.is_loopback
            ):
                raise ConfigError("Expected a canonical unicast address for static BFD")


def validate_mix(routing, segments):
    """Apply the pinned VyOS staticd conflict checks per active table and prefix."""
    discards = {}
    forwards = set()
    for kind in ("static-route", "vrf-static-route", "vyos-interface-route"):
        for row in routing.get(kind, []):
            port = kind == "vyos-interface-route"
            options = row if port else row.get("vyos-options", {})
            if options.get("disabled"):
                continue
            table = row["table"] if port else row.get("vrf", "default")
            key = (table, row["prefix"])
            # Compare the effective distance, but never write a default to the model.
            distance = row.get("distance", 1)
            if row.get("next-hop") in DISCARD:
                if key in discards:
                    raise ConfigError("Blackhole and reject cannot both be active for one prefix")
                discards[key] = distance
            elif port or row.get("profile") in {None, "vyos"}:
                forwards.add((key, distance))
    for path in segments.get("srv6-static-route", []):
        key = ("default", path["destination"])
        # SRv6 settings and ordinary path options may address the same CLI node.
        # Its distance or disable flag still belongs to that one path.
        kind = "static-route" if path["via-kind"] == "next-hop" else "vyos-interface-route"
        if not any(
            r["prefix"] == path["destination"]
            and r.get("table", "default") == "default"
            and r[path["via-kind"]] == path["via"]
            for r in routing.get(kind, [])
        ):
            forwards.add((key, 1))
    if forwards.intersection(discards.items()):
        raise ConfigError("VyOS discard and forwarding paths need different distances")


def lines(row):
    if row.get("profile") == "vyos" or "vyos-options" in row:
        validate(row)
    table = f"vrf name {row['vrf']} " if "vrf" in row else ""
    kind = "route6" if ":" in row["prefix"] else "route"
    hop = row["next-hop"]
    via = hop if hop in DISCARD else f"next-hop {hop}"
    base = f"set {table}protocols static {kind} {row['prefix']} {via}"
    options = row.get("vyos-options", {})
    suffixes = []
    if "bfd" in options:
        bfd = options["bfd"]
        if not bfd:
            suffixes.append("bfd")
        if "multi-hop-source" in bfd:
            suffixes.append("bfd multi-hop source-address " + bfd["multi-hop-source"])
        if "profile-name" in bfd:
            suffixes.append("bfd profile " + bfd["profile-name"])
    if options.get("disabled"):
        suffixes.append("disable")
    if "distance" in row:
        suffixes.append(f"distance {row['distance']}")
    for leaf, cmd in (("interface", "interface"), ("tag", "tag"), ("next-hop-vrf", "vrf")):
        if leaf in options:
            suffixes.append(f"{cmd} {options[leaf]}")
    return [base + " " + tail for tail in suffixes] or [base]
