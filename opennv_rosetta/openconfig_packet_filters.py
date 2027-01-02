"""Convert SONiC and VyOS packet filters to the common ordered ACL rule shape."""

import re

from .filter_native import validate_filters
from .model import ConfigError

_ANY = {"ipv4": "0.0.0.0/0", "ipv6": "::/0"}
_BASE = {"ipv4": "ip", "ipv6": "ipv6"}
_STAGE = {"INGRESS": "in", "EGRESS": "out"}
_NEXT = {"6": "tcp", "17": "udp"}
_ACTION = {"accept": "permit", "drop": "deny"}
_DIRECTIONS = ("source", "destination")
# The VyOS type-name selector follows nftables keywords. Keep the native
# parser's spelling and canonicalize only inside the portable projection.
_VYOS_TYPES = {
    "destination-unreachable": 1,
    "packet-too-big": 2,
    "time-exceeded": 3,
    "parameter-problem": 4,
    "echo-request": 128,
    "echo-reply": 129,
    "mld-listener-query": 130,
    "mld-listener-report": 131,
    "mld-listener-reduction": 132,
    "nd-router-solicit": 133,
    "nd-router-advert": 134,
    "nd-neighbor-solicit": 135,
    "nd-neighbor-advert": 136,
    "nd-redirect": 137,
    "mld2-listener-report": 143,
}


def _check(ok):
    if not ok:
        raise ConfigError("Cannot preserve packet filter priority, selectors or attachments")


def _entry(table, rule, index):
    family = table["family"]
    sonic = table["native-platform"] == "sonic"
    sequence = rule["sequence"]
    if sonic:
        # CONFIG_DB sort order is descending. Retain the original OpenConfig
        # sequence in the key, independent of the rank assigned to the hardware.
        pattern = re.escape(table["name"]) + r"\|RULE_([1-9][0-9]{0,4})"
        key = re.fullmatch(pattern, rule["native-key"])
        _check(key and sequence == index and rule["priority"] == len(table["rule"]) - index + 1)
        sequence = int(key[1])
    _check(rule["action"] in _ACTION)
    matches = {item["kind"]: item["value"] for item in rule["match"]}
    if sonic and family == "ipv6":
        value = matches.pop("next-header", None)
        _check(value is None or value in {*_NEXT, "58"})
        protocol = {**_NEXT, "58": "icmpv6"}.get(value)
    else:
        protocol = matches.pop("protocol", None)
        if not sonic and protocol == "all":
            protocol = None
        _check(protocol in {None, "tcp", "udp", "icmpv6"})
    icmp_type = matches.pop("icmpv6-type", None)
    icmp_code = matches.pop("icmpv6-code", None)
    if icmp_type is not None or icmp_code is not None:
        _check(family == "ipv6" and protocol == "icmpv6")
    if not sonic and icmp_type in _VYOS_TYPES:
        _check(icmp_code is None)
        icmp_type = str(_VYOS_TYPES[icmp_type])
    _check(icmp_type is None or icmp_type.isdecimal())
    _check(icmp_code is None or icmp_code.isdecimal())
    result = {
        "position": index,
        "sequence": sequence,
        "protocol": protocol or _BASE[family],
        "action": _ACTION[rule["action"]],
    }
    if icmp_type is not None:
        result["icmp-type-number"] = int(icmp_type)
    if icmp_code is not None:
        result["icmp-code"] = int(icmp_code)
    for side in _DIRECTIONS:
        address = matches.pop(side + "-prefix", _ANY[family])
        result[side] = {"any": True} if address == _ANY[family] else {"prefix": address}
        port = side + "-port"
        if port in matches:
            result[port] = {"operator": "eq", "first": int(matches.pop(port))}
        elif port + "-range" in matches:
            low, high = map(int, matches.pop(port + "-range").split("-"))
            result[port] = {"operator": "range", "first": low, "last": high}
    _check(not matches)
    return result


