"""Join SONiC CONFIG_DB prefix sets, route maps and per-neighbor filter bindings."""

from .model import ConfigError
from .openconfig_policy import ATTACHMENTS, _member, _rule

PREFIXES = "sonic-prefix-sets"
MAPS = "sonic-redistribution"
BGP = "sonic-bgp"
SESSION = ("remote-as", "description", "keepalive", "hold-time")
_LIMITS = {"maximum-prefix", "threshold-percent", "warning-only", "restart-seconds"}


def _require(ok):
    if not ok:
        raise ConfigError(
            "Expected complete SONiC unicast filters with explicit peer and set bindings"
        )


def _lists(data):
    result = []
    for group in data["prefix-set"]:
        family = group.get("mode", "IPv4").lower()
        entries = group.get("sequenced-prefix")
        if entries:
            _require(not group.get("unsequenced-prefix"))
            entries = sorted(entries, key=lambda item: item["sequence-number"])
        else:
            entries = group.get("unsequenced-prefix")
        _require(entries)
        rules = []
        for i, item in enumerate(entries, 1):
            # A deny in a prefix list is not a terminating route-map rejection.
            _require(
                item.get("action") == "permit" and item.get("sequence-number", i * 10) == i * 10
            )
            rules.append(_rule(item["ip-prefix"], item["masklength-range"], i * 10))
        result.append({"name": group["name"], "family": family, "rule": rules})
    return result


def _maps(data, lists):
    _require(data.keys() == {"profile", "route-map-set", "route-map-statement"})
    families = {group["name"]: group["family"] for group in lists}
    groups = {row["name"]: [] for row in data["route-map-set"]}
    for row in data["route-map-statement"]:
        _require(
            row.keys() <= {"name", "sequence", "action", "match-prefix-set"}
            and row["name"] in groups
        )
        item = {"sequence": row["sequence"], "action": row["action"]}
        if "match-prefix-set" in row:
            name = row["match-prefix-set"]
            _require(name in families)
            item[f"match-{families[name]}-prefix-list"] = name
        groups[row["name"]].append(item)
    return [
        {"name": name, "statement": sorted(items, key=lambda r: r["sequence"])}
        for name, items in groups.items()
    ]


def _peers(data):
    _require(data.keys() == {"profile", "scoped-session", "session-family"})
    peers = {}
    for row in data["scoped-session"]:
        _require(
            row["vrf"] == "default"
            and row.keys() <= set(SESSION) | {"vrf", "address", "ebgp-multihop", "multihop-ttl"}
        )
        config = {key: row[key] for key in SESSION if key in row}
        if "ebgp-multihop" in row:
            _require(row["ebgp-multihop"] is True and "multihop-ttl" in row)
            config["ebgp-multihop"] = row["multihop-ttl"]
        peers[row["address"]] = {"address": row["address"], "config": config}
    for row in data["session-family"]:
        _require(
            row["vrf"] == "default" and row["address"] in peers and row.get("admin-status") == "up"
        )
        _require(row.keys() <= {"vrf", "address", "family", "admin-status", *ATTACHMENTS, *_LIMITS})
        config = {"activate": True, **{key: row[key] for key in ATTACHMENTS if key in row}}
        if row.keys() & _LIMITS:
            config["peer-controls"] = {
                "profile": "sonic",
                **{k: row[k] for k in _LIMITS if k in row},
            }
        peers[row["address"]].setdefault("neighbor-afi-safi", []).append(
            {"profile": "sonic", "name": row["family"], "config": config}
        )
    return list(peers.values())


def prepare_source(device, platform):
    """Work on the exporter's isolated copy. Reject mixed native dialects."""
    if platform == "sonic" and "routing-policy" in device:
        raise ConfigError("A SONiC prefix policy requires PREFIX_SET and declared route maps")
    if not device.keys() & {PREFIXES, MAPS, BGP}:
        return
    _require(platform in (None, "sonic") and "routing-policy" not in device and PREFIXES in device)
    lists = _lists(device.pop(PREFIXES))
    policy = device["routing-policy"] = {"prefix-list": lists}
    if MAPS in device:
        policy["route-map"] = _maps(device.pop(MAPS), lists)
    if BGP in device:
        bgp = device.get("routing", {}).get("bgp", {})
        _require(bgp and "route-map" in policy)
        bgp.setdefault("neighbor", []).extend(_peers(device.pop(BGP)))


def _native_maps(groups):
    declarations = []
    rows = []
    for group in groups:
        declarations.append({"name": group["name"]})
        for item in group["statement"]:
            row = {"name": group["name"], "sequence": item["sequence"], "action": item["action"]}
            for family in ("ipv4", "ipv6"):
                key = f"match-{family}-prefix-list"
                if key in item:
                    # The packaged renderer chooses the family via PREFIX_SET.mode.
                    row["match-prefix-set"] = item[key]
            rows.append(row)
    return {"profile": "sonic", "route-map-set": declarations, "route-map-statement": rows}


def _move_peers(device):
    # SONiC assigns the entire neighbor to the extended model as soon as
    # one family has native policy options. Keep any other families with it.
    bgp = device.get("routing", {}).get("bgp", {})
    plain, sessions, families = [], [], []
    for peer in bgp.get("neighbor", []):
        scoped = peer.get("neighbor-afi-safi", [])
        if not any(item["config"].keys() & ATTACHMENTS.keys() for item in scoped):
            plain.append(peer)
            continue
        config = peer["config"]
        _require(config.keys() <= set(SESSION) | {"ebgp-multihop"})
        key = {"vrf": "default", "address": peer["address"]}
        session = {**key, **{field: config[field] for field in SESSION if field in config}}
        if "ebgp-multihop" in config:
            session.update({"ebgp-multihop": True, "multihop-ttl": config["ebgp-multihop"]})
        sessions.append(session)
        for item in scoped:
            cfg = item["config"]
            _require(
                item["profile"] == "sonic"
                and cfg.get("activate") is True
                and cfg.keys() <= {"activate", "peer-controls", *ATTACHMENTS}
            )
            limits = dict(cfg.get("peer-controls", {}))
            if limits:
                _require(limits.pop("profile") == "sonic" and limits.keys() <= _LIMITS)
            families.append(
                {
                    **key,
                    "family": item["name"],
                    "admin-status": "up",
                    **{k: cfg[k] for k in ATTACHMENTS if k in cfg},
                    **limits,
                }
            )
    if sessions:
        device[BGP] = {"profile": "sonic", "scoped-session": sessions, "session-family": families}
        if plain:
            bgp["neighbor"] = plain
        else:
            del bgp["neighbor"]


def prepare_target(device):
    policy = device.pop("routing-policy", None)
    if policy:
        groups = []
        for group in policy["prefix-list"]:
            entries = []
            for index, rule in enumerate(group["rule"], 1):
                entry = _member(rule, index)["config"]
                entries.append({**entry, "sequence-number": index * 10, "action": "permit"})
            groups.append(
                {
                    "name": group["name"],
                    "mode": group["family"].replace("ip", "IP"),
                    "sequenced-prefix": entries,
                }
            )
        device[PREFIXES] = {"profile": "sonic", "prefix-set": groups}
        if "route-map" in policy:
            device[MAPS] = _native_maps(policy["route-map"])
    _move_peers(device)
