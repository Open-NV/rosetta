"""Autonomous IOS XE gNxI listeners and configured YANG Push subscriptions."""

from __future__ import annotations

import re

from .dns import _hostname
from .telemetry_values import _addr, _fail, _name, _new, _path, _put, _uint

# Each gNxI switch is independent. Omission does not assert a default state.
_FLAGS = {
    "gnxi": "process-enabled",
    "gnxi server": "server-enabled",
    "gnxi secure-server": "secure-server-enabled",
    "gnxi secure-client-auth": "secure-client-auth",
}
_SECTIONS = {
    "telemetry receiver protocol": "protocol-receiver",
    "telemetry protocol grpc profile": "grpc-profile",
}


def consume(config, line, parents):
    if not parents:
        cmd = line.removeprefix("no ")
        if cmd in _FLAGS:
            if cmd != line and cmd not in {"gnxi server", "gnxi secure-server"}:
                _fail()
            _put(config.setdefault("gnmi", {}), _FLAGS[cmd], cmd == line)
            return True
        if match := re.fullmatch(r"gnxi (port|secure-port|secure-trustpoint) (\S+)", line):
            value = (
                _name(match[2]) if match[1] == "secure-trustpoint" else _uint(match[2], 1, 65535)
            )
            _put(config.setdefault("gnmi", {}), match[1], value)
            return True
        for prefix, group in _SECTIONS.items():
            if line.startswith(prefix + " "):
                _new(config.setdefault(group, []), "name", _name(line[len(prefix) + 1 :]))
                return True
        if match := re.fullmatch(r"telemetry ietf subscription ([0-9]+)", line):
            _new(config.setdefault("subscription", []), "id", _uint(match[1], 1, 4_294_967_295))
            return True
        return False

    prefix, _, key = parents[0].rpartition(" ")
    if prefix not in _SECTIONS and prefix != "telemetry ietf subscription":
        if parents[0].startswith("gnxi"):
            _fail()
        return False
    if len(parents) != 1:
        _fail()
    if prefix in _SECTIONS:
        group = _SECTIONS[prefix]
        rows = config.get(group, [])
        if not rows or rows[-1]["name"] != key:
            _fail()
        row = rows[-1]
        if group == "grpc-profile":
            if not (match := re.fullmatch(r"(ca-trustpoint|id-trustpoint) (\S+)", line)):
                _fail()
            _put(row, match[1], _name(match[2]))
        elif match := re.fullmatch(r"host (ip|name) (\S+) ([0-9]+)", line):
            _put(row, "address" if match[1] == "ip" else "hostname", match[2])
            _put(row, "port", _uint(match[3], 1, 65535))
        elif line == "protocol grpc-tcp":
            _put(row, "protocol", "grpc-tcp")
        elif match := re.fullmatch(r"protocol grpc-tls profile (\S+)", line):
            _put(row, "protocol", "grpc-tls")
            _put(row, "grpc-profile", _name(match[1]))
        else:
            _fail()
        return True

    rows = config.get("subscription", [])
    if not rows or str(rows[-1]["id"]) != key:
        _fail()
    row = rows[-1]
    for pattern, field in (
        (r"encoding (encode-kvgpb|encode-tdl)", "encoding"),
        (r"filter xpath (.+)", "filter"),
        (r"source-address ([0-9.]+)", "source-address"),
        (r"source-vrf (\S+)", "source-vrf"),
        (r"stream (yang-push)", "stream"),
        (r"receiver-type (protocol)", "receiver-type"),
        (r"receiver name (\S+)", "receiver-name"),
    ):
        if match := re.fullmatch(pattern, line):
            _put(row, field, match[1])
            return True
    if match := re.fullmatch(r"update-policy periodic ([0-9]+)", line):
        _put(row, "period-centiseconds", _uint(match[1], 100, 4_294_967_295))
    elif line == "update-policy on-change":
        _put(row, "on-change", True)
    elif match := re.fullmatch(r"receiver ip address ([0-9.]+) ([0-9]+) protocol grpc-tcp", line):
        _put(
            row,
            "receiver",
            {"address": _addr(match[1]), "port": _uint(match[2], 1, 65535), "protocol": "grpc-tcp"},
        )
    else:
        _fail()
    return True


def _port(port):
    if type(port) is not int or not 1 <= port <= 65535:
        _fail()


def _endpoint(row, named):
    if not isinstance(row, dict):
        _fail()
    expected = {"port", "protocol"}
    if named:
        expected.add("name")
    if named and "hostname" in row:
        expected.add("hostname")
        _hostname(row["hostname"])
    else:
        expected.add("address")
        _addr(row.get("address"))
    if named and row.get("protocol") == "grpc-tls":
        expected.add("grpc-profile")
        _name(row.get("grpc-profile"))
    elif row.get("protocol") != "grpc-tcp":
        _fail()
    if set(row) != expected:
        _fail()
    _port(row["port"])


