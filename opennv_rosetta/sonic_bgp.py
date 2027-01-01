"""SONiC CONFIG_DB BGP groups, family policy and scoped route sources.

Shared default-VRF sessions retain the generic BGP representation. A session
that needs SONiC-specific attributes owns its complete set of family rows.
"""

import re
from ipaddress import ip_address

from .model import ConfigError, ip, text_value

PROFILES = {"sonic"}
FAMILIES = ("ipv4-unicast", "ipv6-unicast")
CORE_SESSION = {"asn", "name", "holdtime", "keepalive", "ebgp_multihop", "ebgp_multihop_ttl"}
CORE_FAMILY = {
    "admin_status",
    "max_prefix_limit",
    "max_prefix_warning_threshold",
    "max_prefix_restart_interval",
    "rrclient",
    "max_prefix_warning_only",
}
SESSION = {
    "asn": ("remote-as", (1, 4294967295)),
    "local_asn": ("local-as", (1, 4294967295)),
    "name": ("description", "text"),
    "admin_status": ("admin-status", ("up", "down")),
    "local_addr": ("local-address", "ip"),
    "holdtime": ("hold-time", (0, 65535)),
    "keepalive": ("keepalive", (0, 65535)),
    "conn_retry": ("connect-retry", (1, 65535)),
    "min_adv_interval": ("advertisement-interval", (0, 600)),
    "ebgp_multihop": ("ebgp-multihop", bool),
    "ebgp_multihop_ttl": ("multihop-ttl", (1, 255)),
    "ttl_security_hops": ("ttl-security-hops", (1, 254)),
    "passive_mode": ("passive-mode", bool),
    "bfd": ("bfd", bool),
    "bfd_check_ctrl_plane_failure": ("bfd-check-control-plane", bool),
    "enforce_first_as": ("enforce-first-as", bool),
    "capability_ext_nexthop": ("extended-next-hop", bool),
}
POLICY = {
    "admin_status": ("admin-status", ("up", "down")),
    "nhself": ("next-hop-self", bool),
    "nexthop_self_force": ("force-next-hop-self", bool),
    "rrclient": ("route-reflector-client", bool),
    "send_community": ("send-community", ("standard", "extended", "both", "large", "all", "none")),
    "soft_reconfiguration_in": ("soft-reconfiguration-in", bool),
    "send_default_route": ("default-originate", bool),
    "default_rmap": ("default-route-map", "id"),
    "weight": ("weight", (0, 65535)),
    "as_override": ("as-override", bool),
    "max_prefix_limit": ("maximum-prefix", (1, 4294967295)),
    "max_prefix_warning_threshold": ("threshold-percent", (1, 100)),
    "max_prefix_restart_interval": ("restart-seconds", (1, 65535)),
    "max_prefix_warning_only": ("warning-only", bool),
    "route_map_in": ("route-map-in", "map"),
    "route_map_out": ("route-map-out", "map"),
    "prefix_list_in": ("prefix-list-in", "id"),
    "prefix_list_out": ("prefix-list-out", "id"),
}
GLOBAL_FAMILY = {
    "max_ebgp_paths": ("maximum-ebgp-paths", (1, 256)),
    "max_ibgp_paths": ("maximum-ibgp-paths", (1, 256)),
    "ebgp_route_distance": ("ebgp-distance", (1, 255)),
    "ibgp_route_distance": ("ibgp-distance", (1, 255)),
    "local_route_distance": ("local-distance", (1, 255)),
    "ibgp_equal_cluster_length": ("equal-cluster-length", bool),
    "import_vrf": ("import-vrf", "vrf"),
    "import_vrf_route_map": ("import-route-map", "id"),
    "route_download_filter": ("download-filter", "id"),
}
# Native table -> keyed YANG list, ordered key components and explicit fields.
TABLES = {
    "BGP_GLOBALS": (
        "bgp-instance",
        ("vrf",),
        {"local_asn": ("local-as", (1, 4294967295)), "router_id": ("router-id", "ipv4")},
    ),
    "BGP_GLOBALS_AF": ("instance-family", ("vrf", "family"), GLOBAL_FAMILY),
    "BGP_PEER_GROUP": ("session-group", ("vrf", "group-name"), SESSION),
    "BGP_PEER_GROUP_AF": ("group-family", ("vrf", "group-name", "family"), POLICY),
    "BGP_GLOBALS_LISTEN_PREFIX": (
        "dynamic-range",
        ("vrf", "prefix"),
        {"peer_group": ("group-name", "id")},
    ),
    "BGP_NEIGHBOR": (
        "scoped-session",
        ("vrf", "address"),
        {**SESSION, "peer_group_name": ("group-name", "id")},
    ),
    "BGP_NEIGHBOR_AF": ("session-family", ("vrf", "address", "family"), POLICY),
    "BGP_GLOBALS_AF_NETWORK": (
        "network-origin",
        ("vrf", "family", "prefix"),
        {"policy": ("route-map", "id"), "backdoor": ("backdoor", bool)},
    ),
    "BGP_GLOBALS_AF_AGGREGATE_ADDR": (
        "aggregate-origin",
        ("vrf", "family", "prefix"),
        {
            "policy": ("route-map", "id"),
            "as_set": ("as-set", bool),
            "summary_only": ("summary-only", bool),
        },
    ),
}
SHARED = {"BGP_GLOBALS", "BGP_NEIGHBOR", "BGP_NEIGHBOR_AF"}
KEY_TYPES = {
    "vrf": "vrf",
    "group-name": "id",
    "prefix": "prefix",
    "address": "ip",
    "family": FAMILIES,
}


