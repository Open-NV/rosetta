"""BGP import limits and route reflection with explicit native scope and units."""

import re

from .model import ConfigError, ip

IOS = {"ios", "iosxe", "iosxe_sdwan"}
SUBMODE = {"iosxr", "nxos"}
DISCARD_ACTION = {"iosxe": "discard-extra", "nxos": "discard", "iosxr": "discard-extra-paths"}
XR_SESSION_TIMER = "prefix-limit-restart-seconds"
FAMILIES = {"ipv4-unicast", "ipv6-unicast"}
PREFIX_LISTS = {"prefix-list-in", "prefix-list-out"}
NUMBERS = {
    "max_prefix_limit": "maximum-prefix",
    "max_prefix_warning_threshold": "threshold-percent",
    "max_prefix_restart_interval": "restart-seconds",
}
FLAGS = {"rrclient": "route-reflector-client", "max_prefix_warning_only": "warning-only"}


def decimal(value):
    if not isinstance(value, str) or not re.fullmatch("0|[1-9][0-9]{0,9}", value):
        raise ConfigError("Invalid BGP neighbor control number")
    return int(value)


def attach(config, profile, items):
    options = config.setdefault("peer-controls", {"profile": profile})
    if options["profile"] != profile or set(options) & set(items):
        raise ConfigError("Conflicting or duplicate BGP neighbor control")
    options.update(items)


def parse_router_policy(profile, command):
    """Accept only router-mode controls on a direct IPv4 neighbor."""
    if profile in {"ios", "iosxe"}:
        if route_map := re.fullmatch(r"route-map (\S+) (in|out)", command):
            return {"route-map-" + route_map[2]: route_map[1]}
        if default := re.fullmatch(r"default-originate(?: route-map (\S+))?", command):
            opts = {"default-originate": True}
            if default[1]:
                opts["default-originate-route-map"] = default[1]
            return opts
        if command == "soft-reconfiguration inbound":
            return {"soft-reconfiguration-inbound": True}
        if ttl := re.fullmatch(r"ttl-security hops ([0-9]+)", command):
            return {"ttl-security-hops": decimal(ttl[1])}
    if profile == "eos" and (ttl := re.fullmatch(r"ttl maximum-hops ([0-9]+)", command)):
        return {"ttl-security-hops": decimal(ttl[1])}
    return None


def eos_communities(command):
    """Parse a full selector without evaluating incremental add/remove operations."""
    if command == "send-community":
        return {"eos-send-community": ["bare"]}
    if re.fullmatch(r"send-community(?: (?:standard|extended|large)){1,3}", command):
        selected = command.split()[1:]
        validate_eos_communities(selected)
        return {"eos-send-community": selected}
    return None


def validate_eos_communities(selected):
    if (
        not selected
        or len(selected) != len(set(selected))
        or ("bare" in selected and len(selected) != 1)
    ):
        raise ConfigError("Expected distinct EOS community types or the bare command")


def eos_community_line(selected):
    return "send-community" + ("" if selected == ["bare"] else " " + " ".join(selected))


def parse_cli(profile, command):
    if profile in {"ios", "iosxe"} and (
        item := re.fullmatch(r"prefix-list (\S+) (in|out)", command)
    ):
        return {"prefix-list-" + item[2]: item[1]}
    if command == "route-reflector-client" and profile != "iosxe_sdwan":
        return {"route-reflector-client": True}
    if profile == "eos":
        if selected := eos_communities(command):
            return selected
        if match := re.fullmatch(r"weight ([0-9]+)", command):
            return {"weight": decimal(match[1])}
        if match := re.fullmatch(r"route-map (\S+) (in|out)", command):
            return {"route-map-" + match[2]: match[1]}
        if match := re.fullmatch(
            r"maximum-routes ([0-9]+) warning-limit ([0-9]+)( percent)?( warning-only)?", command
        ):
            threshold = "threshold-percent" if match[3] else "threshold-routes"
            values = {"maximum-prefix": decimal(match[1]), threshold: decimal(match[2])}
            if match[4]:
                values["warning-only"] = True
            return values
        if match := re.fullmatch(r"maximum-routes ([0-9]+)( warning-only)?", command):
            values = {"maximum-prefix": decimal(match[1])}
            if match[2]:
                values["warning-only"] = True
            return values
        return None
    if profile == "vyos":
        if match := re.fullmatch(r"(maximum-prefix(?:-out)?) ([0-9]+)", command):
            return {match[1]: decimal(match[2])}
        return None
    if profile in IOS | SUBMODE and (
        match := re.fullmatch(
            r"maximum-prefix ([0-9]+)(?: ([0-9]+))?"
            r"(?:( warning-only)| restart ([0-9]+)| (discard|discard-extra|discard-extra-paths))?",
            command,
        )
    ):
        values = {"maximum-prefix": decimal(match[1])}
        if match[2]:
            values["threshold-percent"] = decimal(match[2])
        if match[3]:
            values["warning-only"] = True
        if match[4]:
            values["restart-minutes"] = decimal(match[4])
        if match[5]:
            if match[5] != DISCARD_ACTION.get(profile):
                raise ConfigError("Prefix discard action requires the matching platform")
            values["discard-excess"] = True
        return values
    return None


