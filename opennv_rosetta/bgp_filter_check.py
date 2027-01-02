"""Compare expected prefix decisions against Rosetta's supported BGP policies."""

from ipaddress import ip_network

from .bgp_controls import FAMILIES, PREFIX_LISTS, native_profiles
from .model import ROOT as DEVICE
from .model import ConfigError, ip, validate
from .openconfig import INSTANCES, to_openconfig
from .openconfig_bgp import attach_vyos_maps
from .openconfig_policy import (
    ATTACHMENTS,
    BGP_ACTIONS,
    POLICY_PLATFORMS,
    ROOT,
    apply_policy,
    export_policy,
)

_KEYS = {"neighbor", "direction", "prefix", "expect"}
_ACTION = {"ACCEPT_ROUTE": "permit", "REJECT_ROUTE": "deny"}


def _member(entry):
    cfg = entry["config"]
    network = ip_network(cfg["ip-prefix"])
    lengths = cfg["masklength-range"]
    if lengths == "exact":
        return network, network.prefixlen, network.prefixlen
    lower, upper = lengths.split("..")
    return network, int(lower), int(upper)


def _decision(statements, sets, route):
    for statement in statements:
        if "conditions" in statement:
            match = statement["conditions"]["match-prefix-set"]["config"]["prefix-set"]
            if not any(
                low <= route.prefixlen <= high and route.subnet_of(parent)
                for parent, low, high in sets[match]
            ):
                continue
        result = statement["actions"]["config"]["policy-result"]
        actions = statement["actions"].get(BGP_ACTIONS, {}).get("config", {})
        return _ACTION[result], statement["name"], actions.get("set-local-pref")
    # Only the explicit default REJECT_ROUTE is supported by this converter.
    return "deny", None, None


def _attachments(data):
    bindings = {}
    limits = 0
    for table in data.get(INSTANCES, {}).get("network-instance", []):
        instance = table["name"]
        for protocol in table.get("protocols", {}).get("protocol", []):
            bgp = protocol.get("bgp", {})
            for peer in bgp.get("neighbors", {}).get("neighbor", []):
                address = peer["neighbor-address"]
                if "apply-policy" in peer:
                    bindings[instance, address, 4] = peer["apply-policy"]["config"]
                for family in peer.get("afi-safis", {}).get("afi-safi", []):
                    if any(
                        "prefix-limit" in family.get(key, {})
                        for key in ("ipv4-unicast", "ipv6-unicast")
                    ):
                        limits += 1
                    if "apply-policy" in family:
                        version = 4 if family["afi-safi-name"].endswith(":IPV4_UNICAST") else 6
                        bindings[instance, address, version] = family["apply-policy"]["config"]
    return bindings, limits


def _ordered_rules(group, platform):
    implicit = group.get("implicit-sequence-profile")
    if implicit and implicit != platform:
        raise ConfigError("Implicit prefix positions belong to another platform")
    rules = []
    for row in sorted(group["rule"], key=lambda r: r["sequence"]):
        if row.keys() - {"sequence", "action", "prefix", "ge", "le"}:
            raise ConfigError("Unsupported native prefix list condition")
        prefix = ip_network(row["prefix"])
        low = row.get("ge", prefix.prefixlen)
        high = row.get("le", prefix.max_prefixlen if "ge" in row else prefix.prefixlen)
        label = str(row["sequence"])
        rules.append((prefix, low, high, row["action"], "position-" + label if implicit else label))
    return rules


def _direct_lists(device, bgp):
    """Keep ordered native deny rules out of OpenConfig's unordered prefix sets."""
    groups = device.get("vyos-bgp-policy", {}).get("neighbor", [])
    if not any(
        item["kind"] == "prefix-list" for row in groups for item in row.get("vyos-af-policy", [])
    ):
        return {}
    policy = device.get("routing-policy", {})
    if set(policy) != {"prefix-list"}:
        raise ConfigError("Supply only direct VyOS prefix lists or only route maps")
    definitions = {}
    for group in policy["prefix-list"]:
        if group.keys() != {"name", "family", "rule"} or not group["rule"]:
            raise ConfigError("Expected explicitly numbered prefix rules")
        definitions[group["family"], group["name"]] = _ordered_rules(group, "vyos")
    known = {n["address"] for n in bgp.get("neighbor", [])}
    direct = {}
    for group in groups:
        address = group["address"]
        if group.keys() != {"address", "vyos-af-policy"} or address not in known:
            raise ConfigError("Supply direct filters on a configured VyOS peer")
        for item in group["vyos-af-policy"]:
            family = item["family"].split("-")[0]
            rules = definitions.get((family, item["name"]))
            if item["kind"] != "prefix-list" or not rules:
                raise ConfigError("Include the matching VyOS prefix list and family")
            direct["default", address, int(family[-1]), item["direction"]] = rules
    del device["vyos-bgp-policy"], device["routing-policy"]
    return direct


