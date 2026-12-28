"""Typed VyOS IPv4/IPv6 input and forward base-filter chains."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError
from .vyos_offload import valid_name

PROFILES = {"vyos"}
_FAMILIES = {"ipv4": 4, "ipv6": 6}
_HOOKS = {"input", "forward"}
_ACTIONS = {"accept", "drop", "reject"}
_RULE_ACTIONS = _ACTIONS | {"offload"}
_PROTOCOLS = {"tcp", "udp", "icmp", "icmpv6"}
_STATES = {"established", "invalid", "new", "related"}
_RATE = re.compile(r"([1-9][0-9]*)/(second|minute|hour|day)")


def _fail(message="Invalid or unsupported VyOS base firewall setting"):
    raise ConfigError(message)


def _prefix(value, family):
    try:
        if not isinstance(value, str) or "/" not in value:
            raise ValueError
        network = ipaddress.ip_network(value, strict=True)
        if network.version != _FAMILIES[family]:
            raise ValueError
        return str(network)
    except (ValueError, TypeError):
        _fail("Invalid or mismatched VyOS firewall prefix")


def _rate(value):
    if not isinstance(value, str) or not _RATE.fullmatch(value):
        _fail("VyOS firewall rate must be a positive integer per second, minute, hour, or day")
    return value


def _dscp(value):
    if type(value) is int and 0 <= value <= 63:
        return value
    if isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]?", value) and int(value) <= 63:
        return int(value)
    _fail("VyOS firewall DSCP must be a number from 0 through 63")


def _chain(settings, family, hook):
    for row in settings["base-chain"]:
        if row["family"] == family and row["hook"] == hook:
            return row
    row = {"family": family, "hook": hook, "base-rule": []}
    settings["base-chain"].append(row)
    return row


def _put(row, key, value):
    if key in row:
        _fail("Duplicate VyOS firewall rule setting")
    row[key] = value


class Projection:
    def __init__(self, profile):
        if profile not in PROFILES:
            _fail("VyOS base firewall is supported only for VyOS")
        self.settings = {"profile": profile, "base-chain": []}
        self.rules = {}

    def consume(self, stmt):
        fields = stmt.fields
        if (
            not isinstance(fields, tuple)
            or len(fields) < 3
            or fields[:2] not in {("set", "firewall"), ("delete", "firewall")}
        ):
            return False
        if fields[0] == "delete":
            if (
                len(fields) >= 5
                and fields[2] in _FAMILIES
                and fields[3] in _HOOKS
                and fields[4] == "filter"
            ):
                _fail("VyOS firewall delete commands are not candidate settings")
            return False
        if (
            len(fields) < 5
            or fields[2] not in _FAMILIES
            or fields[3] not in _HOOKS
            or fields[4] != "filter"
        ):
            return False
        if len(fields) < 7:
            _fail()
        family, hook = fields[2:4]
        tail = fields[5:]
        chain = _chain(self.settings, family, hook)
        if tail[0] == "default-action":
            if len(tail) != 2 or tail[1] not in _ACTIONS:
                _fail("Unsupported VyOS firewall default action")
            _put(chain, "default-action", tail[1])
            return True
        if tail[0] != "rule" or len(tail) < 4 or not re.fullmatch(r"[1-9][0-9]{0,5}", tail[1]):
            _fail("Unsupported VyOS base firewall path")
        number = int(tail[1])
        key = family, hook, number
        if key not in self.rules:
            self.rules[key] = {"number": number}
            chain["base-rule"].append(self.rules[key])
        rule = self.rules[key]
        path = tail[2:]
        if path[0] == "action" and len(path) == 2 and path[1] in _RULE_ACTIONS:
            _put(rule, "action", path[1])
            return True
        if path[0] == "offload-target" and len(path) == 2 and valid_name(path[1]):
            _put(rule, "offload-target", path[1])
            return True
        if path[0] == "protocol" and len(path) == 2 and path[1] in _PROTOCOLS:
            _put(rule, "protocol", path[1])
            return True
        if path[0] in {"source", "destination"} and len(path) == 3 and path[1] == "address":
            _put(rule, f"{path[0]}-prefix", _prefix(path[2], family))
            return True
        if path[0] == "destination" and len(path) == 3 and path[1] == "port":
            if not re.fullmatch(r"[1-9][0-9]{0,4}", path[2]) or int(path[2]) > 65535:
                _fail("VyOS firewall destination port must be 1 through 65535")
            _put(rule, "destination-port", int(path[2]))
            return True
        if path[0] == "state" and len(path) == 2 and path[1] in _STATES:
            rule.setdefault("state", [])
            if path[1] in rule["state"]:
                _fail("Duplicate VyOS firewall state")
            rule["state"].append(path[1])
            return True
        if path[0] == "limit" and path[1:2] == ("rate",) and len(path) == 3:
            _put(rule, "limit-rate", _rate(path[2]))
            return True
        if path[:2] == ("set", "dscp") and len(path) == 3:
            _put(rule, "set-dscp", _dscp(path[2]))
            return True
        _fail("Unsupported VyOS base firewall rule criterion")

    def data(self):
        return validate(self.settings) if self.settings["base-chain"] else None


def validate(data):
    if (
        not isinstance(data, dict)
        or set(data) != {"profile", "base-chain"}
        or data["profile"] != "vyos"
    ):
        _fail("Invalid VyOS base firewall model")
    if not isinstance(data["base-chain"], list) or not data["base-chain"]:
        _fail("At least one VyOS base firewall chain is required")
    chains, checked = set(), []
    for chain in data["base-chain"]:
        if (
            not isinstance(chain, dict)
            or set(chain) - {"family", "hook", "default-action", "base-rule"}
            or not {"family", "hook", "base-rule"} <= set(chain)
        ):
            _fail("Invalid VyOS firewall chain fields")
        family, hook = chain["family"], chain["hook"]
        key = (family, hook)
        if (
            not isinstance(family, str)
            or family not in _FAMILIES
            or not isinstance(hook, str)
            or hook not in _HOOKS
            or key in chains
        ):
            _fail("Invalid or duplicate VyOS firewall chain")
        chains.add(key)
        if "default-action" in chain and (
            not isinstance(chain["default-action"], str) or chain["default-action"] not in _ACTIONS
        ):
            _fail("Unsupported VyOS firewall default action")
        if not isinstance(chain["base-rule"], list) or (
            not chain["base-rule"] and "default-action" not in chain
        ):
            _fail()
        numbers, rules = set(), []
        for row in chain["base-rule"]:
            allowed = {
                "number",
                "action",
                "source-prefix",
                "destination-prefix",
                "protocol",
                "destination-port",
                "state",
                "limit-rate",
                "set-dscp",
                "offload-target",
            }
            if (
                not isinstance(row, dict)
                or set(row) - allowed
                or not {"number", "action"} <= set(row)
            ):
                _fail("Invalid VyOS firewall rule")
            n = row["number"]
            if type(n) is not int or not 1 <= n <= 999999 or n in numbers:
                _fail("Invalid or duplicate VyOS firewall rule number")
            numbers.add(n)
            if not isinstance(row["action"], str) or row["action"] not in _RULE_ACTIONS:
                _fail("Unsupported VyOS firewall action")
            out = {"number": n, "action": row["action"]}
            if row["action"] == "offload":
                if hook != "forward" or not valid_name(row.get("offload-target")):
                    _fail("VyOS offload requires a forward rule and flowtable target")
                out["offload-target"] = row["offload-target"]
            elif "offload-target" in row:
                _fail("Unexpected VyOS flowtable target on a non-offload rule")
            for field in ("source-prefix", "destination-prefix"):
                if field in row:
                    out[field] = _prefix(row[field], family)
            if "protocol" in row:
                if (
                    not isinstance(row["protocol"], str)
                    or row["protocol"] not in _PROTOCOLS
                    or (row["protocol"] == "icmp" and family != "ipv4")
                    or (row["protocol"] == "icmpv6" and family != "ipv6")
                ):
                    _fail("Protocol does not match VyOS firewall family")
                out["protocol"] = row["protocol"]
            if "destination-port" in row:
                if (
                    type(row["destination-port"]) is not int
                    or not 1 <= row["destination-port"] <= 65535
                    or row.get("protocol") not in {"tcp", "udp"}
                ):
                    _fail("VyOS destination port requires TCP or UDP")
                out["destination-port"] = row["destination-port"]
            if "state" in row:
                states = row["state"]
                if (
                    not isinstance(states, list)
                    or not states
                    or any(not isinstance(s, str) or s not in _STATES for s in states)
                    or len(states) != len(set(states))
                ):
                    _fail("Invalid VyOS firewall connection state")
                out["state"] = sorted(states)
            if "limit-rate" in row:
                out["limit-rate"] = _rate(row["limit-rate"])
            if "set-dscp" in row:
                if hook != "forward":
                    _fail("VyOS DSCP marking is modeled only on forward filters")
                if type(row["set-dscp"]) is not int:
                    _fail("VyOS firewall DSCP must be a modeled integer")
                out["set-dscp"] = _dscp(row["set-dscp"])
            rules.append(out)
        rules.sort(key=lambda r: r["number"])
        checked.append(
            {
                "family": family,
                "hook": hook,
                **(
                    {"default-action": chain["default-action"]} if "default-action" in chain else {}
                ),
                "base-rule": rules,
            }
        )
    checked.sort(key=lambda c: (c["family"], c["hook"]))
    return {"profile": "vyos", "base-chain": checked}


def render(profile, data):
    checked = validate(data)
    if profile != "vyos":
        _fail("VyOS base firewall cannot render for another profile")
    lines = []
    for chain in checked["base-chain"]:
        root = f"set firewall {chain['family']} {chain['hook']} filter"
        if "default-action" in chain:
            lines.append(f"{root} default-action {chain['default-action']}\n")
        for row in chain["base-rule"]:
            base = f"{root} rule {row['number']}"
            for field, value in row.items():
                if field in {"number", "action"}:
                    continue
                if field in {"source-prefix", "destination-prefix"}:
                    lines.append(f"{base} {field.split('-')[0]} address {value}\n")
                elif field == "destination-port":
                    lines.append(f"{base} destination port {value}\n")
                elif field == "state":
                    lines.extend(f"{base} state {state}\n" for state in value)
                elif field == "limit-rate":
                    lines.append(f"{base} limit rate {value}\n")
                elif field == "offload-target":
                    lines.append(f"{base} offload-target {value}\n")
                elif field == "set-dscp":
                    lines.append(f"{base} set dscp {value}\n")
                else:
                    lines.append(f"{base} {field.replace('-', ' ')} {value}\n")
            lines.append(f"{base} action {row['action']}\n")
    return "".join(lines)


def issues(data):
    checked = validate(data)
    result = {
        "vyos-firewall-input-policy-review-required"
        for c in checked["base-chain"]
        if c["hook"] == "input"
    }
    if any(c["hook"] == "forward" for c in checked["base-chain"]):
        result.add("vyos-firewall-forwarding-policy-review-required")
    for chain in checked["base-chain"]:
        rules = chain["base-rule"]
        for i, rule in enumerate(rules):
            if rule["action"] != "offload":
                continue

            # A subsequent drop can still leave the connection in the fast path.
            def match(row):
                return {
                    k: v for k, v in row.items() if k not in {"action", "number", "offload-target"}
                }

            if (
                i + 1 == len(rules)
                or rules[i + 1]["action"] != "accept"
                or match(rule) != match(rules[i + 1])
            ):
                result.add("vyos-offload-matching-following-accept-unconfirmed")
            if set(rule.get("state", ())) != {"established"}:
                result.add("vyos-offload-connection-state-review-required")
    if any("limit-rate" in r for c in checked["base-chain"] for r in c["base-rule"]):
        result.add("vyos-firewall-rate-limit-review-required")
    if any("set-dscp" in r for c in checked["base-chain"] for r in c["base-rule"]):
        result.add("vyos-firewall-dscp-trust-and-marking-review-required")
    return result