def group_name(value):
    # Keep group references distinct from IP literals and wildcard syntax.
    return (
        value.casefold() != "all"
        and re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_.-]{0,127}", value) is not None
    )


def prefix_line(profile, opts, lead):
    keyword = "maximum-routes" if profile == "eos" else "maximum-prefix"
    cmd = lead + keyword + " " + str(opts["maximum-prefix"])
    if "threshold-percent" in opts:
        threshold = opts["threshold-percent"]
        cmd += f" warning-limit {threshold} percent" if profile == "eos" else f" {threshold}"
    if "threshold-routes" in opts:
        cmd += " warning-limit " + str(opts["threshold-routes"])
    if opts.get("warning-only"):
        cmd += " warning-only"
    if opts.get("discard-excess"):
        if profile not in DISCARD_ACTION:
            raise ConfigError("Unsupported prefix discard profile")
        cmd += " " + DISCARD_ACTION[profile]
    if "restart-minutes" in opts:
        cmd += " restart " + str(opts["restart-minutes"])
    return cmd


def lines(profile, config, lead):
    if not (opts := config.get("peer-controls")):
        return
    if opts["profile"] != profile:
        raise ConfigError("BGP peer controls require the original native profile")
    if "eos-send-community" in opts:
        yield lead + eos_community_line(opts["eos-send-community"])
    if "maximum-prefix" in opts:
        yield prefix_line(profile, opts, lead)
    if "maximum-prefix-out" in opts:
        yield lead + "maximum-prefix-out " + str(opts["maximum-prefix-out"])
    if XR_SESSION_TIMER in opts:
        yield lead + "maximum-prefix-restart-time " + str(opts[XR_SESSION_TIMER])
    if "ttl-security-hops" in opts:
        command = "ttl maximum-hops" if profile == "eos" else "ttl-security hops"
        yield lead + f"{command} {opts['ttl-security-hops']}"
    if opts.get("default-originate"):
        command = lead + "default-originate"
        if name := opts.get("default-originate-route-map"):
            command += " route-map " + name
        yield command
    if opts.get("soft-reconfiguration-inbound"):
        yield lead + "soft-reconfiguration inbound"
    if "weight" in opts:
        yield lead + "weight " + str(opts["weight"])
    if opts.get("route-reflector-client"):
        yield lead + "route-reflector-client"
    for direction in ("in", "out"):
        if name := opts.get("prefix-list-" + direction):
            yield lead + f"prefix-list {name} {direction}"
        if name := opts.get("route-map-" + direction):
            yield lead + f"route-map {name} {direction}"


def sonic(fields):
    if fields.get("admin_status") != "up" or set(fields) - {"admin_status", *NUMBERS, *FLAGS}:
        raise ConfigError("Expected a supported active SONiC neighbor family")
    result = {}
    for key, field in NUMBERS.items():
        if key in fields:
            result[field] = decimal(fields[key])
    for key, field in FLAGS.items():
        if key in fields:
            if fields[key] not in ("true", "false"):
                raise ConfigError("Invalid SONiC neighbor boolean")
            result[field] = fields[key] == "true"
    return result


