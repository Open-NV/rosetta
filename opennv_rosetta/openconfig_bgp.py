"""Default and named-instance BGP sessions with explicit unicast activation."""

import re

from . import openconfig_policy as policy
from .bgp import IOS, PEER_ACTIVATION
from .model import ConfigError

PROTOCOL = {"identifier": "openconfig-policy-types:BGP", "name": "BGP"}
_NESTED = {"iosxr", "nxos", "sonic", "vyos"}
_SEPARATE_GLOBAL = {"iosxr", "nxos"}
_FAMILIES = {
    "ipv4-unicast": "openconfig-bgp-types:IPV4_UNICAST",
    "ipv6-unicast": "openconfig-bgp-types:IPV6_UNICAST",
}
_NAMES = {value: name for name, value in _FAMILIES.items()}
_CLIENT = "route-reflector-client"
_REFLECTOR_FAMILIES = {"ios", "iosxe"} | _NESTED
_TIMERS = {"keepalive": "keepalive-interval", "hold-time": "hold-time"}


_VYOS_DIRECTIONS = {"import": "route-map-in", "export": "route-map-out"}


def attach_vyos_maps(device, platform):
    """Join VyOS per-family leaves to their explicit neighbor in the export copy."""
    if "vyos-bgp-policy" not in device:
        return
    if platform not in (None, "vyos"):
        raise ConfigError("VyOS policy bindings require a matching source profile")
    bgp = device.get("routing", {}).get("bgp", {})
    peers = {peer["address"]: peer for peer in bgp.get("neighbor", [])}
    for group in device.pop("vyos-bgp-policy")["neighbor"]:
        peer = peers.get(group["address"])
        if not peer or group.keys() != {"address", "vyos-af-policy"} or not group["vyos-af-policy"]:
            raise ConfigError("Expected only VyOS route maps on a configured BGP neighbor")
        families = peer.setdefault("neighbor-afi-safi", [])
        by_name = {af["name"]: af for af in families}
        for item in group["vyos-af-policy"]:
            if item["kind"] != "route-map":
                raise ConfigError("Direct VyOS prefix filters cannot be replaced with route maps")
            name = item["family"]
            # A set command below address-family creates that node. A readback
            # omits the redundant parent command when the family has children.
            if name not in by_name:
                by_name[name] = {"name": name, "profile": "vyos", "config": {"activate": True}}
                families.append(by_name[name])
            family = by_name[name]
            key = _VYOS_DIRECTIONS[item["direction"]]
            if family["profile"] != "vyos" or key in family["config"]:
                raise ConfigError("Conflicting VyOS address-family policy")
            family["config"][key] = item["name"]