def _require(ok):
    if not ok:
        raise ConfigError("Invalid SONiC BGP field, scope or dependency")


def _value(value, kind):
    if kind is bool:
        _require(type(value) is bool)
        return str(value).lower()
    if isinstance(kind, tuple) and type(kind[0]) is int:
        _require(type(value) is int and kind[0] <= value <= kind[1])
        return str(value)
    _require(isinstance(value, str))
    if isinstance(kind, tuple):
        _require(value in kind)
    elif kind == "id":
        _require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.:/-]{0,127}", value))
    elif kind == "vrf":
        _require(re.fullmatch(r"default|Vrf[a-zA-Z0-9_-]{1,125}", value))
    elif kind == "text":
        text_value(value)
        _require(len(value) <= 128)
    elif kind == "prefix":
        _require(ip(value, "network") == value)
    elif kind in {"ip", "ipv4"}:
        _require(ip(value, family=4 if kind == "ipv4" else None) == value)
    else:
        raise ConfigError("Unknown SONiC BGP leaf type")
    return value


def _decode(table, key, fields):
    name, keys, spec = TABLES[table]
    parts = key.split("|")
    _require(len(parts) == len(keys) and isinstance(fields, dict) and set(fields) <= spec.keys())
    row = dict(zip(keys, parts, strict=True))
    if "family" in row:
        _require(row["family"] in {"ipv4_unicast", "ipv6_unicast"})
        row["family"] = row["family"].replace("_", "-")
    for field, raw in fields.items():
        leaf, kind = spec[field]
        if kind == "map":
            # The schema is a leaf-list of at most one entry. Some captures
            # use a scalar string. Keep that serialization explicit.
            if isinstance(raw, list):
                _require(len(raw) == 1)
                raw = raw[0]
            else:
                row[leaf + "-scalar"] = True
        _require(isinstance(raw, str))
        if kind is bool:
            _require(raw in ("true", "false"))
            raw = raw == "true"
        elif isinstance(kind, tuple) and type(kind[0]) is int:
            _require(re.fullmatch(r"0|[1-9][0-9]{0,9}", raw))
            raw = int(raw)
        row[leaf] = raw
    return name, row


def _encode(row, keys, spec):
    _require(isinstance(row, dict) and set(keys) <= row.keys())
    parts = [_value(row[k], KEY_TYPES[k]) for k in keys]
    if "family" in keys:
        parts[keys.index("family")] = row["family"].replace("-", "_")
        if "prefix" in row:
            _require((":" in row["prefix"]) == (row["family"] == "ipv6-unicast"))
    allowed = set(keys)
    fields = {}
    for field, (leaf, kind) in spec.items():
        if leaf not in row:
            continue
        allowed.add(leaf)
        if kind == "map":
            value = _value(row[leaf], "id")
            marker = leaf + "-scalar"
            if marker in row:
                allowed.add(marker)
                _require(row[marker] is True)
                fields[field] = value
            else:
                fields[field] = [value]
        else:
            fields[field] = _value(row[leaf], kind)
    _require(row.keys() == allowed)
    return "|".join(parts), fields


