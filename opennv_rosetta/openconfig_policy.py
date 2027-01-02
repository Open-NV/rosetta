"""Map permit-only prefix sets and ordered, terminating route-map statements."""

import re
from ipaddress import ip_network

from . import openconfig_xr_policy as xr
from .model import ConfigError
from .policy import LIST_PLATFORMS, decimal, validate_rule

ROOT = "openconfig-routing-policy:routing-policy"
POLICY_PLATFORMS = LIST_PLATFORMS | {"vyos", "iosxr", "sonic"}
SESSION_PLATFORMS = {"ios", "iosxe", "eos"}
LOCAL_PREF_PLATFORMS = SESSION_PLATFORMS
_BGP_ACTIONS = "openconfig-bgp-policy:bgp-actions"
ATTACHMENTS = {"route-map-in": "import-policy", "route-map-out": "export-policy"}
XR_ATTACHMENTS = {"route-policy-in": "import-policy", "route-policy-out": "export-policy"}
_RESULTS = {"permit": "ACCEPT_ROUTE", "deny": "REJECT_ROUTE"}
_ACTIONS = {value: key for key, value in _RESULTS.items()}
_MATCH = {"ipv4": "match-ipv4-prefix-list", "ipv6": "match-ipv6-prefix-list"}


def _rule(prefix, length, sequence):
    row = {"sequence": sequence, "prefix": prefix, "action": "permit"}
    try:
        network = ip_network(prefix)
    except ValueError:
        raise ConfigError("Expected a canonical prefix-set member") from None
    if length != "exact":
        match = re.fullmatch(r"([0-9]{1,3})\.\.([0-9]{1,3})", length)
        if not match:
            raise ConfigError("Expected a bounded prefix length range")
        lower, upper = map(int, match.groups())
        if (
            not network.prefixlen <= lower <= upper <= network.max_prefixlen
            or upper == network.prefixlen
        ):
            raise ConfigError("Invalid prefix length range")
        if lower > network.prefixlen:
            row["ge"] = lower
        if lower == network.prefixlen or upper < network.max_prefixlen:
            row["le"] = upper
    return row


def _member(row, index):
    # OpenConfig represents set membership, without native sequence or deny semantics.
    network = ip_network(row["prefix"])
    length = "exact"
    if row.keys() & {"ge", "le"}:
        low = row.get("ge", network.prefixlen)
        high = row.get("le", network.max_prefixlen)
        length = f"{low}..{high}"
    if row != _rule(row["prefix"], length, index * 10):
        raise ConfigError(
            "Expected permit-only prefix lists numbered 10, 20, ... with canonical ranges"
        )
    keys = {"ip-prefix": row["prefix"], "masklength-range": length}
    return {**keys, "config": dict(keys)}


def _definition(group, families, platform):
    name = group["name"]
    if group.keys() != {"name", "statement"} or not group["statement"]:
        raise ConfigError("Expected an ordered route map")
    statements = []
    family = None
    previous = 0
    for row in group["statement"]:
        key = str(row["sequence"])
        if row["sequence"] <= previous:
            raise ConfigError("Route-map statements must be in increasing sequence order")
        previous = row["sequence"]
        item = {
            "name": key,
            "config": {"name": key},
            "actions": {"config": {"policy-result": _RESULTS[row["action"]]}},
        }
        extra = row.keys() - {"sequence", "action", "local-preference"}
        if "local-preference" in row:
            if (platform is not None and platform not in LOCAL_PREF_PLATFORMS) or row[
                "action"
            ] != "permit":
                raise ConfigError("Target cannot preserve this local-preference action")
            item["actions"][_BGP_ACTIONS] = {"config": {"set-local-pref": row["local-preference"]}}
        if not extra:
            if row is not group["statement"][-1] or not family:
                raise ConfigError("Only a final fallback after a prefix match may be unconditional")
        else:
            kind = next((af for af, field in _MATCH.items() if extra == {field}), None)
            if not kind or family not in (None, kind):
                raise ConfigError("Expected a single address family and only prefix-list matches")
            if "local-preference" in row and kind != "ipv4":
                raise ConfigError("Local preference requires an IPv4 prefix-list match")
            family = kind
            match = row[_MATCH[kind]]
            if families.get(match) != family:
                raise ConfigError("A route-map match requires its own same-family prefix list")
            condition = {"prefix-set": match, "match-set-options": "ANY"}
            item["conditions"] = {"match-prefix-set": {"config": condition}}
        if "local-preference" in row and "conditions" not in item:
            raise ConfigError("Local preference requires a prefix-list match")
        statements.append(item)
    return (
        {"name": name, "config": {"name": name}, "statements": {"statement": statements}},
        family,
        any("local-preference" in row for row in group["statement"]),
    )