def _ios_filter_peers(bgp):
    """Resolve explicit attachments without changing the candidate."""
    for peer in bgp.get("neighbor", []):
        yield "default", peer, 4
    for family in bgp.get("afi-safi", []):
        if family["name"] in FAMILIES:
            for peer in family.get("peer", []):
                yield "default", peer, int(family["name"][3])
    for family in bgp.get("vrf-afi-safi", []):
        if family["vrf"] == "default":
            raise ConfigError("Ambiguous VRF name for default routing table")
        for peer in family.get("neighbor", []):
            yield family["vrf"], peer, int(family["name"][3])


def _ios_filters(device, bgp, platform):
    """Keep explicit neighbor lists ordered, including deny entries and overlapping prefixes."""
    peers = list(_ios_filter_peers(bgp))
    explicit = any(
        PREFIX_LISTS.intersection(p["config"].get("peer-controls", {})) for _, p, _ in peers
    )
    if not explicit and not bgp.get("vrf-afi-safi"):
        return None
    if (
        set(native_profiles(bgp)) != {platform}
        or bgp.get("peer-templates")
        or bgp.get("vpn-instance")
    ):
        raise ConfigError("Expected explicit IOS BGP unicast neighbors in a single native profile")

    policy = device.get("routing-policy", {})
    direct = {}
    bindings = {}
    limits = 0
    if explicit:
        if set(policy) != {"prefix-list"}:
            raise ConfigError("Supply only direct IOS prefix lists for the native filter check")
        data = {}
        lists = {
            (g["family"], g["name"]): _ordered_rules(g, platform) for g in policy["prefix-list"]
        }
    else:
        exported, sets = export_policy(policy, platform)
        data = {ROOT: exported}
    for instance, peer, version in peers:
        cfg = peer["config"]
        controls = cfg.get("peer-controls", {})
        if "inherit-session" in cfg or "inherit-policy" in cfg:
            raise ConfigError("Inherited filters cannot be checked as direct neighbor policy")
        limits += int("maximum-prefix" in controls)
        scope = (instance, peer["address"], version)
        maps = {
            k: v
            for attachment in (cfg, controls)
            for k, v in attachment.items()
            if k in ATTACHMENTS
        }
        if maps:
            if explicit or scope in bindings:
                raise ConfigError("Overlapping BGP policies need a separate review")
            bindings[scope] = apply_policy(maps, f"ipv{version}", sets)["config"]
        for field in PREFIX_LISTS.intersection(controls):
            rules = lists.get((f"ipv{version}", controls[field]))
            if not rules:
                raise ConfigError("Include a direct prefix list for the matching family")
            direction = "import" if field == "prefix-list-in" else "export"
            bindings.setdefault(scope, {})
            direct[(*scope, direction)] = rules
    networks = sum(len(f.get("network", [])) for f in bgp.get("vrf-afi-safi", []))
    networks += len(bgp.get("network", []))
    return data, bindings, limits, direct, networks


def _explicit_vyos_filters(device, bgp):
    """Consume a native requirement only for local checks of direct eBGP unicast peers."""
    cfg = bgp["config"]
    if cfg["process-tuning"] != {"profile": "vyos", "ebgp-requires-policy": [None]}:
        raise ConfigError("Unexpected settings alongside the VyOS eBGP policy requirement")
    del cfg["process-tuning"]
    direct = _direct_lists(device, bgp)
    attach_vyos_maps(device, "vyos")
    definitions = {}
    if "routing-policy" in device:
        _, definitions = export_policy(device["routing-policy"], "vyos")
    bindings = {}
    for peer in bgp.get("neighbor", []):
        remote = peer["config"].get("remote-as")
        if remote is None or remote == cfg.get("local-as"):
            raise ConfigError("Supply direct external peers for the VyOS policy check")
        for family in peer.get("neighbor-afi-safi", []):
            name = family["name"]
            if family["profile"] != "vyos" or name not in ("ipv4-unicast", "ipv6-unicast"):
                raise ConfigError("Expected a VyOS unicast family")
            version = 4 if name == "ipv4-unicast" else 6
            directions = {}
            for key, direction in ATTACHMENTS.items():
                route_map = family["config"].pop(key, None)
                if route_map is not None:
                    if definitions.get((False, route_map)) != (f"ipv{version}", False):
                        raise ConfigError("Include the VyOS route map for this address family")
                    directions[direction] = [route_map]
            bindings["default", peer["address"], version] = directions
    for instance, address, version, _ in direct:
        bindings.setdefault((instance, address, version), {})
    return bindings, direct