def render_sonic(peer, db):
    for row in peer.get("neighbor-afi-safi", []):
        if row["profile"] != "sonic":
            raise ConfigError("SONiC neighbor family requires a SONiC profile")
        values = {"admin_status": "up"}
        controls = row["config"].get("peer-controls", {})
        for key, field in {**NUMBERS, **FLAGS}.items():
            if field in controls:
                values[key] = str(controls[field]).lower()
        name = row["name"].replace("-", "_")
        key = f"default|{peer['address']}|{name}"
        db.setdefault("BGP_NEIGHBOR_AF", {})[key] = values


def _validate_router_policy(config, options, address, local_as, remote_as):
    policy = {"default-originate", "default-originate-route-map", "soft-reconfiguration-inbound"}
    if not options.keys() & (policy | {"ttl-security-hops"}):
        return
    if not address or not remote_as:
        raise ConfigError("Direct router-mode BGP neighbor with remote AS required")
    ip(address, family=4)
    profile = options["profile"]
    if options.keys() & policy:
        if profile not in {"ios", "iosxe"}:
            raise ConfigError("Unsupported global IPv4 BGP policy profile")
        for key in ("default-originate", "soft-reconfiguration-inbound"):
            if key in options and options[key] is not True:
                raise ConfigError("Expected an enabled BGP neighbor policy")
        if "default-originate-route-map" in options and "default-originate" not in options:
            raise ConfigError("Conditional origination requires default-originate")
    if "ttl-security-hops" in options:
        if "ebgp-multihop" in config:
            raise ConfigError("Combined multihop and TTL security is outside the session profile")
        if profile != "eos" and (remote_as == local_as or not options["ttl-security-hops"]):
            raise ConfigError("Cisco TTL security needs an external peer and a positive hop count")


def _validate(config, allowed, local_as, remote_as, *, session_address=None, family=None):
    if not (options := config.get("peer-controls")):
        return
    profile = options["profile"]
    if profile not in allowed or len(options) == 1:
        raise ConfigError("Missing BGP control or incorrect native scope")
    if profile == "iosxr" and session_address is not None:
        if not remote_as or set(options) != {"profile", XR_SESSION_TIMER}:
            raise ConfigError("Only the explicit IOS XR prefix restart timer is in neighbor scope")
    elif XR_SESSION_TIMER in options:
        raise ConfigError("Prefix restart seconds require an IOS XR neighbor")
    if PREFIX_LISTS.intersection(options):
        if profile not in {"ios", "iosxe"} or not remote_as:
            raise ConfigError(
                "Direct neighbor prefix lists require an IOS or IOS XE peer with its own AS"
            )
        if session_address:
            ip(session_address, family=4)
        elif family not in FAMILIES:
            raise ConfigError("Direct prefix lists require a unicast family")
    _validate_router_policy(config, options, session_address, local_as, remote_as)
    if options.get("route-reflector-client") and (not local_as or remote_as != local_as):
        raise ConfigError("Route reflector clients require an internal peer")
    if profile != "sonic" and any(options.get(flag) is False for flag in FLAGS.values()):
        raise ConfigError("Explicitly disabled control requires native boolean support")
    if profile == "nxos" and options.get("maximum-prefix", 0) > 300000:
        raise ConfigError("Prefix limit exceeds the Nexus 9000 10.2 profile")
    if profile == "iosxe_sdwan" and options.keys() & {"route-reflector-client", "warning-only"}:
        raise ConfigError("Unsupported qualified managed neighbor option")
    if "eos-send-community" in options:
        if profile != "eos" or not session_address or not remote_as:
            raise ConfigError(
                "EOS community transmission needs a direct neighbor or a defined group"
            )
        validate_eos_communities(options["eos-send-community"])
    if profile != "eos" and options.keys() & {"threshold-routes", "weight"}:
        raise ConfigError("Expected an EOS neighbor option")
    if options.keys() & {"route-map-in", "route-map-out"} and not (
        profile == "eos" or (profile in {"ios", "iosxe"} and session_address)
    ):
        raise ConfigError("Unsupported route-map location on this peer")
    if "maximum-prefix-out" in options and profile != "vyos":
        raise ConfigError("Outbound prefix caps require a VyOS neighbor address family")
    if profile == "vyos" and set(options) - {
        "maximum-prefix",
        "maximum-prefix-out",
        "route-reflector-client",
        "profile",
    }:
        raise ConfigError("Unexpected VyOS prefix option")
    if (
        profile in {"sonic", "eos"}
        and "restart-minutes" in options
        or profile != "sonic"
        and "restart-seconds" in options
    ):
        raise ConfigError("Incorrect native restart timer unit")
    actions = options.keys() & {
        "discard-excess",
        "warning-only",
        "restart-minutes",
        "restart-seconds",
        "threshold-routes",
        "threshold-percent",
    }
    if actions and "maximum-prefix" not in options:
        raise ConfigError("Prefix limit options need an explicit limit")
    if "discard-excess" in options and (
        options["discard-excess"] is not True
        or profile not in DISCARD_ACTION
        or actions & {"warning-only", "restart-minutes", "restart-seconds"}
    ):
        raise ConfigError("Discard must be the only prefix overflow action")
    if options.get("warning-only") and actions & {"restart-seconds", "restart-minutes"}:
        raise ConfigError("Warning only and restart conflict")
    if profile == "eos":
        if (
            options.get("threshold-percent") == 0
            or {"threshold-routes", "threshold-percent"} <= actions
            or options.get("maximum-prefix", 0) > 4294967294
        ):
            raise ConfigError("Invalid EOS maximum-routes action or count")
        if options.get("threshold-routes", 0) > options.get("maximum-prefix", 0):
            raise ConfigError("Warning count exceeds the configured maximum")
    elif options.get("maximum-prefix") == 0 or options.get("threshold-percent") == 0:
        raise ConfigError("Expected a positive prefix count and threshold")


