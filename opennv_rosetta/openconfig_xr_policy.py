"""Bridge IOS XR prefix sets and first-match RPL to the common filter projection."""

from ipaddress import ip_network

from . import xr_rpl
from .model import ConfigError

_ACTION = {"pass": "permit", "drop": "deny"}
_DISPOSITION = {v: k for k, v in _ACTION.items()}


def _prefix_list(group):
    family = None
    rules = []
    for entry in group["prefix-entry"]:
        network = ip_network(entry["prefix"])
        kind = f"ipv{network.version}"
        if family not in (None, kind):
            raise ConfigError("Separate IPv4 and IPv6 members of an XR prefix set before export")
        family = kind
        rule = {"prefix": entry["prefix"], "action": "permit", "sequence": entry["position"] * 10}
        low = entry.get("eq", entry.get("ge", network.prefixlen))
        high = entry.get("eq", entry.get("le", network.max_prefixlen))
        if entry.keys() & {"ge", "le", "eq"} and high > network.prefixlen:
            if low > network.prefixlen:
                rule["ge"] = low
            if low == network.prefixlen or high < network.max_prefixlen:
                rule["le"] = high
        rules.append(rule)
    return {"name": group["name"], "family": family, "rule": rules}


def to_lists(policy):
    if policy.keys() - {"prefix-set", "route-policy"} or not policy.get("prefix-set"):
        raise ConfigError("Expected only named IOS XR prefix sets and destination policies")
    sets = [_prefix_list(group) for group in policy["prefix-set"]]
    families = {row["name"]: row["family"] for row in sets}
    result = {"prefix-list": sets}
    for row in policy.get("route-policy", []):
        if row.keys() == {"name", xr_rpl.REF}:
            branches = [{xr_rpl.REF: row[xr_rpl.REF], "disposition": "pass"}]
            fallback = "drop"
        elif row.keys() == {"name", xr_rpl.FILTER}:
            block = row[xr_rpl.FILTER]
            branches, fallback = block[xr_rpl.BRANCH], block["otherwise"]
        else:
            raise ConfigError(
                "Expected terminating XR destination filters without attribute changes"
            )
        statements = []
        for index, branch in enumerate(branches, 1):
            name = branch[xr_rpl.REF]
            if name not in families:
                raise ConfigError("Include every IOS XR prefix set used by the policy")
            statements.append(
                {
                    "sequence": index * 10,
                    "action": _ACTION[branch["disposition"]],
                    f"match-{families[name]}-prefix-list": name,
                }
            )
        if fallback == "pass":
            statements.append({"sequence": (len(statements) + 1) * 10, "action": "permit"})
        result.setdefault("route-map", []).append({"name": row["name"], "statement": statements})
    return result


def _prefix_set(group):
    entries = []
    for index, rule in enumerate(group["rule"], 1):
        entry = {"position": index, "prefix": rule["prefix"]}
        high = rule.get("le", ip_network(rule["prefix"]).max_prefixlen)
        if rule.get("ge") == high:
            entry["eq"] = high
        else:
            for key in ("ge", "le"):
                if key in rule:
                    entry[key] = rule[key]
        entries.append(entry)
    return {"name": group["name"], "prefix-entry": entries}


def from_lists(policy):
    result = {"prefix-set": [_prefix_set(group) for group in policy["prefix-list"]]}
    for group in policy.get("route-map", []):
        branches = []
        fallback = "drop"
        statements = group["statement"]
        for index, item in enumerate(statements, 1):
            if item["sequence"] != 10 * index:
                raise ConfigError("XR has no statement numbers. Use ordered statements 10, 20, ...")
            ref = item.get("match-ipv4-prefix-list", item.get("match-ipv6-prefix-list"))
            if ref is None:
                if index != len(statements) or not branches or item["action"] != "permit":
                    raise ConfigError(
                        "Use default rejection or one final unconditional permit on XR"
                    )
                fallback = "pass"
            else:
                branches.append(
                    {
                        "position": index,
                        xr_rpl.REF: ref,
                        "disposition": _DISPOSITION[item["action"]],
                    }
                )
        if not branches:
            raise ConfigError("Expected an IOS XR destination test")
        row = {"name": group["name"]}
        xr_rpl.attach(row, branches, fallback)
        result.setdefault("route-policy", []).append(row)
    return result
