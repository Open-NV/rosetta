"""IOS XR RADIUS endpoints, distinct global references and private definitions."""

from __future__ import annotations

import re

from .model import ConfigError

FIELDS = {"auth-port": 65535, "accounting-port": 65535, "timeout": 1000, "retransmit": 100}
PORTS = {"auth-port", "accounting-port"}
NATIVE = {
    "auth-port": "auth-port",
    "acct-port": "accounting-port",
    "timeout": "timeout",
    "retransmit": "retransmit",
}


def require(ok):
    if not ok:
        raise ConfigError("Invalid or unresolved IOS XR RADIUS configuration")


def identifier(value):
    require(isinstance(value, str) and re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}", value))
    return value


def identity(row):
    # XR implicit ports differ from the EOS defaults. Keep omissions in
    # the model and use effective values solely for duplicate/reference checks.
    return row["address"], row.get("auth-port", 1645), row.get("accounting-port", 1646)


def endpoint(tokens, position):
    from .aaa_servers import _address, _integer

    require(len(tokens) % 2 == 1)
    row = {"position": position, "address": _address(tokens[0])}
    for i in range(1, len(tokens), 2):
        key = NATIVE.get(tokens[i])
        require(key and key not in row)
        row[key] = _integer(tokens[i + 1], 0 if key in PORTS else 1, FIELDS[key], key)
    return row


def parse(text):
    hosts, groups, declared = [], [], set()
    active = None
    for raw in text.splitlines():
        words = raw.split()
        if not words:
            continue
        if raw[:1].isspace():
            require(active is not None)
            if words[0] == "vrf":
                require(len(words) == 2 and "vrf" not in active)
                active["vrf"] = identifier(words[1])
                continue
            require(words[0] in {"server", "server-private"})
            members = active["radius-member"]
            row = endpoint(words[1:], len(members) + 1)
            row["scope"] = "global" if words[0] == "server" else "private"
            if row["scope"] == "global":
                require(identity(row) in declared)
            members.append(row)
        elif words[:2] == ["radius-server", "host"]:
            active = None
            row = endpoint(words[2:], len(hosts) + 1)
            declared.add(identity(row))
            hosts.append(row)
        else:
            require(words[:4] == ["aaa", "group", "server", "radius"] and len(words) == 5)
            active = {"name": identifier(words[4]), "radius-member": []}
            groups.append(active)
    data = {}
    if hosts:
        data["radius-host"] = hosts
    if groups:
        data["radius-group"] = groups
    render(data)
    return data


def rows(value):
    require(isinstance(value, list) and value and all(isinstance(row, dict) for row in value))
    return value


def line(row, position, role):
    from .aaa_servers import _address

    required = {"address", "position"} | ({"scope"} if role != "host" else set())
    allowed = PORTS if role == "global" else FIELDS.keys()
    require(required <= row.keys() <= required | allowed)
    require(type(row["position"]) is int and row["position"] == position)
    require(_address(row["address"]) == row["address"])
    fields = [row["address"]]
    for native, key in NATIVE.items():
        if key in row:
            n = row[key]
            require(type(n) is int and (0 if key in PORTS else 1) <= n <= FIELDS[key])
            fields.append(f"{native} {n}")
    require(identity(row)[1:] != (0, 0))
    return " ".join(fields)


def render(data):
    require(isinstance(data, dict) and data and data.keys() <= {"radius-host", "radius-group"})
    result, hosts, groups = [], set(), set()
    if "radius-host" in data:
        for pos, row in enumerate(rows(data["radius-host"]), 1):
            result.append("radius-server host " + line(row, pos, "host"))
            key = identity(row)
            require(key not in hosts)
            hosts.add(key)
    if "radius-group" in data:
        for group in rows(data["radius-group"]):
            require({"name", "radius-member"} <= group.keys() <= {"name", "radius-member", "vrf"})
            name = identifier(group["name"])
            require(name not in groups)
            groups.add(name)
            result.append("aaa group server radius " + name)
            members = set()
            for pos, row in enumerate(rows(group["radius-member"]), 1):
                scope = row.get("scope")
                require(scope in ("global", "private"))
                value = line(row, pos, scope)
                key = identity(row)
                require((scope, key) not in members)
                members.add((scope, key))
                if scope == "global":
                    require(key in hosts)
                    result.append(" server " + value)
                else:
                    result.append(" server-private " + value)
            if "vrf" in group:
                result.append(" vrf " + identifier(group["vrf"]))
            result.append("!")
    return "\n".join(result) + "\n"