def native_profiles(node):
    """Collect only the explicit profiles in a validated BGP subtree."""
    if isinstance(node, dict):
        for name, value in node.items():
            if name == "profile":
                yield value
            elif name == "iosxr-graceful-restart" and value is True:
                yield "iosxr"
            else:
                yield from native_profiles(value)
    elif isinstance(node, list):
        for item in node:
            yield from native_profiles(item)


def validate(bgp):
    if len(set(native_profiles(bgp))) > 1:
        raise ConfigError("Cannot mix native BGP profiles in one routing instance")
    local_as = bgp.get("config", {}).get("local-as")
    neighbors = {}
    global_filters = {}
    for peer in bgp.get("neighbor", []):
        config = peer["config"]
        remote_as = config.get("remote-as")
        neighbors[peer["address"]] = remote_as
        global_filters[peer["address"]] = PREFIX_LISTS.intersection(config.get("peer-controls", {}))
        _validate(
            config,
            {"ios", "iosxe", "eos", "iosxr"},
            local_as,
            remote_as,
            session_address=peer["address"],
        )
        for af in peer.get("neighbor-afi-safi", []):
            profile = af["profile"]
            cfg = af["config"]
            if af["name"] in {"link-state", "link-state-link-state"}:
                platforms = {"nxos", "vyos"} if af["name"] == "link-state" else {"iosxr"}
                if profile not in platforms or cfg != {"activate": True}:
                    raise ConfigError("Expected profile-specific BGP link-state activation")
                continue
            if profile in {"sonic", "vyos"} and set(cfg) - {"activate", "peer-controls"}:
                raise ConfigError("Invalid neighbor family data for this profile")
            _validate(cfg, {profile}, local_as, remote_as)
    for family in bgp.get("afi-safi", []):
        if "peer-group-limit" in family:
            if (
                family.get("profile") != "iosxe_sdwan"
                or family["name"] != "ipv4-unicast"
                or not family["peer-group-limit"]
                or not all(group_name(item["name"]) for item in family["peer-group-limit"])
            ):
                raise ConfigError("Expected managed IPv4 unicast BGP peer group limits")
        for peer in family.get("peer", []):
            cfg = peer.get("config", {})
            if family["name"] == "ipv4-unicast" and global_filters.get(
                peer["address"], set()
            ).intersection(cfg.get("peer-controls", {})):
                raise ConfigError(
                    "A BGP prefix list is assigned in both router and IPv4 family scope"
                )
            _validate(cfg, IOS, local_as, neighbors.get(peer["address"]), family=family["name"])
    for family in bgp.get("vrf-afi-safi", []):
        for peer in family.get("neighbor", []):
            _validate(
                peer["config"],
                {family["profile"]},
                local_as,
                peer["config"].get("remote-as"),
                family=family["name"],
            )