def export_policy(policy, platform):
    is_xr = bool(policy.keys() & {"prefix-set", "route-policy"})
    if platform is not None and is_xr != (platform == "iosxr"):
        raise ConfigError("XR destination policies require a matching source profile")
    if is_xr:
        policy = xr.to_lists(policy)
    if (
        (platform is not None and platform not in POLICY_PLATFORMS)
        or policy.keys() - {"prefix-list", "route-map"}
        or not policy.get("prefix-list")
    ):
        raise ConfigError("Unsupported routing policy for this OpenConfig profile")
    families = {}
    sets = []
    for group in policy["prefix-list"]:
        name = group["name"]
        family = group["family"]
        if group.keys() != {"name", "family", "rule"} or name in families or not group["rule"]:
            raise ConfigError("Expected uniquely named, explicitly numbered prefix lists")
        families[name] = family
        members = [_member(row, n) for n, row in enumerate(group["rule"], 1)]
        sets.append(
            {
                "name": name,
                "config": {"name": name, "mode": family.upper()},
                "prefixes": {"prefix": members},
            }
        )
    result = {"defined-sets": {"prefix-sets": {"prefix-set": sets}}}
    bindings = {}
    definitions = []
    for group in policy.get("route-map", []):
        definition, family, sets_local_pref = _definition(group, families, platform)
        bindings[is_xr, group["name"]] = (family, sets_local_pref)
        definitions.append(definition)
    if definitions:
        result["policy-definitions"] = {"policy-definition": definitions}
    return result, bindings


def import_policy(policy, platform):
    if platform is not None and platform not in POLICY_PLATFORMS:
        raise ConfigError("Target cannot preserve these prefix-list policies")
    result = {"prefix-list": []}
    families = {}
    for group in policy["defined-sets"]["prefix-sets"]["prefix-set"]:
        name = group["name"]
        family = group["config"]["mode"].lower()
        if family not in _MATCH:
            raise ConfigError("Each prefix set must have one address family")
        families[name] = family
        rules = []
        for index, item in enumerate(group["prefixes"]["prefix"], 1):
            rule = _rule(item["ip-prefix"], item["masklength-range"], index * 10)
            validate_rule(rule, 4 if family == "ipv4" else 6)
            rules.append(rule)
        result["prefix-list"].append({"name": name, "family": family, "rule": rules})
    for group in policy.get("policy-definitions", {}).get("policy-definition", []):
        statements = []
        for item in group["statements"]["statement"]:
            if item["actions"].keys() - {"config", _BGP_ACTIONS}:
                raise ConfigError("Unsupported OpenConfig route-map action")
            actions = item["actions"]["config"]
            bgp_container = item["actions"].get(_BGP_ACTIONS, {})
            if bgp_container.keys() - {"config"}:
                raise ConfigError("Unsupported OpenConfig BGP route-map action")
            bgp_actions = bgp_container.get("config", {})
            if actions.keys() != {"policy-result"} or bgp_actions.keys() - {"set-local-pref"}:
                raise ConfigError("Unsupported OpenConfig route-map action")
            row = {
                "sequence": decimal(item["name"], 4294967295),
                "action": _ACTIONS[actions["policy-result"]],
            }
            if "set-local-pref" in bgp_actions:
                if platform not in LOCAL_PREF_PLATFORMS or row["action"] != "permit":
                    raise ConfigError("Target cannot preserve this local-preference action")
                row["local-preference"] = bgp_actions["set-local-pref"]
            if "conditions" in item:
                match = item["conditions"]["match-prefix-set"]["config"]["prefix-set"]
                row[_MATCH[families[match]]] = match
            statements.append(row)
        result.setdefault("route-map", []).append({"name": group["name"], "statement": statements})
    return xr.from_lists(result) if platform == "iosxr" else result


def apply_policy(config, family, bindings):
    """Never let the model's implicit default reject change an unfiltered direction."""
    is_xr = config.keys() == XR_ATTACHMENTS.keys()
    attachments = XR_ATTACHMENTS if is_xr else ATTACHMENTS
    if config.keys() != attachments.keys():
        raise ConfigError("Supply both inbound and outbound route maps in the same scope")
    applied = {}
    for field, direction in attachments.items():
        name = config[field]
        binding = bindings.get((is_xr, name))
        if not binding or binding[0] != family:
            raise ConfigError("Include the route map and prefix lists for this address family")
        if binding[1] and (field != "route-map-in" or family != "ipv4"):
            raise ConfigError("Local preference requires an inbound IPv4 route map")
        applied[direction] = [name]
        applied["default-" + direction] = "REJECT_ROUTE"
    return {"config": applied}


def read_policy(row, platform=None):
    config = row["apply-policy"]["config"]
    result = {}
    attachments = XR_ATTACHMENTS if platform == "iosxr" else ATTACHMENTS
    for field, direction in attachments.items():
        if (
            len(config.get(direction, [])) != 1
            or config.get("default-" + direction) != "REJECT_ROUTE"
        ):
            raise ConfigError(
                "Expected one policy and explicit default rejection in each direction"
            )
        result[field] = config[direction][0]
    return result
