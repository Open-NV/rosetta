"""Default-instance BGP sessions with explicit unicast neighbor activation."""

import re

from .bgp import PEER_ACTIVATION
from .model import ConfigError

PROTOCOL = {"identifier": "openconfig-policy-types:BGP", "name": "BGP"}
_NESTED = {"iosxr", "nxos", "sonic", "vyos"}
_FAMILIES = {
    "ipv4-unicast": "openconfig-bgp-types:IPV4_UNICAST",
    "ipv6-unicast": "openconfig-bgp-types:IPV6_UNICAST",
}
_NAMES = {value: name for name, value in _FAMILIES.items()}
_TIMERS = {"keepalive": "keepalive-interval", "hold-time": "hold-time"}


def _export_neighbor(peer):
    cfg = peer["config"]
    if (
        peer.keys() - {"address", "config", "neighbor-afi-safi"}
        or cfg.keys() - {"remote-as", "description", "ebgp-multihop", *_TIMERS}
        or "remote-as" not in cfg
    ):
        raise ConfigError("OpenConfig cannot preserve these BGP neighbor settings")
    address = peer["address"]
    config = {"neighbor-address": address, "peer-as": cfg["remote-as"]}
    row = {"neighbor-address": address, "config": config}
    if "description" in cfg:
        config["description"] = cfg["description"]
    if "ebgp-multihop" in cfg:
        row["ebgp-multihop"] = {"config": {"enabled": True, "multihop-ttl": cfg["ebgp-multihop"]}}
    # The bundled OpenConfig timers are decimal64, native timers use whole seconds.
    timers = {oc: f"{cfg[key]}.0" for key, oc in _TIMERS.items() if key in cfg}
    if timers:
        row["timers"] = {"config": timers}
    return row


def _activate(neighbor, name, config):
    if name not in _FAMILIES or config.keys() != {"activate"} or config["activate"] is not True:
        raise ConfigError("Expected explicit BGP unicast activation without policy")
    af = _FAMILIES[name]
    rows = neighbor.setdefault("afi-safis", {"afi-safi": []})["afi-safi"]
    rows.append({"afi-safi-name": af, "config": {"afi-safi-name": af, "enabled": True}})


def export_bgp(bgp, platform):
    """Keep the session's transport address separate from the negotiated families."""
    cfg = bgp.get("config", {})
    if (
        bgp.keys() - {"config", "neighbor", "afi-safi"}
        or cfg.keys() - {"local-as", "router-id"}
        or "local-as" not in cfg
        or not bgp.get("neighbor")
    ):
        raise ConfigError(
            "Expected default BGP with explicit neighbors and no other process settings"
        )
    global_config = {"as": cfg["local-as"]}
    if "router-id" in cfg:
        global_config["router-id"] = cfg["router-id"]
    neighbors = {}
    for peer in bgp["neighbor"]:
        row = neighbors[peer["address"]] = _export_neighbor(peer)
        for family in peer.get("neighbor-afi-safi", []):
            if family["profile"] not in _NESTED or platform not in (None, family["profile"]):
                raise ConfigError("BGP neighbor family requires its matching source platform")
            _activate(row, family["name"], family["config"])
    for family in bgp.get("afi-safi", []):
        if (
            (platform is not None and platform not in PEER_ACTIVATION)
            or family.keys() != {"name", "peer"}
            or not family["peer"]
        ):
            raise ConfigError("Cannot preserve this BGP address family in OpenConfig")
        for peer in family["peer"]:
            if peer.keys() != {"address", "config"} or peer["address"] not in neighbors:
                raise ConfigError("Expected BGP activation for a configured neighbor")
            _activate(neighbors[peer["address"]], family["name"], peer["config"])
    settings = {
        "global": {"config": global_config},
        "neighbors": {"neighbor": list(neighbors.values())},
    }
    return {**PROTOCOL, "config": dict(PROTOCOL), "bgp": settings}


def _import_neighbor(row):
    config = row["config"]
    cfg = {"remote-as": config["peer-as"]}
    if "description" in config:
        cfg["description"] = config["description"]
    if "ebgp-multihop" in row:
        multi = row["ebgp-multihop"]["config"]
        if multi["enabled"] is not True:
            raise ConfigError("Only explicit eBGP multihop with a TTL is supported")
        cfg["ebgp-multihop"] = multi["multihop-ttl"]
    timers = row.get("timers", {}).get("config", {})
    for key, oc in _TIMERS.items():
        if oc in timers:
            if not re.fullmatch(r"[0-9]{1,5}\.0", timers[oc]):
                raise ConfigError("BGP timers require whole seconds")
            cfg[key] = int(timers[oc][:-2])
    return {"address": row["neighbor-address"], "config": cfg}


def import_bgp(bgp, platform):
    """Build the target's native activation layout only for explicitly enabled families."""
    config = bgp["global"]["config"]
    cfg = {"local-as": config["as"]}
    if "router-id" in config:
        cfg["router-id"] = config["router-id"]
    result = {"config": cfg, "neighbor": []}
    families = {}
    for row in bgp["neighbors"]["neighbor"]:
        peer = _import_neighbor(row)
        result["neighbor"].append(peer)
        for af in row.get("afi-safis", {}).get("afi-safi", []):
            name = _NAMES.get(af["afi-safi-name"])
            if not name or af["config"].get("enabled") is not True:
                raise ConfigError("Only explicitly enabled BGP unicast families are supported")
            if platform in _NESTED:
                peer.setdefault("neighbor-afi-safi", []).append(
                    {"name": name, "profile": platform, "config": {"activate": True}}
                )
            elif platform in PEER_ACTIVATION:
                family = families.setdefault(name, {"name": name, "peer": []})
                family["peer"].append({"address": peer["address"], "config": {"activate": True}})
            else:
                raise ConfigError("Specify a target supporting explicit BGP activation")
    if families:
        result["afi-safi"] = list(families.values())
    return result


def normalize_neighbors(bgp):
    rows = bgp["neighbors"]["neighbor"]
    rows.sort(key=lambda row: row["neighbor-address"])
    for row in rows:
        row.get("afi-safis", {}).get("afi-safi", []).sort(key=lambda af: af["afi-safi-name"])
