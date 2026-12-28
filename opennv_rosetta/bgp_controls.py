"""BGP import limits and route reflection with explicit native scope and units."""

import re

from .model import ConfigError

IOS = {"ios", "iosxe", "iosxe_sdwan"}
SUBMODE = {"iosxr", "nxos"}
FAMILIES = {"ipv4-unicast", "ipv6-unicast"}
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


def parse_cli(profile, command):
    if command == "route-reflector-client" and profile != "iosxe_sdwan":
        return {"route-reflector-client": True}
    if profile == "eos":
        if match := re.fullmatch(r"weight ([0-9]+)", command):
            return {"weight": decimal(match[1])}
        if match := re.fullmatch(r"route-map (\S+) (in|out)", command):
            return {"route-map-" + match[2]: match[1]}
        if match := re.fullmatch(r"maximum-routes ([0-9]+) warning-limit ([0-9]+)", command):
            return {"maximum-prefix": decimal(match[1]), "threshold-routes": decimal(match[2])}
        if match := re.fullmatch(r"maximum-routes ([0-9]+)( warning-only)?", command):
            values = {"maximum-prefix": decimal(match[1])}
            if match[2]:
                values["warning-only"] = True
            return values
        return None
    if profile == "vyos":
        if match := re.fullmatch(r"maximum-prefix ([0-9]+)", command):
            return {"maximum-prefix": decimal(match[1])}
        return None
    if profile in IOS | SUBMODE and (
        match := re.fullmatch(
            r"maximum-prefix ([0-9]+)(?: ([0-9]+))?(?:( warning-only)| restart ([0-9]+))?", command
        )
    ):
        values = {"maximum-prefix": decimal(match[1])}
        if match[2]:
            values["threshold-percent"] = decimal(match[2])
        if match[3]:
            values["warning-only"] = True
        if match[4]:
            values["restart-minutes"] = decimal(match[4])
        return values
    return None


def lines(profile, config, lead):
    if not (opts := config.get("peer-controls")):
        return
    if opts["profile"] != profile:
        raise ConfigError("BGP peer controls require the original native profile")
    if "maximum-prefix" in opts:
        keyword = "maximum-routes" if profile == "eos" else "maximum-prefix"
        cmd = lead + keyword + " " + str(opts["maximum-prefix"])
        if "threshold-percent" in opts:
            cmd += " " + str(opts["threshold-percent"])
        if "threshold-routes" in opts:
            cmd += " warning-limit " + str(opts["threshold-routes"])
        if opts.get("warning-only"):
            cmd += " warning-only"
        if "restart-minutes" in opts:
            cmd += " restart " + str(opts["restart-minutes"])
        yield cmd
    if "weight" in opts:
        yield lead + "weight " + str(opts["weight"])
    if opts.get("route-reflector-client"):
        yield lead + "route-reflector-client"
    for direction in ("in", "out"):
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


def _validate(config, allowed, local_as, remote_as, *, session=False):
    if not (options := config.get("peer-controls")):
        return
    profile = options["profile"]
    if profile not in allowed or len(options) == 1:
        raise ConfigError("Missing BGP control or incorrect native scope")
    if options.get("route-reflector-client") and (not local_as or remote_as != local_as):
        raise ConfigError("Route reflector clients require an internal peer")
    if profile != "sonic" and any(options.get(flag) is False for flag in FLAGS.values()):
        raise ConfigError("Explicitly disabled control requires native boolean support")
    if profile == "nxos" and options.get("maximum-prefix", 0) > 300000:
        raise ConfigError("Prefix limit exceeds the Nexus 9000 10.2 profile")
    if profile == "iosxe_sdwan" and options.keys() & {"route-reflector-client", "warning-only"}:
        raise ConfigError("Unsupported qualified managed neighbor option")
    if profile != "eos" and options.keys() & {"threshold-routes", "weight"}:
        raise ConfigError("Expected an EOS neighbor option")
    if options.keys() & {"route-map-in", "route-map-out"} and not (
        profile == "eos" or (profile in {"ios", "iosxe"} and session)
    ):
        raise ConfigError("Unsupported route-map location on this peer")
    if profile == "vyos" and set(options) - {"maximum-prefix", "route-reflector-client", "profile"}:
        raise ConfigError("Unexpected VyOS prefix option")
    if (
        profile in {"sonic", "eos"}
        and "restart-minutes" in options
        or profile != "sonic"
        and "restart-seconds" in options
    ):
        raise ConfigError("Incorrect native restart timer unit")
    actions = options.keys() & {
        "warning-only",
        "restart-minutes",
        "restart-seconds",
        "threshold-routes",
        "threshold-percent",
    }
    if actions and "maximum-prefix" not in options:
        raise ConfigError("Prefix limit options need an explicit limit")
    if options.get("warning-only") and actions & {"restart-seconds", "restart-minutes"}:
        raise ConfigError("Warning only and restart conflict")
    if profile == "eos":
        if (
            "threshold-percent" in options
            or len(actions) > 1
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
    for peer in bgp.get("neighbor", []):
        config = peer["config"]
        remote_as = config.get("remote-as")
        neighbors[peer["address"]] = remote_as
        _validate(config, {"ios", "iosxe", "eos"}, local_as, remote_as, session=True)
        for af in peer.get("neighbor-afi-safi", []):
            profile = af["profile"]
            cfg = af["config"]
            if af["name"] in {"link-state", "link-state-link-state"}:
                platforms = {"nxos", "vyos"} if af["name"] == "link-state" else {"iosxr"}
                if profile not in platforms or cfg != {"activate": True}:
                    raise ConfigError("Expected profile-specific BGP link-state activation")
                continue
            if profile in {"sonic", "vyos"} and (
                set(cfg) - {"activate", "peer-controls"}
                or (profile == "vyos" and "peer-controls" not in cfg)
            ):
                raise ConfigError("Invalid neighbor family data for this profile")
            _validate(cfg, {profile}, local_as, remote_as)
    for family in bgp.get("afi-safi", []):
        for peer in family.get("peer", []):
            _validate(peer.get("config", {}), IOS, local_as, neighbors.get(peer["address"]))
    for family in bgp.get("vrf-afi-safi", []):
        for peer in family.get("neighbor", []):
            _validate(
                peer["config"], {family["profile"]}, local_as, peer["config"].get("remote-as")
            )
