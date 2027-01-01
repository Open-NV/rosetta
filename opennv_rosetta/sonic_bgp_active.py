"""Compare a scoped running FRR filter extract with SONiC CONFIG_DB intent."""

from collections import defaultdict
from ipaddress import ip_address
from json import loads

from .model import ConfigError
from .openconfig import to_openconfig
from .openconfig_policy import _rule
from .render import translate


def _require(ok):
    if not ok:
        raise ConfigError("Expected complete numbered SONiC filters on default unicast peers")


def _prefix_lists(tables):
    ordered = []
    for key, fields in tables["PREFIX"].items():
        parts = key.split("|")
        _require(len(parts) == 4 and fields == {"action": "permit"})
        name, number, prefix, length = parts
        family = tables["PREFIX_SET"][name]["mode"]
        token = "ip" if family == "IPv4" else "ipv6"
        rule = _rule(prefix, length, int(number))
        line = f"{token} prefix-list {name} seq {number} permit {prefix}"
        for bound in ("ge", "le"):
            if bound in rule:
                line += f" {bound} {rule[bound]}"
        ordered.append((token, name, int(number), line))
    return [row[-1] for row in sorted(ordered)]


def _maps(tables):
    ordered = []
    for key, fields in tables["ROUTE_MAP"].items():
        name, seq = key.split("|")
        _require(fields.keys() <= {"route_operation", "match_prefix_set"})
        rows = [f"route-map {name} {fields['route_operation']} {seq}"]
        if "match_prefix_set" in fields:
            member = fields["match_prefix_set"]
            mode = tables["PREFIX_SET"][member]["mode"]
            token = "ip" if mode == "IPv4" else "ipv6"
            rows.append(f"match {token} address prefix-list {member}")
        ordered.append((name, int(seq), rows))
    return [line for _, _, block in sorted(ordered) for line in block]


def _address(value):
    addr = ip_address(value)
    return (addr.version, int(addr))


def _peers(tables):
    _require(tables["BGP_GLOBALS"].keys() == {"default"})
    speaker = tables["BGP_GLOBALS"]["default"]
    _require(speaker.keys() == {"local_asn", "router_id"})
    lines = ["router bgp " + speaker["local_asn"], "bgp router-id " + speaker["router_id"]]
    neighbors = {}
    for key, fields in tables["BGP_NEIGHBOR"].items():
        vrf, addr = key.split("|")
        _require(vrf == "default" and fields.keys() == {"asn"})
        neighbors[addr] = fields["asn"]
    for addr in sorted(neighbors, key=_address):
        lines.append(f"neighbor {addr} remote-as {neighbors[addr]}")
    families = defaultdict(dict)
    for key, fields in tables["BGP_NEIGHBOR_AF"].items():
        vrf, addr, family = key.split("|")
        _require(
            vrf == "default" and addr in neighbors and family in {"ipv4_unicast", "ipv6_unicast"}
        )
        _require(
            fields.keys() == {"admin_status", "route_map_in", "route_map_out"}
            and fields["admin_status"] == "up"
        )
        families[family][addr] = fields
    _require({addr for peers in families.values() for addr in peers} == neighbors.keys())
    for family, peers in sorted(families.items()):
        lines.append("address-family " + family.replace("_", " "))
        for addr in sorted(peers, key=_address):
            lines.append(f"neighbor {addr} activate")
            for direction in ("in", "out"):
                maps = peers[addr]["route_map_" + direction]
                _require(isinstance(maps, list) and len(maps) == 1)
                lines.append(f"neighbor {addr} route-map {maps[0]} {direction}")
        lines.append("exit-address-family")
    return lines


def compare_active(model, text):
    """Require a full match byte-for-byte after removing indentation and blank lines.

    The file is a scoped extract in the order printed by the tested FRR build.
    Preserve unknown commands, duplicate statements and all family boundaries
    in the comparison. No user-supplied lines are returned in the report.
    """
    to_openconfig(model, platform="sonic")
    tables = loads(translate("sonic", model))
    _require(
        tables.keys()
        == {
            "BGP_GLOBALS",
            "BGP_NEIGHBOR",
            "BGP_NEIGHBOR_AF",
            "ROUTE_MAP_SET",
            "ROUTE_MAP",
            "PREFIX_SET",
            "PREFIX",
        }
    )
    _require(
        all(fields.get("mode") in {"IPv4", "IPv6"} for fields in tables["PREFIX_SET"].values())
    )
    expected = _prefix_lists(tables) + _maps(tables) + _peers(tables)
    actual = [line.strip() for line in text.splitlines() if line.strip()]
    return {
        "matched": actual == expected,
        "expected-lines": len(expected),
        "observed-lines": len(actual),
    }
