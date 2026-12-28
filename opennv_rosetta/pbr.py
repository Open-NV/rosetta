"""Policy-based routing using Cisco route maps and IP access lists."""

from __future__ import annotations

import re
from ipaddress import ip_address

from .model import ConfigError, ip

FAMILY = {"ip": "ipv4", "ipv6": "ipv6"}
SYNTAX = {"ipv4": "ip", "ipv6": "ipv6"}
PROFILES = {"ios", "iosxe", "iosxe_sdwan", "nxos"}


def require(condition):
    if not condition:
        raise ConfigError("Unsupported or conflicting Cisco forwarding policy")


def check_profile(profile, family):
    require(profile in PROFILES and (family == "ipv4" or (family == "ipv6" and profile == "nxos")))


def consume_statement(profile, row, line):
    if profile not in PROFILES:
        return False
    acl = re.fullmatch(r"match (ip|ipv6) address (\S+)", line)
    hop = re.fullmatch(
        r"set (ip|ipv6) next-hop (?:verify-availability (\S+) ([1-9][0-9]{0,4}) track ([1-9][0-9]{0,3})|(\S+))",
        line,
    )
    token = acl or hop
    if not token:
        return False
    family = FAMILY[token[1]]
    check_profile(profile, family)
    clause = row.setdefault("pbr", {"profile": profile, "family": family})
    require(clause["family"] == family)
    if acl:
        require("access-list" not in clause)
        clause["access-list"] = acl[2]
    else:
        address = ip(hop[2] or hop[5], family=4 if family == "ipv4" else 6)
        item = {"address": address}
        if hop[3]:
            item.update({"preference": int(hop[3]), "track": int(hop[4])})
        clause.setdefault("pbr-hop", []).append(item)
    return True


def consume_interface(profile, config, line):
    if profile not in PROFILES or not (
        match := re.fullmatch(r"(ip|ipv6) policy route-map (\S+)", line)
    ):
        return False
    family = FAMILY[match[1]]
    check_profile(profile, family)
    config.setdefault("pbr-attachment", []).append(
        {"profile": profile, "family": family, "route-map": match[2]}
    )
    return True


def validate_map(item):
    statements = item["statement"]
    scoped = [s for s in statements if "pbr" in s]
    if not scoped:
        return
    require(len(scoped) == len(statements))
    profile = scoped[0]["pbr"]["profile"]
    family = scoped[0]["pbr"]["family"]
    check_profile(profile, family)
    for row in scoped:
        require(set(row) == {"action", "sequence", "pbr"})
        clause = row["pbr"]
        require((clause["profile"], clause["family"]) == (profile, family))
        hops = clause.get("pbr-hop", [])
        require(bool(hops) == (row["action"] == "permit"))
        previous = 0
        for hop in hops:
            addr = ip_address(ip(hop["address"], family=4 if family == "ipv4" else 6))
            require(
                str(addr) == hop["address"]
                and not (
                    addr.is_unspecified
                    or addr.is_loopback
                    or addr.is_multicast
                    or addr.is_link_local
                    or addr.is_reserved
                )
            )
            if "track" in hop or "preference" in hop:
                require(
                    profile == "iosxe"
                    and "track" in hop
                    and "preference" in hop
                    and hop["preference"] > previous
                )
                previous = hop["preference"]
            else:
                require(len(hops) == 1)


def validate_bindings(device):
    definitions = {r["name"]: r for r in device.get("routing-policy", {}).get("route-map", [])}
    for interface in device.get("interfaces", {}).get("interface", []):
        cfg = interface["config"]
        for binding in cfg.get("pbr-attachment", []):
            profile, family = binding["profile"], binding["family"]
            check_profile(profile, family)
            require("mode" not in cfg and cfg.get("routed") is not False)
            name = interface["name"]
            if profile == "nxos":
                require(
                    re.fullmatch(
                        r"(?:Ethernet[0-9]+(?:/[0-9]+){1,2}|Vlan[1-9][0-9]{0,3}|port-channel[1-9][0-9]{0,3})",
                        name,
                    )
                )
                require(not name.startswith("Vlan") or int(name[4:]) <= 4094)
            else:
                require(
                    re.fullmatch(
                        r"(?:[A-Za-z]*Ethernet|[A-Za-z]*GigE|Port-channel|Vlan)[0-9]+(?:/[0-9]+){0,3}(?:\.[0-9]+)?",
                        name,
                    )
                )
            if item := definitions.get(binding["route-map"]):
                clause = item["statement"][0].get("pbr", {})
                require(clause.get("profile") == profile and clause.get("family") == family)


def statement_lines(profile, clause):
    require(profile == clause["profile"])
    family = SYNTAX[clause["family"]]
    lines = [f" match {family} address {clause['access-list']}"]
    for item in clause.get("pbr-hop", []):
        command = f" set {family} next-hop "
        if "track" in item:
            command += (
                f"verify-availability {item['address']} {item['preference']} track {item['track']}"
            )
        else:
            command += item["address"]
        lines.append(command)
    return lines


def interface_lines(profile, cfg):
    for item in cfg.get("pbr-attachment", []):
        require(item["profile"] == profile)
        yield f" {SYNTAX[item['family']]} policy route-map {item['route-map']}"
