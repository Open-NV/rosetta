"""SONiC STATIC_ROUTE entries. Preserve positional associations without filling defaults."""

import re
from collections import defaultdict
from ipaddress import ip_address

from .model import ConfigError, ip
from .sonic import interface_table, vrf_name

PER_PATH = {"nexthop", "ifname", "distance", "tag", "nexthop-vrf", "blackhole"}
PER_ROUTE = {"bfd", "advertise"}
SPECIAL_HOPS = {"Null0", "blackhole", "reject"}


def _vrf(name):
    return name if name == "mgmt" else vrf_name(name)


def _flag(value):
    if value not in {"true", "false"}:
        raise ConfigError("Use lowercase SONiC flag strings")
    return value == "true"


def _interface(name):
    # This profile covers native L3 names and common subinterfaces.
    if name == "Vlan1":
        raise ConfigError("Unsupported VLAN 1 static next hop")
    if not re.fullmatch(r"(?:Ethernet-(?:BP|IB|Rec)|eth)[0-9]+", name):
        interface_table(name)
    return name


def parse_row(key, fields):
    if not fields.keys() <= PER_ROUTE | PER_PATH or "nexthop" not in fields:
        raise ConfigError("Unsupported static route fields")
    if not all(isinstance(value, str) and value for value in fields.values()):
        raise ConfigError("Static route fields must be nonempty strings")
    vrf, sep, prefix = key.rpartition("|")
    if sep:
        _vrf(vrf)
        if "bfd" in fields:
            raise ConfigError("BFD is outside the pinned VRF-keyed route schema")
    if ip(prefix, "network") != prefix:
        raise ConfigError("Use canonical SONiC route prefixes")
    columns = {field: fields[field].split(",") for field in PER_PATH & fields.keys()}
    size = len(columns["nexthop"])
    # Empty slots in these two lists retain their position. In particular,
    # an empty lookup VRF means to use the destination table for that path.
    if any(
        len(values) != size or (field not in {"ifname", "nexthop-vrf"} and "" in values)
        for field, values in columns.items()
    ):
        raise ConfigError("Expected one value per SONiC next hop")
    flags = {key: _flag(fields[key]) for key in fields.keys() & PER_ROUTE}
    rows = []
    for index, hop in enumerate(columns["nexthop"]):
        route = {"prefix": prefix, "next-hop": ip(hop)}
        if sep:
            route["vrf"] = vrf
        if "ifname" in columns:
            port = columns["ifname"][index]
            route["outgoing-interface"] = _interface(port) if port else ""
        options = flags.copy()
        for field in ("distance", "tag"):
            if field in columns:
                value = columns[field][index]
                if not re.fullmatch(r"0|[1-9][0-9]{0,9}", value):
                    raise ConfigError("Expected an unsigned SONiC route attribute")
                options[field] = int(value)
        if "nexthop-vrf" in columns:
            lookup = columns["nexthop-vrf"][index]
            options["next-hop-vrf"] = _vrf(lookup) if lookup else ""
        if "blackhole" in columns:
            options["blackhole"] = _flag(columns["blackhole"][index])
        if options:
            route["sonic-options"] = options
        rows.append(route)
    return rows


def _groups(routing):
    groups = defaultdict(list)
    for kind in ("static-route", "vrf-static-route"):
        for row in routing.get(kind, []):
            groups[row.get("vrf"), row["prefix"]].append(row)
    return groups


def _check(rows):
    sample = rows[0]
    if "vrf" in sample:
        _vrf(sample["vrf"])
    first = sample.get("sonic-options", {})
    for row in rows:
        opts = row.get("sonic-options", {})
        if ("sonic-options" in row and not opts) or opts.keys() != first.keys():
            raise ConfigError("Inconsistent path fields within a SONiC static route")
        if any(opts.get(key) != first.get(key) for key in PER_ROUTE):
            raise ConfigError("SONiC BFD and advertisement are route-wide")
        if ("outgoing-interface" in row) != ("outgoing-interface" in sample):
            raise ConfigError("Each next hop requires matching interface cardinality")
        if row.get("outgoing-interface"):
            _interface(row["outgoing-interface"])
        if opts.get("next-hop-vrf"):
            _vrf(opts["next-hop-vrf"])
        if len(rows) == 1 and (
            row.get("outgoing-interface") == "" or opts.get("next-hop-vrf") == ""
        ):
            raise ConfigError("An empty path slot needs a multipath route")
        if row["next-hop"] in SPECIAL_HOPS:
            raise ConfigError("Use the SONiC discard flag with an explicit IP placeholder")
        unspecified = ip_address(row["next-hop"]).is_unspecified
        if opts.get("blackhole"):
            if not unspecified or row.get("outgoing-interface") or opts.get("next-hop-vrf"):
                raise ConfigError("Discard paths require a zero placeholder and no egress")
        elif unspecified and not row.get("outgoing-interface"):
            raise ConfigError("Unspecified next hop requires an interface or discard flag")
        if "bfd" in opts and "vrf" in row:
            raise ConfigError("BFD is outside the pinned VRF-keyed route schema")
        if opts.get("bfd") and (unspecified or not row.get("outgoing-interface")):
            raise ConfigError("SONiC BFD needs a peer address and egress interface")


def validate(routing, *, sonic=False):
    groups = _groups(routing)
    for (vrf, prefix), rows in groups.items():
        if sonic or any("sonic-options" in row or "outgoing-interface" in row for row in rows):
            if (
                vrf in (None, "default")
                and (("default" if vrf is None else None), prefix) in groups
            ):
                raise ConfigError("Both spellings of the default SONiC prefix are present")
            _check(rows)


def render(routing):
    validate(routing, sonic=True)
    result = {}
    for (vrf, prefix), rows in _groups(routing).items():
        key = f"{vrf}|{prefix}" if vrf is not None else prefix
        fields = {"nexthop": ",".join(row["next-hop"] for row in rows)}
        if "outgoing-interface" in rows[0]:
            fields["ifname"] = ",".join(row["outgoing-interface"] for row in rows)
        options = rows[0].get("sonic-options", {})
        for name in sorted(options):
            if name in PER_ROUTE:
                fields[name] = str(options[name]).lower()
            else:
                native = "nexthop-vrf" if name == "next-hop-vrf" else name
                values = [row["sonic-options"][name] for row in rows]
                fields[native] = ",".join(
                    str(value).lower() if isinstance(value, bool) else str(value)
                    for value in values
                )
        result[key] = fields
    return result