def _export_neighbor(peer, platform, policies):
    cfg = peer["config"]
    if (
        peer.keys() - {"address", "config", "neighbor-afi-safi"}
        or cfg.keys() - {"remote-as", "description", "ebgp-multihop", "peer-controls", *_TIMERS}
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
    if "peer-controls" in cfg:
        controls = dict(cfg["peer-controls"])
        profile = controls.pop("profile", None)
        if platform not in (None, profile):
            raise ConfigError("BGP session controls require the source profile")
        if _CLIENT in controls:
            if profile != "eos" or controls[_CLIENT] is not True:
                raise ConfigError("Expected an EOS neighbor-level reflector client")
            row["route-reflector"] = {"config": {_CLIENT: controls.pop(_CLIENT)}}
        if controls:
            if profile not in policy.SESSION_PLATFORMS or ":" in address:
                raise ConfigError("Expected an IPv4 neighbor with matching session policy scope")
            row["apply-policy"] = policy.apply_policy(controls, "ipv4", policies)
    # The bundled OpenConfig timers are decimal64, native timers use whole seconds.
    timers = {oc: f"{cfg[key]}.0" for key, oc in _TIMERS.items() if key in cfg}
    if timers:
        row["timers"] = {"config": timers}
    return row


_LIMIT_PLATFORMS = IOS | _NESTED
_LIMIT_LEAVES = {
    "maximum-prefix": "max-prefixes",
    "threshold-percent": "warning-threshold-pct",
    "warning-only": "prevent-teardown",
}


def _export_limit(controls, platform):
    """Project only the receive limit on this peer and address family."""
    profile = controls["profile"]
    if (
        profile not in _LIMIT_PLATFORMS
        or platform not in (None, profile)
        or "maximum-prefix" not in controls
        or controls.keys() - {"profile", *_LIMIT_LEAVES, "restart-minutes", "restart-seconds"}
    ):
        raise ConfigError("Cannot preserve the BGP limit scope or overflow action")
    config = {oc: controls[key] for key, oc in _LIMIT_LEAVES.items() if key in controls}
    if "restart-minutes" in controls:
        config["restart-timer"] = f"{controls['restart-minutes'] * 60}.0"
    if "restart-seconds" in controls:
        config["restart-timer"] = f"{controls['restart-seconds']}.0"
    return {"prefix-limit": {"config": config}}


def _import_limit(family, platform):
    if platform not in _LIMIT_PLATFORMS:
        raise ConfigError("Target needs a per-neighbor address-family prefix limit")
    config = family["prefix-limit"]["config"]
    if "max-prefixes" not in config or not config["max-prefixes"]:
        raise ConfigError("Expected a positive inbound prefix limit")
    controls = {"profile": platform}
    for key, oc in _LIMIT_LEAVES.items():
        if oc in config:
            controls[key] = config[oc]
    if "restart-timer" in config:
        timer = config["restart-timer"]
        if not re.fullmatch(r"[1-9][0-9]{0,6}\.0", timer):
            raise ConfigError("Prefix restart requires positive whole seconds")
        seconds = int(timer[:-2])
        if platform == "sonic":
            controls["restart-seconds"] = seconds
        elif seconds % 60:
            raise ConfigError("Target prefix restart requires whole minutes")
        else:
            controls["restart-minutes"] = seconds // 60
    return controls


def _activate(neighbor, name, config, policies, platform, roles):
    if name not in _FAMILIES or config.get("activate") is not True:
        raise ConfigError("Expected explicit BGP unicast activation")
    filters = {
        key: value for key, value in config.items() if key not in {"activate", "peer-controls"}
    }
    if "apply-policy" in neighbor and (name != "ipv4-unicast" or filters):
        raise ConfigError("Cannot mix session-level IPv4 filters and additional family settings")
    af = _FAMILIES[name]
    rows = neighbor.setdefault("afi-safis", {"afi-safi": []})["afi-safi"]
    row = {"afi-safi-name": af, "config": {"afi-safi-name": af, "enabled": True}}
    controls = dict(config.get("peer-controls", {}))
    # OpenConfig puts the role on a neighbor, while most CLIs set it per AF.
    # Omission, explicit false and explicit true are separate native states.
    role = controls.pop(_CLIENT, None)
    if role is not None:
        source = controls["profile"]
        if source not in _REFLECTOR_FAMILIES or platform not in (None, source):
            raise ConfigError("Unexpected route-reflector address-family profile")
    roles[neighbor["neighbor-address"]].add(role)
    if controls.keys() - {"profile"}:
        row[name] = _export_limit(controls, platform)
    if filters:
        row["apply-policy"] = policy.apply_policy(filters, name.split("-")[0], policies)
    rows.append(row)


def export_instances(bgp, platform, policies):
    """Keep each Nexus VRF's peers and router ID under its own network instance."""
    process = dict(bgp)
    instances = process.pop("vpn-instance", [])
    if not instances:
        yield "default", export_bgp(process, platform, policies)
        return
    local_as = process["config"]["local-as"]
    if process != {"config": {"local-as": local_as}}:
        yield "default", export_bgp(process, platform, policies)
    for instance in instances:
        if (
            platform not in {None, "nxos"}
            or instance["profile"] != "nxos"
            or instance.keys() - {"vrf", "profile", "router-id", "neighbor", "afi-safi"}
        ):
            raise ConfigError("Only Nexus BGP unicast VRFs are supported in OpenConfig")
        scoped = {"config": {"local-as": local_as}}
        if "router-id" in instance:
            scoped["config"]["router-id"] = instance["router-id"]
        for key in ("neighbor", "afi-safi"):
            if key in instance:
                scoped[key] = instance[key]
        yield instance["vrf"], export_bgp(scoped, "nxos", policies)


def export_bgp(bgp, platform, policies):
    """Keep the session's transport address separate from the negotiated families."""
    cfg = bgp.get("config", {})
    if (
        bgp.keys() - {"config", "neighbor", "afi-safi"}
        or cfg.keys() - {"local-as", "router-id"}
        or "local-as" not in cfg
        or not bgp.get("neighbor")
    ):
        raise ConfigError("Expected BGP with explicit neighbors and no other process settings")
    global_config = {"as": cfg["local-as"]}
    if "router-id" in cfg:
        global_config["router-id"] = cfg["router-id"]
    neighbors = {}
    roles = {peer["address"]: set() for peer in bgp["neighbor"]}
    for peer in bgp["neighbor"]:
        row = neighbors[peer["address"]] = _export_neighbor(peer, platform, policies)
        for family in peer.get("neighbor-afi-safi", []):
            if family["profile"] not in _NESTED or platform not in (None, family["profile"]):
                raise ConfigError("BGP neighbor family requires its matching source platform")
            _activate(row, family["name"], family["config"], policies, platform, roles)
    global_families = []
    for family in bgp.get("afi-safi", []):
        # A process-level family in XR and NX-OS is independent of any
        # neighbor activation. Never infer one from the other.
        if (
            family.keys() == {"name"}
            and family["name"] in _FAMILIES
            and (platform is None or platform in _SEPARATE_GLOBAL)
        ):
            af = _FAMILIES[family["name"]]
            global_families.append(
                {"afi-safi-name": af, "config": {"afi-safi-name": af, "enabled": True}}
            )
            continue
        if (
            (platform is not None and platform not in PEER_ACTIVATION)
            or family.keys() != {"name", "peer"}
            or not family["peer"]
        ):
            raise ConfigError("Cannot preserve this BGP address family in OpenConfig")
        for peer in family["peer"]:
            if peer.keys() != {"address", "config"} or peer["address"] not in neighbors:
                raise ConfigError("Expected BGP activation for a configured neighbor")
            _activate(
                neighbors[peer["address"]],
                family["name"],
                peer["config"],
                policies,
                platform,
                roles,
            )
    for address, values in roles.items():
        if len(values) > 1:
            raise ConfigError("OpenConfig cannot express different reflector roles on one neighbor")
        if values and None not in values:
            neighbors[address]["route-reflector"] = {"config": {_CLIENT: next(iter(values))}}
    settings = {
        "global": {"config": global_config},
        "neighbors": {"neighbor": list(neighbors.values())},
    }
    if global_families:
        settings["global"]["afi-safis"] = {"afi-safi": global_families}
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


def _import_role(row, platform):
    if "route-reflector" not in row:
        return None
    block = row["route-reflector"]
    config = block["config"]
    if set(block) != {"config"} or set(config) != {_CLIENT} or type(config[_CLIENT]) is not bool:
        raise ConfigError("Expected only an explicit neighbor reflector role")
    role = config[_CLIENT]
    if role is False and platform != "sonic":
        raise ConfigError("Only SONiC can preserve an explicit false reflector role")
    families = row.get("afi-safis", {}).get("afi-safi", [])
    if platform == "eos":
        # EOS applies the client role to the entire session. A v4 transport
        # can implicitly activate IPv4, even with just a v6 family supplied.
        if (
            families
            and ":" not in row["neighbor-address"]
            and not any(af["afi-safi-name"] == _FAMILIES["ipv4-unicast"] for af in families)
        ):
            raise ConfigError("Cannot widen an IPv6-only reflector to implicit EOS IPv4")
    elif platform not in _REFLECTOR_FAMILIES or not families:
        raise ConfigError("Target requires explicitly enabled reflector address families")
    return role


def import_bgp(bgp, platform, device, instance="default"):
    """Build the target's native activation layout only for explicitly enabled families."""
    config = bgp["global"]["config"]
    cfg = {"local-as": config["as"]}
    if "router-id" in config:
        cfg["router-id"] = config["router-id"]
    result = {"config": cfg, "neighbor": []}
    families = {}
    for af in bgp["global"].get("afi-safis", {}).get("afi-safi", []):
        name = _NAMES.get(af["afi-safi-name"])
        if platform not in _SEPARATE_GLOBAL or not name or af["config"].get("enabled") is not True:
            raise ConfigError("Expected an explicit global unicast family on IOS XR or NX-OS")
        families[name] = {"name": name}
    for row in bgp["neighbors"]["neighbor"]:
        peer = _import_neighbor(row)
        if "apply-policy" in row:
            if platform not in policy.SESSION_PLATFORMS:
                raise ConfigError("Target cannot preserve session-level route maps")
            peer["config"]["peer-controls"] = {"profile": platform, **policy.read_policy(row)}
        role = _import_role(row, platform)
        if role is not None and platform == "eos":
            peer["config"].setdefault("peer-controls", {"profile": platform})[_CLIENT] = role
        result["neighbor"].append(peer)
        vyos_maps = []
        for af in row.get("afi-safis", {}).get("afi-safi", []):
            name = _NAMES.get(af["afi-safi-name"])
            if not name or af["config"].get("enabled") is not True:
                raise ConfigError("Only explicitly enabled BGP unicast families are supported")
            activation = {"activate": True}
            if name in af:
                activation["peer-controls"] = _import_limit(af[name], platform)
            if role is not None and platform != "eos":
                activation.setdefault("peer-controls", {"profile": platform})[_CLIENT] = role
            if "apply-policy" in af:
                if platform not in policy.POLICY_PLATFORMS:
                    raise ConfigError("Target cannot preserve address-family route maps")
                maps = policy.read_policy(af, platform)
                if platform == "vyos":
                    for direction, key in _VYOS_DIRECTIONS.items():
                        vyos_maps.append(
                            {
                                "family": name,
                                "kind": "route-map",
                                "direction": direction,
                                "name": maps[key],
                            }
                        )
                    if "peer-controls" not in activation:
                        continue
                else:
                    activation.update(maps)
            if platform in _NESTED:
                peer.setdefault("neighbor-afi-safi", []).append(
                    {"name": name, "profile": platform, "config": activation}
                )
            elif platform in PEER_ACTIVATION:
                family = families.setdefault(name, {"name": name, "peer": []})
                family["peer"].append({"address": peer["address"], "config": activation})
            else:
                raise ConfigError("Specify a target supporting explicit BGP activation")
        if vyos_maps:
            extension = device.setdefault("vyos-bgp-policy", {"profile": "vyos", "neighbor": []})
            extension["neighbor"].append({"address": peer["address"], "vyos-af-policy": vyos_maps})
    if families:
        result["afi-safi"] = list(families.values())
    routing = device.setdefault("routing", {})
    process = routing.setdefault("bgp", {"config": {"local-as": cfg["local-as"]}})
    if process["config"]["local-as"] != cfg["local-as"]:
        raise ConfigError("Nexus BGP instances must share one local AS")
    if instance == "default":
        # The default table can appear after any number of named instances.
        if "neighbor" in process:
            raise ConfigError("Duplicate default BGP process")
        process.update(result)
        return
    if platform != "nxos":
        raise ConfigError("Named unicast BGP instances require an NX-OS target")
    vrf = {"profile": "nxos", "vrf": instance, "neighbor": result["neighbor"]}
    if "router-id" in cfg:
        vrf["router-id"] = cfg["router-id"]
    if families:
        vrf["afi-safi"] = result["afi-safi"]
    process.setdefault("vpn-instance", []).append(vrf)


def normalize_neighbors(bgp):
    rows = bgp["neighbors"]["neighbor"]
    rows.sort(key=lambda row: row["neighbor-address"])
    for row in rows:
        row.get("afi-safis", {}).get("afi-safi", []).sort(key=lambda af: af["afi-safi-name"])
