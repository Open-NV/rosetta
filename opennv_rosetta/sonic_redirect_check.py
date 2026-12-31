"""Compare saved SONiC ingress rules with contemporaneous rule, port and neighbor state."""

import ipaddress
import json
from collections import defaultdict

from .model import ROOT, ConfigError
from .native import decode_json
from .parsers import parse


def _require(ok):
    if not ok:
        raise ConfigError("Invalid SONiC redirect observation")


def _neighbors(keys):
    _require(isinstance(keys, list))
    result = defaultdict(set)
    for key in keys:
        _require(isinstance(key, str) and key.startswith("NEIGH_TABLE:"))
        port, sep, host = key[len("NEIGH_TABLE:") :].partition(":")
        _require(sep and port and "%" not in host)
        addr = str(ipaddress.ip_address(host))
        _require(port not in result[addr])
        result[addr].add(port)
    return result


def _check(snapshot):
    _require(
        isinstance(snapshot, dict)
        and set(snapshot) == {"readback", "table_status", "rule_status", "oper", "neighbors"}
    )
    readback = snapshot["readback"]
    _require(isinstance(readback, dict) and set(readback) == {"ACL_RULE", "ACL_TABLE"})
    for kind in ("table_status", "rule_status", "oper"):
        mapping = snapshot[kind]
        _require(isinstance(mapping, dict) and all(isinstance(v, str) for v in mapping.values()))
    neighbors = _neighbors(snapshot["neighbors"])
    obj = parse("sonic", json.dumps(readback))[ROOT]
    _require(set(obj) == {"packet-filters"})
    issues = []
    redirects = 0

    def flag(table, rule, issue):
        issues.append({"table": table, "priority": rule, "issue": issue})

    for index, table in enumerate(obj["packet-filters"]["access-list"], 1):
        _require(any("sonic-redirect" in r for r in table["rule"]))
        if any(
            k.startswith(table["name"] + "|") and k not in readback["ACL_RULE"]
            for k in snapshot["rule_status"]
        ):
            flag(index, None, "unexpected-rule-status")
        if snapshot["table_status"].get(table["name"]) != "Active":
            flag(index, None, "table-not-confirmed-active")
        if any(snapshot["oper"].get(p) != "up" for p in table["ports"]):
            flag(index, None, "ingress-not-confirmed-up")
        for rule in table["rule"]:
            priority = rule["priority"]
            if snapshot["rule_status"].get(rule["native-key"]) != "Active":
                flag(index, priority, "rule-not-confirmed-active")
            target = rule.get("sonic-redirect")
            if not target:
                continue
            redirects += 1
            egress = set()
            if "port" in target:
                egress.add(target["port"])
            missing = False
            for hop in target.get("redirect-next-hop", []):
                seen = neighbors.get(hop["address"], set())
                port = hop.get("outgoing-interface")
                if port:
                    missing |= port not in seen
                    egress.add(port)
                elif len(seen) == 1:
                    egress.update(seen)
                else:
                    missing = True
            if missing:
                flag(index, priority, "next-hop-not-confirmed")
            if any(snapshot["oper"].get(p) != "up" for p in egress):
                flag(index, priority, "egress-not-confirmed-up")
    _require(redirects)
    return {
        "passed_known_checks": not issues,
        "redirects": redirects,
        "findings": issues,
        "forwarding_verified": False,
    }


def check_sonic_redirect(text):
    """Check an offline snapshot. Never include device identifiers or raw input in errors."""
    try:
        _require(isinstance(text, str))
        return _check(decode_json(text))
    except (ValueError, TypeError, KeyError, ConfigError, RecursionError):
        raise ConfigError("Invalid SONiC redirect observation") from None