def unpack(filters, platform):
    """Read only built-in L3 filters with a reversible native identity."""
    data = validate_filters(filters)
    _check(set(data) == {"access-list"})
    groups, links = [], {}
    for table in data["access-list"]:
        _check(table["native-platform"] == platform)
        _check(not table.keys() & {"default-action", "description", "sonic-type"})
        family, name = table["family"], table["name"]
        if platform == "sonic":
            ports = table["ports"]
            _check(ports and len(ports) == len(set(ports)))
            for port in ports:
                links.setdefault(port, []).append(
                    {
                        "name": name,
                        "family": family,
                        "platform": platform,
                        "direction": _STAGE[table["stage"]],
                    }
                )
        groups.append(
            {
                "family": family,
                "name": name,
                "type": "extended",
                "platform": platform,
                "access-entry": [_entry(table, rule, i) for i, rule in enumerate(table["rule"], 1)],
            }
        )
    return groups, links


def _selectors(entry, family, sonic):
    matches = []
    for side in _DIRECTIONS:
        if "prefix" in entry[side]:
            matches.append({"kind": side + "-prefix", "value": entry[side]["prefix"]})
        else:
            _check(entry[side] == {"any": True})
    proto = entry["protocol"]
    if proto in {"tcp", "udp", "icmpv6"}:
        if sonic and family == "ipv6":
            matches.append(
                {"kind": "next-header", "value": {"tcp": "6", "udp": "17", "icmpv6": "58"}[proto]}
            )
        else:
            matches.append({"kind": "protocol", "value": proto})
    elif not matches:
        # Neither native profile accepts an empty selector list. Use a
        # family-specific /0 on SONiC and the explicit VyOS protocol wildcard.
        matches.append(
            {"kind": "source-prefix", "value": _ANY[family]}
            if sonic
            else {"kind": "protocol", "value": "all"}
        )
    for side in _DIRECTIONS:
        key = side + "-port"
        if key in entry:
            port = entry[key]
            value = str(port["first"])
            if port["operator"] == "range":
                key += "-range"
                value += "-" + str(port["last"])
            matches.append({"kind": key, "value": value})
    if "icmp-type-number" in entry:
        value = entry["icmp-type-number"]
        _check(
            family == "ipv6"
            and proto == "icmpv6"
            and isinstance(value, int)
            and not isinstance(value, bool)
            and 0 <= value <= 255
        )
        matches.append({"kind": "icmpv6-type", "value": str(value)})
    if "icmp-code" in entry:
        value = entry["icmp-code"]
        _check(
            family == "ipv6"
            and proto == "icmpv6"
            and isinstance(value, int)
            and not isinstance(value, bool)
            and 0 <= value <= 255
        )
        matches.append({"kind": "icmpv6-code", "value": str(value)})
    return matches


def pack(groups, links, platform):
    """Convert validated groups, without inventing a firewall hook or ACL stage."""
    sonic = platform == "sonic"
    _check(sonic or not links)
    tables = []
    for group in groups:
        name, family = group["name"], group["family"]
        rules = []
        table = {
            "name": name,
            "native-platform": platform,
            "family": family,
            "style": "ipv6" if family == "ipv6" else "extended",
            "rule": rules,
        }
        if sonic:
            attachments = [
                (port, row["direction"])
                for port, rows in links.items()
                for row in rows
                if (row["family"], row["name"]) == (family, name)
            ]
            directions = {direction for _, direction in attachments}
            _check(len(directions) == 1)
            table.update(
                stage="INGRESS" if directions == {"in"} else "EGRESS",
                ports=[port for port, _ in attachments],
            )
        for entry in group["access-entry"]:
            seq = entry["sequence"]
            rule = {
                "sequence": seq,
                "action": "accept" if entry["action"] == "permit" else "drop",
                "match": _selectors(entry, family, sonic),
            }
            if sonic:
                rule.update(
                    {
                        "sequence": len(rules) + 1,
                        "priority": len(group["access-entry"]) - len(rules),
                        "native-key": f"{name}|RULE_{seq}",
                    }
                )
            rules.append(rule)
        tables.append(table)
    return validate_filters({"access-list": tables})
