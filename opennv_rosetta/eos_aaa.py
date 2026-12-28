"""Strict, non-secret projection for documented EOS AAA server endpoints.

This module deliberately handles only endpoint declarations and ordered server
groups. It does not parse or render AAA authentication, authorization, or
accounting policies.
"""

from __future__ import annotations

import re
import shlex
from ipaddress import ip_address

from .model import ConfigError

_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")


def _fail(message="Unsupported or invalid EOS AAA endpoint configuration"):
    raise ConfigError(message)


def _address(value):
    if not isinstance(value, str) or not value or value != value.strip() or "%" in value:
        _fail("Invalid EOS AAA server address")
    try:
        return str(ip_address(value))
    except ValueError:
        if re.fullmatch(r"[0-9.]+", value):
            _fail("Invalid EOS AAA server address")
        labels = value.rstrip(".").split(".")
        if (
            not value
            or len(value) > 253
            or any(
                not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
                for label in labels
            )
        ):
            _fail("Invalid EOS AAA server address")
        return value.rstrip(".").lower()


def _number(value, low, high, field):
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        _fail(f"Invalid EOS AAA {field}")
    raw = str(value)
    if not re.fullmatch(r"(?:0|[1-9][0-9]{0,4})", raw):
        _fail(f"Invalid EOS AAA {field}")
    number = int(raw)
    if not low <= number <= high:
        _fail(f"Invalid EOS AAA {field}")
    return number


def _vrf(value):
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        _fail("Invalid EOS AAA VRF")
    return value


def _options(tokens, allowed, field_ranges):
    result = {}
    i = 0
    while i < len(tokens):
        key = tokens[i]
        if key not in allowed or key in result:
            _fail()
        if key == "single-connection":
            result[key] = True
            i += 1
            continue
        if i + 1 >= len(tokens):
            _fail()
        value = tokens[i + 1]
        if key == "vrf":
            result[key] = _vrf(value)
        else:
            result[key] = _number(value, *field_ranges[key], key)
        i += 2
    return result


def _protocol(value):
    if not isinstance(value, str) or value not in {"radius", "tacacs-plus"}:
        _fail("Invalid EOS AAA protocol")
    return value


def _host_key(host):
    protocol = host["protocol"]
    return (
        protocol,
        host["address"],
        host.get("vrf"),
        host.get("port", 49) if protocol == "tacacs-plus" else host.get("auth-port", 1812),
        None if protocol == "tacacs-plus" else host.get("accounting-port", 1813),
    )


def _member_key(protocol, member):
    return (
        protocol,
        member["address"],
        member.get("vrf"),
        member.get("port", 49) if protocol == "tacacs-plus" else member.get("auth-port", 1812),
        None if protocol == "tacacs-plus" else member.get("accounting-port", 1813),
    )