def validate(data):
    if "gnmi" in data:
        agent = data["gnmi"]
        if not isinstance(agent, dict) or not agent:
            _fail()
        for key, val in agent.items():
            if key in {"port", "secure-port"}:
                _port(val)
            elif key == "secure-trustpoint":
                _name(val)
            elif key in {"server-enabled", "secure-server-enabled"}:
                if type(val) is not bool:
                    _fail()
            elif key not in {"process-enabled", "secure-client-auth"} or val is not True:
                _fail()
    for group in (*_SECTIONS.values(), "subscription"):
        if group not in data:
            continue
        if not isinstance(data[group], list) or not data[group]:
            _fail()
        seen = set()
        for row in data[group]:
            if not isinstance(row, dict):
                _fail()
            if group == "subscription":
                key = row.get("id")
                if type(key) is not int or not 1 <= key <= 4_294_967_295:
                    _fail()
                _subscription(row)
            else:
                key = _name(row.get("name"))
                if group == "protocol-receiver":
                    _endpoint(row, True)
                else:
                    if (
                        set(row) - {"name", "ca-trustpoint", "id-trustpoint"}
                        or "ca-trustpoint" not in row
                    ):
                        _fail()
                    for field in ("ca-trustpoint", "id-trustpoint"):
                        if field in row:
                            _name(row[field])
            if key in seen:
                _fail()
            seen.add(key)


def _subscription(row):
    fields = {"id", "encoding", "filter", "stream"}
    if (
        row.get("encoding") not in ("encode-kvgpb", "encode-tdl")
        or row.get("stream") != "yang-push"
    ):
        _fail()
    _path(row.get("filter"))
    for name, check in (("source-vrf", _name), ("source-address", _addr)):
        if name in row:
            fields.add(name)
            check(row[name])
    if "on-change" in row:
        if row["on-change"] is not True:
            _fail()
        fields.add("on-change")
    else:
        period = row.get("period-centiseconds")
        if type(period) is not int or not 100 <= period <= 4_294_967_295:
            _fail()
        fields.add("period-centiseconds")
    if "receiver" in row:
        _endpoint(row["receiver"], False)
        fields.add("receiver")
    else:
        if row.get("receiver-type") != "protocol":
            _fail()
        _name(row.get("receiver-name"))
        fields.update(("receiver-type", "receiver-name"))
    if fields != row.keys():
        _fail()


def lines(data):
    agent = data.get("gnmi", {})
    if agent.get("process-enabled"):
        yield "gnxi"
    for cmd, key in (
        ("gnxi server", "server-enabled"),
        ("gnxi secure-server", "secure-server-enabled"),
    ):
        secure = key == "secure-server-enabled"
        if secure and "secure-trustpoint" in agent:
            yield "gnxi secure-trustpoint " + agent["secure-trustpoint"]
        if key in agent:
            yield ("" if agent[key] else "no ") + cmd
        if secure and agent.get("secure-client-auth"):
            yield "gnxi secure-client-auth"
        port = "secure-port" if secure else "port"
        if port in agent:
            yield f"gnxi {port} {agent[port]}"
    for profile in data.get("grpc-profile", []):
        yield "telemetry protocol grpc profile " + profile["name"]
        for field in ("ca-trustpoint", "id-trustpoint"):
            if field in profile:
                yield f" {field} {profile[field]}"
    for endpoint in data.get("protocol-receiver", []):
        yield "telemetry receiver protocol " + endpoint["name"]
        if "address" in endpoint:
            yield f" host ip {endpoint['address']} {endpoint['port']}"
        else:
            yield f" host name {endpoint['hostname']} {endpoint['port']}"
        extra = " profile " + endpoint["grpc-profile"] if "grpc-profile" in endpoint else ""
        yield " protocol " + endpoint["protocol"] + extra
    for row in data.get("subscription", []):
        yield f"telemetry ietf subscription {row['id']}"
        yield " encoding " + row["encoding"]
        yield " filter xpath " + row["filter"]
        for key in ("source-vrf", "source-address", "receiver-type"):
            if key in row:
                yield f" {key} {row[key]}"
        yield " stream yang-push"
        if row.get("on-change"):
            yield " update-policy on-change"
        else:
            yield f" update-policy periodic {row['period-centiseconds']}"
        if "receiver-name" in row:
            yield " receiver name " + row["receiver-name"]
        else:
            rec = row["receiver"]
            yield f" receiver ip address {rec['address']} {rec['port']} protocol grpc-tcp"
