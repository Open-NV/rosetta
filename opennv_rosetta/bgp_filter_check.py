"""Compare expected prefix decisions against Rosetta's supported BGP policies."""

from ipaddress import ip_network

from .model import ROOT as DEVICE
from .model import ConfigError, ip, validate
from .openconfig import INSTANCES, to_openconfig
from .openconfig_policy import POLICY_PLATFORMS, ROOT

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
        return _ACTION[result], statement["name"]
    # Only the explicit default REJECT_ROUTE is supported by this converter.
    return "deny", None


def _attachments(data):
    bindings = {}
    limits = 0
    for table in data.get(INSTANCES, {}).get("network-instance", []):
        if table["name"] != "default":
            continue
        for protocol in table.get("protocols", {}).get("protocol", []):
            bgp = protocol.get("bgp", {})
            for peer in bgp.get("neighbors", {}).get("neighbor", []):
                address = peer["neighbor-address"]
                if "apply-policy" in peer:
                    bindings[address, 4] = peer["apply-policy"]["config"]
                for family in peer.get("afi-safis", {}).get("afi-safi", []):
                    if any(
                        "prefix-limit" in family.get(key, {})
                        for key in ("ipv4-unicast", "ipv6-unicast")
                    ):
                        limits += 1
                    if "apply-policy" in family:
                        version = 4 if family["afi-safi-name"].endswith(":IPV4_UNICAST") else 6
                        bindings[address, version] = family["apply-policy"]["config"]
    return bindings, limits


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
    for family in bgp.get("afi-safi", []):
        if "network" in family and (family.get("peer") or platform in {"iosxr", "nxos"}):
            networks += len(family.pop("network"))
    data = to_openconfig(candidate, platform=platform)
    bindings, limits = _attachments(data)
    if not bindings:
        raise ConfigError("Include complete BGP import and export filters")
    policy = data[ROOT]
    sets = {
        group["name"]: [_member(row) for row in group["prefixes"]["prefix"]]
        for group in policy["defined-sets"]["prefix-sets"]["prefix-set"]
    }
    definitions = {
        row["name"]: row["statements"]["statement"]
        for row in policy["policy-definitions"]["policy-definition"]
    }
    seen = set()
    results = []
    for number, case in enumerate(cases, 1):
        if not isinstance(case, dict) or case.keys() != _KEYS:
            raise ConfigError("Unexpected BGP test case fields")
        address, direction, expected = case["neighbor"], case["direction"], case["expect"]
        network = ip(case["prefix"], "network")
        if (
            network != case["prefix"]
            or ip(address) != address
            or direction not in ("import", "export")
            or expected not in ("permit", "deny")
            or (address, direction, network) in seen
        ):
            raise ConfigError("Expected unique canonical route cases")
        seen.add((address, direction, network))
        route = ip_network(network)
        binding = bindings.get((address, route.version))
        if not binding:
            raise ConfigError("Missing filters for the specified neighbor and address family")
        name = binding[direction + "-policy"][0]
        actual, rule = _decision(definitions[name], sets, route)
        results.append({"case": number, "expected": expected, "actual": actual, "statement": rule})
    return {
        "passed": all(row["expected"] == row["actual"] for row in results),
        "network-statements-not-evaluated": networks,
        **({"prefix-limits-not-evaluated": limits} if limits else {}),
        "routes": results,
    }