def _validate(data):
    if not isinstance(data, dict) or set(data) - {"eos-host", "eos-group"}:
        _fail("Expected EOS host/group data")
    hosts = data.get("eos-host", [])
    groups = data.get("eos-group", [])
    if not isinstance(hosts, list) or not isinstance(groups, list):
        _fail("Invalid EOS AAA collection")
    host_fields = {
        "position",
        "protocol",
        "address",
        "port",
        "auth-port",
        "accounting-port",
        "vrf",
        "single-connection",
        "timeout",
    }
    group_fields = {"name", "protocol", "eos-member"}
    member_fields = {"position", "address", "port", "auth-port", "accounting-port", "vrf"}
    normalized_hosts = []
    host_positions = set()
    host_keys = set()
    for row in hosts:
        if (
            not isinstance(row, dict)
            or set(row) - host_fields
            or not {"position", "protocol", "address"} <= set(row)
        ):
            _fail("Invalid EOS AAA host")
        protocol = _protocol(row["protocol"])
        position = _number(row["position"], 1, 100000, "position")
        address = _address(row["address"])
        if (
            type(row["position"]) is not int
            or position != len(normalized_hosts) + 1
            or position in host_positions
        ):
            _fail("Duplicate EOS AAA host position")
        host_positions.add(position)
        host = {"position": position, "protocol": protocol, "address": address}
        if protocol == "radius" and "port" in row:
            _fail("RADIUS endpoints use auth-port/accounting-port")
        if protocol == "tacacs-plus" and ({"auth-port", "accounting-port"} & row.keys()):
            _fail("TACACS+ endpoints use port")
        for key in ("port", "auth-port", "accounting-port"):
            if key in row:
                host[key] = _number(row[key], 0 if key != "port" else 1, 65535, key)
        if "vrf" in row:
            host["vrf"] = _vrf(row["vrf"])
        if "timeout" in row:
            host["timeout"] = _number(row["timeout"], 1, 1000, "timeout")
        if "single-connection" in row:
            if protocol != "tacacs-plus" or row["single-connection"] is not True:
                _fail("Invalid EOS single-connection flag")
            host["single-connection"] = row["single-connection"]
        key = _host_key(host)
        if host != row:
            _fail("Noncanonical EOS endpoint")
        if key in host_keys:
            _fail("Duplicate EOS AAA host endpoint")
        host_keys.add(key)
        normalized_hosts.append(host)
    if host_positions and host_positions != set(range(1, len(hosts) + 1)):
        _fail("EOS AAA host positions must be contiguous")

    group_ids = set()
    normalized_groups = []
    for group in groups:
        if not isinstance(group, dict) or set(group) != group_fields:
            _fail("Invalid EOS AAA group")
        protocol = _protocol(group["protocol"])
        name = group["name"]
        members = group["eos-member"]
        if (
            not isinstance(name, str)
            or not _NAME.fullmatch(name)
            or not isinstance(members, list)
            or not members
        ):
            _fail("Invalid EOS AAA group name or members")
        group_id = name
        if group_id in group_ids:
            _fail("Duplicate EOS AAA group")
        group_ids.add(group_id)
        seen_member_positions = set()
        seen_members = set()
        normalized_members = []
        for row in members:
            if (
                not isinstance(row, dict)
                or set(row) - member_fields
                or not {"position", "address"} <= set(row)
            ):
                _fail("Invalid EOS AAA group member")
            position = _number(row["position"], 1, 100000, "member position")
            address = _address(row["address"])
            if (
                type(row["position"]) is not int
                or position != len(normalized_members) + 1
                or position in seen_member_positions
            ):
                _fail("Duplicate EOS AAA member position")
            seen_member_positions.add(position)
            member = {"position": position, "address": address}
            if protocol == "radius" and "port" in row:
                _fail("RADIUS members use auth-port/accounting-port")
            if protocol == "tacacs-plus" and ({"auth-port", "accounting-port"} & row.keys()):
                _fail("TACACS+ members use port")
            for key in ("port", "auth-port", "accounting-port"):
                if key in row:
                    member[key] = _number(row[key], 1, 65535, key)
            if "vrf" in row:
                member["vrf"] = _vrf(row["vrf"])
            identity = _member_key(protocol, member)
            if member != row:
                _fail("Noncanonical EOS member")
            if identity in seen_members:
                _fail("Duplicate EOS AAA group member")
            seen_members.add(identity)
            if identity not in host_keys:
                _fail("EOS AAA group references an undefined endpoint")
            normalized_members.append(member)
        if seen_member_positions != set(range(1, len(members) + 1)):
            _fail("EOS AAA member positions must be contiguous")
        normalized_groups.append(
            {"name": name, "protocol": protocol, "eos-member": normalized_members}
        )
    return normalized_hosts, normalized_groups