class Projection:
    def __init__(self, profile):
        _require(profile == "sonic")
        self.rows = {"profile": profile}
        self.owned = set()

    def prepare(self, statements):
        # Decide ownership before consuming any row. JSON table order is immaterial.
        for stmt in statements:
            table = stmt.parents[0]
            raw = stmt.fields
            if table == "BGP_NEIGHBOR" and (
                not stmt.command.startswith("default|") or set(raw) - CORE_SESSION
            ):
                self.owned.add(stmt.command)
            if table == "BGP_NEIGHBOR_AF" and (
                set(raw) - CORE_FAMILY or raw.get("admin_status") != "up"
            ):
                self.owned.add(stmt.command.rpartition("|")[0])

    def consume(self, stmt):
        table = stmt.parents[0]
        key = stmt.command
        if table not in TABLES or (table == "BGP_GLOBALS" and key == "default"):
            return False
        if table == "BGP_NEIGHBOR" and key not in self.owned:
            return False
        if table == "BGP_NEIGHBOR_AF" and key.rpartition("|")[0] not in self.owned:
            return False
        name, row = _decode(table, key, stmt.fields)
        self.rows.setdefault(name, []).append(row)
        return True

    def data(self):
        return self.rows if len(self.rows) > 1 else None


def _sessions(data):
    groups = {(row["vrf"], row["group-name"]): row for row in data.get("session-group", [])}
    peers = {(row["vrf"], row["address"]): row for row in data.get("scoped-session", [])}
    return groups, peers


def _asns(data, device):
    result = {r["vrf"]: r["local-as"] for r in data.get("bgp-instance", [])}
    default = device.get("routing", {}).get("bgp", {}).get("config", {}).get("local-as")
    if default is not None:
        result["default"] = default
    return result


def _validate_session(row):
    if "address" in row and "local-address" in row:
        _require(ip_address(row["address"]).version == ip_address(row["local-address"]).version)
    if "multihop-ttl" in row:
        _require(row.get("ebgp-multihop") is True)
    if "ttl-security-hops" in row:
        _require(not row.get("ebgp-multihop"))
    if row.get("bfd-check-control-plane"):
        _require(row.get("bfd") is True)
    if "hold-time" in row:
        hold = row["hold-time"]
        _require(hold == 0 or hold >= 3)
        if "keepalive" in row:
            _require(row["keepalive"] < hold or hold == row["keepalive"] == 0)


def _validate_policy(row):
    if row.keys() & {"threshold-percent", "warning-only", "restart-seconds"}:
        _require("maximum-prefix" in row)
    _require(not (row.get("warning-only") and "restart-seconds" in row))
    _require(not row.get("force-next-hop-self") or row.get("next-hop-self") is True)
    if "default-route-map" in row:
        _require(row.get("default-originate") is True)


def _tables(data):
    _require(isinstance(data, dict) and data.get("profile") == "sonic" and len(data) > 1)
    _require(set(data) <= {"profile", *(spec[0] for spec in TABLES.values())})
    tables = {}
    for table, (name, keys, spec) in TABLES.items():
        if name not in data:
            continue
        _require(isinstance(data[name], list) and data[name])
        rows = tables[table] = {}
        for row in data[name]:
            key, fields = _encode(row, keys, spec)
            _require(key not in rows)
            _require(fields or name in {"network-origin", "aggregate-origin"})
            if name == "bgp-instance":
                _require(key != "default" and "local-as" in row)
            elif name == "instance-family":
                _require(row.get("import-vrf") != row["vrf"])
                if "import-route-map" in row:
                    _require("import-vrf" in row)
            elif name in {"session-group", "scoped-session"}:
                if name == "scoped-session":
                    _require("remote-as" in row or "group-name" in row)
                _validate_session(row)
            elif name in {"session-family", "group-family"}:
                _validate_policy(row)
            rows[key] = fields
    return tables


def validate(data):
    tables = _tables(data)
    groups, peers = _sessions(data)
    for row in data.get("group-family", []):
        _require((row["vrf"], row["group-name"]) in groups)
    for row in data.get("session-family", []):
        _require((row["vrf"], row["address"]) in peers)
    # A default session without any native-specific options must use the
    # shared representation. Prevent a typed edit from changing its owner.
    extended = {
        key.rpartition("|")[0]
        for key, raw in tables.get("BGP_NEIGHBOR_AF", {}).items()
        if set(raw) - CORE_FAMILY or raw.get("admin_status") != "up"
    }
    for key, fields in tables.get("BGP_NEIGHBOR", {}).items():
        _require(not key.startswith("default|") or set(fields) - CORE_SESSION or key in extended)


