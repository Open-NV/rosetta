"""Model named and group-private TACACS+ endpoints on the two IOS XE profiles."""

from __future__ import annotations

import re
from ipaddress import ip_address

from .model import ConfigError

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
LIMITS = {"port": 65535, "timeout": 1000}
PROFILES = ("iosxe", "iosxe_sdwan")


def require(condition):
    if not condition:
        raise ConfigError("Invalid or unsupported IOS XE TACACS+ configuration")


def name(value):
    require(isinstance(value, str) and NAME.fullmatch(value))
    return value


def address(value, version=None):
    require(isinstance(value, str) and "%" not in value)
    try:
        addr = ip_address(value)
    except ValueError:
        raise ConfigError("Invalid TACACS+ IP address") from None
    require(version is None or addr.version == version)
    return str(addr)


def option(row, field, raw):
    require(field in LIMITS and field not in row and re.fullmatch("[1-9][0-9]{0,4}", raw))
    require(int(raw) <= LIMITS[field])
    row[field] = int(raw)


def parse(platform, text):
    require(platform in PROFILES)
    managed = platform == "iosxe_sdwan"
    servers, groups = {}, {}
    context = None
    for raw in text.splitlines():
        words = raw.split()
        if not words:
            continue
        if raw[:1].isspace():
            require(context)
            kind, ident = context
            if kind == "group":
                group = groups[ident]
                if managed:
                    require(words[0] == "server-private" and len(words) in {2, 4, 6})
                    host = {"address": address(words[1])}
                    for i in range(2, len(words), 2):
                        option(host, words[i], words[i + 1])
                    group.setdefault("private-server", []).append(host)
                else:
                    require(len(words) == 3 and words[:2] == ["server", "name"])
                    require(words[2] in servers and "address" in servers[words[2]])
                    group.setdefault("server-name", []).append(words[2])
                continue
            server = servers[ident]
        elif words[:3] == ["aaa", "group", "server"]:
            require(len(words) == 5 and words[3] == "tacacs+")
            ident = name(words[4])
            require(ident not in groups)
            groups[ident] = {"name": ident}
            context = ("group", ident)
            continue
        else:
            require(len(words) >= 3 and words[:2] == ["tacacs", "server"])
            ident = name(words[2])
            words = words[3:]
            if not words:
                require(ident not in servers)
                context = ("host", ident)
                servers[ident] = {"name": ident, "syntax": "stanza"}
                continue
            require(managed)
            server = servers.setdefault(ident, {"name": ident, "syntax": "inline"})
            require(server["syntax"] == "inline")
            context = None
        if words[0] == "address":
            require(len(words) == 3 and words[1] in ("ipv4", "ipv6") and "address" not in server)
            require(not managed or words[1] == "ipv4")
            server["address"] = address(words[2], int(words[1][-1]))
        elif words == ["single-connection"]:
            require(not managed and "single-connection" not in server)
            server["single-connection"] = True
        else:
            require(len(words) == 2)
            option(server, *words)
    result = {"profile": platform}
    if servers:
        result["named-server"] = list(servers.values())
    if groups:
        result["server-group"] = list(groups.values())
    render(result)
    return result


def options(row):
    for field, limit in LIMITS.items():
        if field in row:
            value = row[field]
            require(type(value) is int and 1 <= value <= limit)
            yield f"{field} {value}"


def records(value):
    require(isinstance(value, list) and value and all(isinstance(r, dict) for r in value))
    return value


def render(data):
    require(isinstance(data, dict) and data.get("profile") in PROFILES)
    require(data.keys() <= {"profile", "named-server", "server-group"} and len(data) > 1)
    managed = data["profile"] == "iosxe_sdwan"
    lines = []
    servers, groups = set(), set()
    if "named-server" in data:
        for row in records(data["named-server"]):
            require(
                row.keys() <= {"name", "syntax", "address", "port", "timeout", "single-connection"}
            )
            ident = name(row.get("name"))
            require(ident not in servers)
            servers.add(ident)
            addr = address(row.get("address"), 4 if managed else None)
            require(addr == row["address"])
            header = f"tacacs server {ident}"
            attrs = [f"address ipv{ip_address(addr).version} {addr}", *options(row)]
            if "single-connection" in row:
                require(not managed and row["single-connection"] is True)
                attrs.append("single-connection")
            if row.get("syntax") == "inline":
                require(managed)
                lines.extend(f"{header} {child}" for child in attrs)
            else:
                require(row.get("syntax") == "stanza")
                lines.extend([header, *(" " + child for child in attrs), "!"])
    if "server-group" in data:
        for group in records(data["server-group"]):
            member_type = "private-server" if managed else "server-name"
            require(group.keys() == {"name", member_type})
            ident = name(group["name"])
            require(ident not in groups)
            groups.add(ident)
            lines.append(f"aaa group server tacacs+ {ident}")
            seen = set()
            if managed:
                for row in records(group["private-server"]):
                    require(row.keys() <= {"address", "port", "timeout"})
                    addr = address(row.get("address"))
                    require(addr == row["address"] and addr not in seen)
                    seen.add(addr)
                    lines.append(" server-private " + " ".join([addr, *options(row)]))
            else:
                members = group["server-name"]
                require(isinstance(members, list) and members)
                for member in members:
                    require(name(member) in servers and member not in seen)
                    seen.add(member)
                    lines.append(f" server name {member}")
            lines.append("!")
    return "\n".join(lines) + "\n"