def check_filters(platform, model, cases):
    """Check only declared test routes. No route selection or session simulation."""
    if (
        platform not in POLICY_PLATFORMS
        or not isinstance(cases, list)
        or not 1 <= len(cases) <= 4096
    ):
        raise ConfigError("Expected a supported platform and a nonempty list of route cases")
    # A plain network declaration is an origination candidate, independent of
    # the filter applied to a route. Count these in the report, never change
    # the model passed by the caller or silently remove any policy settings.
    candidate = validate(model)
    bgp = candidate[DEVICE].get("routing", {}).get("bgp", {})
    networks = 0
    scopes = [bgp]
    if platform == "nxos":
        scopes.extend(bgp.get("vpn-instance", []))
    for scope in scopes:
        for family in scope.get("afi-safi", []):
            if "network" in family and (family.get("peer") or platform in {"iosxr", "nxos"}):
                networks += len(family.pop("network"))
    required = platform == "vyos" and "ebgp-requires-policy" in bgp.get("config", {}).get(
        "process-tuning", {}
    )
    # Preserve the native decisions separately. The public OpenConfig converter
    # still refuses to translate away the process-wide requirement.
    explicit, direct = _explicit_vyos_filters(candidate[DEVICE], bgp) if required else ({}, {})
    native = (
        _ios_filters(candidate[DEVICE], bgp, platform)
        if platform in {"ios", "iosxe", "iosxe_sdwan"}
        else None
    )
    if native is not None:
        data, bindings, limits, direct, extra_networks = native
        networks += extra_networks
    else:
        data = to_openconfig(candidate, platform=platform)
        bindings, limits = _attachments(data)
    if required:
        if bindings:
            raise ConfigError("Conflicting VyOS policy scopes")
        bindings = explicit
    if not bindings:
        raise ConfigError("Include complete BGP import and export filters")
    policy = data.get(ROOT, {})
    sets = {
        group["name"]: [_member(row) for row in group["prefixes"]["prefix"]]
        for group in policy.get("defined-sets", {}).get("prefix-sets", {}).get("prefix-set", [])
    }
    definitions = {
        row["name"]: row["statements"]["statement"]
        for row in policy.get("policy-definitions", {}).get("policy-definition", [])
    }
    seen = set()
    results = []
    for number, case in enumerate(cases, 1):
        if not isinstance(case, dict) or case.keys() - {"vrf", "expect-local-preference"} != _KEYS:
            raise ConfigError("Unexpected BGP test case fields")
        instance = case.get("vrf", "default")
        if not isinstance(instance, str) or not instance or instance.strip() != instance:
            raise ConfigError("Expected a nonempty VRF name")
        address, direction, expected = case["neighbor"], case["direction"], case["expect"]
        if "expect-local-preference" in case:
            pref = case["expect-local-preference"]
            if (
                (direction, expected) != ("import", "permit")
                or type(pref) is not int
                or not 0 <= pref <= 4294967295
            ):
                raise ConfigError("Expected an unsigned local preference on a permitted import")
        network = ip(case["prefix"], "network")
        if (
            network != case["prefix"]
            or ip(address) != address
            or direction not in ("import", "export")
            or expected not in ("permit", "deny")
            or (instance, address, direction, network) in seen
        ):
            raise ConfigError("Expected unique canonical route cases")
        seen.add((instance, address, direction, network))
        route = ip_network(network)
        binding = bindings.get((instance, address, route.version))
        if binding is None:
            raise ConfigError("Missing filters for the specified neighbor and address family")
        missing = required and direction + "-policy" not in binding
        preference = None
        if ordered := direct.get((instance, address, route.version, direction)):
            missing = False
            actual, rule = "deny", None
            for parent, low, high, action, sequence in ordered:
                if low <= route.prefixlen <= high and route.subnet_of(parent):
                    actual, rule = action, sequence
                    break
        elif not required and direction + "-policy" not in binding:
            raise ConfigError("Missing filters for the specified neighbor and direction")
        elif missing:
            actual, rule = "deny", None
        else:
            name = binding[direction + "-policy"][0]
            actual, rule, preference = _decision(definitions[name], sets, route)
        row = {"case": number, "expected": expected, "actual": actual, "statement": rule}
        if preference is not None or "expect-local-preference" in case:
            row["local-preference"] = preference
        if "expect-local-preference" in case:
            row["expected-local-preference"] = case["expect-local-preference"]
        if "vrf" in case:
            row["vrf"] = instance
        if missing:
            row["reason"] = "ebgp-requires-policy"
        results.append(row)
    return {
        "passed": all(
            row["expected"] == row["actual"]
            and (
                "expected-local-preference" not in row
                or row["expected-local-preference"] == row["local-preference"]
            )
            for row in results
        ),
        "network-statements-not-evaluated": networks,
        **({"prefix-limits-not-evaluated": limits} if limits else {}),
        "routes": results,
    }