def validate_ownership(device):
    data = device["sonic-bgp"]
    groups, peers = _sessions(data)
    bgp = device.get("routing", {}).get("bgp", {})
    from .bgp_controls import native_profiles

    _require(set(native_profiles(bgp)) <= {"sonic"})
    for peer in bgp.get("neighbor", []):
        _require(("default", peer["address"]) not in peers)
    asns = _asns(data, device)
    for (vrf, _), row in peers.items():
        parent = groups.get((vrf, row.get("group-name")), {})
        if parent:
            _validate_session({**parent, **row})
        if "remote-as" in parent and "remote-as" in row:
            _require(parent["remote-as"] == row["remote-as"])
        if "local-address" in parent and "local-address" not in row:
            _require(
                ip_address(row["address"]).version == ip_address(parent["local-address"]).version
            )
        if row.get("ebgp-multihop", parent.get("ebgp-multihop")):
            remote = row.get("remote-as", parent.get("remote-as"))
            if remote and vrf in asns:
                _require(remote != asns[vrf])
    for kind, owners, key in (
        ("session-family", peers, "address"),
        ("group-family", groups, "group-name"),
    ):
        for row in data.get(kind, []):
            if not row.get("route-reflector-client"):
                continue
            vrf = row["vrf"]
            session = owners[vrf, row[key]]
            parent = groups.get((vrf, session.get("group-name")), {})
            _require(vrf in asns and session.get("remote-as", parent.get("remote-as")) == asns[vrf])


def references(device, ref, vrfs):
    data = device["sonic-bgp"]
    groups, _ = _sessions(data)
    asns = _asns(data, device)
    # The YANG leafrefs require the named set tables. A legacy PREFIX_LIST
    # or a stand-alone ROUTE_MAP statement cannot satisfy these references.
    policy = device.get("sonic-redistribution", {})
    maps = {row["name"] for row in policy.get("route-map-set", [])}
    maps &= {row["name"] for row in policy.get("route-map-statement", [])}
    prefix_lists = {
        (row.get("mode", "IPv4").lower(), row["name"])
        for row in device.get("sonic-prefix-sets", {}).get("prefix-set", [])
        if row.get("sequenced-prefix") or row.get("unsequenced-prefix")
    }
    index = 0
    for name, _, _ in TABLES.values():
        for row in data.get(name, []):
            index += 1
            vrf = row["vrf"]
            ref("sonic-bgp-vrf", index, vrf == "default" or vrf in vrfs)
            ref("sonic-bgp-instance", index, vrf in asns)
            if "import-vrf" in row:
                ref(
                    "sonic-bgp-import-vrf",
                    index,
                    row["import-vrf"] == "default"
                    or (row["import-vrf"] in vrfs and row["import-vrf"] in asns),
                )
            if name in {"scoped-session", "dynamic-range"} and "group-name" in row:
                group = groups.get((vrf, row["group-name"]))
                ref("sonic-bgp-peer-group", index, group is not None)
                if group is not None:
                    ref("sonic-bgp-peer-as", index, "remote-as" in row or "remote-as" in group)
            for field in (
                "route-map",
                "route-map-in",
                "route-map-out",
                "default-route-map",
                "import-route-map",
                "download-filter",
            ):
                if field in row:
                    ref("sonic-bgp-" + field, index, row[field] in maps)
            for field in ("prefix-list-in", "prefix-list-out"):
                if field in row:
                    ref(
                        "sonic-bgp-" + field,
                        index,
                        (row["family"].split("-")[0], row[field]) in prefix_lists,
                    )


def issues(device):
    data = device["sonic-bgp"]
    flags = {"sonic-bgp-daemon-and-routing-state-unverified"}
    if "network-origin" in data or "aggregate-origin" in data:
        flags.add("sonic-bgp-origination-and-rib-review-required")
    if "dynamic-range" in data:
        flags.add("sonic-bgp-listen-range-review-required")
    if any("import-vrf" in row for row in data.get("instance-family", [])):
        flags.add("sonic-bgp-vrf-import-review-required")
    for kind in ("session-family", "group-family"):
        for row in data.get(kind, []):
            if {"route-map-in", "route-map-out"} & row.keys():
                flags.add("sonic-bgp-filter-restore-and-running-policy-review-required")
            if any(k.endswith("-scalar") for k in row):
                flags.add("sonic-bgp-scalar-policy-schema-review-required")
            if row.get("default-originate") or row.get("route-reflector-client"):
                flags.add("sonic-bgp-propagation-review-required")
    return flags


def config_db(data):
    validate(data)
    return _tables(data)