def parse(text):
    """Parse only EOS global host declarations and ordered server groups."""
    if not isinstance(text, str):
        _fail("Expected EOS native configuration text")
    hosts = []
    groups = []
    active = None
    seen_host_keys = set()
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line == "!":
            if line == "!":
                active = None
            continue
        try:
            words = shlex.split(line, comments=False, posix=True)
        except ValueError:
            _fail()
        if words[:2] in (["radius-server", "host"], ["tacacs-server", "host"]):
            if raw[0].isspace():
                _fail("EOS hosts require global scope")
            if len(words) < 3:
                _fail()
            protocol = "radius" if words[0] == "radius-server" else "tacacs-plus"
            address = _address(words[2])
            if protocol == "radius":
                allowed = {"vrf", "auth-port", "acct-port", "timeout"}
                ranges = {"auth-port": (0, 65535), "acct-port": (0, 65535), "timeout": (1, 1000)}
            else:
                allowed = {"single-connection", "vrf", "port", "timeout"}
                ranges = {"port": (1, 65535), "timeout": (1, 1000)}
            options = _options(words[3:], allowed, ranges)
            if "acct-port" in options:
                options["accounting-port"] = options.pop("acct-port")
            host = {"position": len(hosts) + 1, "protocol": protocol, "address": address, **options}
            if _host_key(host) in seen_host_keys:
                _fail("Duplicate EOS AAA host endpoint")
            seen_host_keys.add(_host_key(host))
            hosts.append(host)
            active = None
        elif words[:3] == ["aaa", "group", "server"]:
            if (
                raw[0].isspace()
                or len(words) != 5
                or words[3] not in {"radius", "tacacs+"}
                or not _NAME.fullmatch(words[4])
            ):
                _fail()
            protocol = "radius" if words[3] == "radius" else "tacacs-plus"
            active = {"name": words[4], "protocol": protocol, "eos-member": []}
            groups.append(active)
        elif raw[0].isspace() and words and words[0] == "server" and active is not None:
            if len(words) < 2:
                _fail()
            address = _address(words[1])
            if active["protocol"] == "radius":
                allowed = {"vrf", "auth-port", "acct-port"}
                ranges = {"auth-port": (1, 65535), "acct-port": (1, 65535)}
            else:
                allowed = {"vrf", "port"}
                ranges = {"port": (1, 65535)}
            options = _options(words[2:], allowed, ranges)
            if "acct-port" in options:
                options["accounting-port"] = options.pop("acct-port")
            if (
                _member_key(active["protocol"], {"address": address, **options})
                not in seen_host_keys
            ):
                _fail("EOS AAA endpoint must precede group membership")
            active["eos-member"].append(
                {"position": len(active["eos-member"]) + 1, "address": address, **options}
            )
        else:
            _fail()
    result = {}
    if hosts:
        result["eos-host"] = hosts
    if groups:
        result["eos-group"] = groups
    validated_hosts, validated_groups = _validate(result)
    canonical = {}
    if validated_hosts:
        canonical["eos-host"] = validated_hosts
    if validated_groups:
        canonical["eos-group"] = validated_groups
    return canonical


def render(data):
    """Render validated EOS endpoint data without policy or secret commands."""
    hosts, groups = _validate(data)
    lines = []
    for host in hosts:
        protocol = host["protocol"]
        line = ("radius-server host " if protocol == "radius" else "tacacs-server host ") + host[
            "address"
        ]
        if host.get("single-connection"):
            line += " single-connection"
        if host.get("vrf"):
            line += " vrf " + host["vrf"]
        if protocol == "radius":
            if "auth-port" in host:
                line += " auth-port " + str(host["auth-port"])
            if "accounting-port" in host:
                line += " acct-port " + str(host["accounting-port"])
        else:
            if "port" in host:
                line += " port " + str(host["port"])
        if "timeout" in host:
            line += " timeout " + str(host["timeout"])
        lines.append(line)
    for group in groups:
        protocol = "tacacs+" if group["protocol"] == "tacacs-plus" else "radius"
        lines.append(f"aaa group server {protocol} {group['name']}")
        for member in group["eos-member"]:
            line = "   server " + member["address"]
            if member.get("vrf"):
                line += " vrf " + member["vrf"]
            if group["protocol"] == "radius":
                if "auth-port" in member:
                    line += " auth-port " + str(member["auth-port"])
                if "accounting-port" in member:
                    line += " acct-port " + str(member["accounting-port"])
            elif "port" in member:
                line += " port " + str(member["port"])
            lines.append(line)
    return "\n".join(lines) + ("\n" if lines else "")
