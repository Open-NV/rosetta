"""Structured typed projection for bounded VyOS Ethernet QoS policies."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"vyos"}
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.:-]{0,63}")
IFACE = re.compile(r"(?:eth|bond|br)(?:0|[1-9][0-9]{0,3})(?:[.][1-9][0-9]{0,3}){0,2}")
ACTIONS = {"drop", "continue", "ok", "reclassify", "pipe"}
RATE = re.compile(r"(?:[1-9][0-9]{0,9}(?:bit|kbit|mbit|gbit|tbit)?|(?:[1-9][0-9]?|100)%)")
CAKE_FLOW = {
    "blind",
    "dst-host",
    "dual-dst-host",
    "dual-src-host",
    "flow",
    "host",
    "src-host",
    "triple-isolate",
}
QUEUES = {"drop-tail", "fq-codel", "fair-queue", "priority", "random-detect"}
DSCP = set(
    "default reliability throughput lowdelay priority immediate flash flash-override critical internet network AF11 AF12 AF13 AF21 AF22 AF23 AF31 AF32 AF33 AF41 AF42 AF43 CS1 CS2 CS3 CS4 CS5 CS6 CS7 EF".split()
)
MAC = re.compile(r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}")


def _dscp(value):
    if isinstance(value, str) and value in DSCP:
        return value
    return _num(value, 0, 63)


def _fail():
    raise ConfigError("Invalid VyOS QoS configuration")


def _num(s, lo, hi):
    if not isinstance(s, str) or not re.fullmatch(r"0|[1-9][0-9]{0,9}", s):
        _fail()
    n = int(s)
    if not lo <= n <= hi:
        _fail()
    return n


def _name(s):
    if not isinstance(s, str) or not NAME.fullmatch(s):
        _fail()
    return s


def _policy(cfg, name, kind):
    row = next((p for p in cfg["policy"] if p["name"] == name), None)
    if row is None:
        row = {"name": name, "kind": kind}
        cfg["policy"].append(row)
    elif row["kind"] != kind:
        _fail()
    return row


def _once(row, key, value):
    if key in row:
        _fail()
    row[key] = value


def _burst(value):
    # Scaling is performed by the target. Keep the supplied suffix unchanged.
    if not isinstance(value, str) or not re.fullmatch(r"[1-9][0-9]{0,7}(k|kb|mb|gb|M|G)?", value):
        _fail()
    return value


def _port(name):
    return (
        isinstance(name, str)
        and IFACE.fullmatch(name)
        and len(name) <= 15
        and all(1 <= int(x) <= 4094 for x in name.split(".")[1:])
    )


class Projection:
    def __init__(self, profile):
        if profile not in PROFILES:
            _fail()
        self.config = {"profile": profile, "policy": [], "vyos-qos-binding": []}
        self._seen = set()

    def consume(self, statement):
        f = tuple(getattr(statement, "fields", ()))
        if f[:2] != ("set", "qos"):
            return False
        if " ".join(f) in self._seen:
            _fail()
        self._seen.add(" ".join(f))
        if len(f) == 6 and f[2] == "interface":
            _, _, _, iface, direction, name = f
            if not _port(iface) or direction not in {"ingress", "egress"}:
                _fail()
            _name(name)
            self.config["vyos-qos-binding"].append(
                {"interface": iface, "direction": direction, "policy": name}
            )
            return True
        if len(f) == 5 and f[2:4] == ("policy", "fair-queue"):
            _name(f[4])
            _policy(self.config, f[4], "fair-queue")
            return True
        if len(f) < 6 or f[2] != "policy":
            _fail()
        kind, name = f[3:5]
        if kind not in {"cake", "fair-queue", "priority-queue", "limiter"}:
            _fail()
        _name(name)
        row = _policy(self.config, name, kind)
        tail = f[5:]
        if kind == "cake" and tail in {("ack-filter",), ("flow-isolation-nat",)}:
            if tail[0] == "ack-filter":
                _once(row, "ack-filter", "normal")
            else:
                _once(row, "flow-isolation-nat", True)
            return True
        if kind == "cake" and len(tail) == 2:
            key, value = tail
            if key == "bandwidth" and RATE.fullmatch(value):
                _once(row, "bandwidth", value)
            elif key == "flow-isolation" and value in CAKE_FLOW:
                _once(row, "flow-isolation", value)
            elif key == "rtt":
                _once(row, "rtt-ms", _num(value, 1, 1000000000))
            elif key == "ack-filter" and value == "aggressive":
                _once(row, "ack-filter", value)
            else:
                _fail()
            return True
        if kind == "fair-queue" and len(tail) == 2 and tail[0] in {"queue-limit", "hash-interval"}:
            key = "queue-limit" if tail[0] == "queue-limit" else "hash-interval"
            bounds = (1, 127) if key == "queue-limit" else (0, 2147483647)
            _once(row, key, _num(tail[1], *bounds))
            return True
        if kind in {"limiter", "priority-queue"}:
            if tail[:1] == ("class",) and len(tail) >= 4:
                classid = _num(tail[1], 1, 4090 if kind == "limiter" else 7)
                classes = row.setdefault("vyos-qos-class", [])
                cls = next((c for c in classes if c["id"] == classid), None)
                if cls is None:
                    cls = {"id": classid}
                    classes.append(cls)
                tail = tail[2:]
                if (
                    len(tail) == 2
                    and tail[0] == "bandwidth"
                    and kind == "limiter"
                    and RATE.fullmatch(tail[1])
                ):
                    _once(cls, "bandwidth", tail[1])
                elif len(tail) == 2 and tail[0] == "burst" and kind == "limiter":
                    _once(cls, "burst", _burst(tail[1]))
                elif (
                    len(tail) == 2
                    and tail[0] == "exceed"
                    and kind == "limiter"
                    and tail[1] in ACTIONS
                ):
                    _once(cls, "exceed", tail[1])
                elif (
                    len(tail) == 5
                    and tail[0] == "match"
                    and kind in {"priority-queue", "limiter"}
                    and tail[2] in {"ip", "ipv6"}
                    and tail[3] == "dscp"
                ):
                    match = {
                        "name": _name(tail[1]),
                        "family": tail[2],
                        "field": "dscp",
                        "value": _dscp(tail[4]),
                    }
                    matches = cls.setdefault("vyos-qos-match", [])
                    if any(m["name"] == match["name"] for m in matches):
                        _fail()
                    matches.append(match)
                elif (
                    len(tail) == 5
                    and tail[0] == "match"
                    and kind in {"priority-queue", "limiter"}
                    and tail[2] == "ether"
                    and tail[3] in {"source", "destination"}
                    and isinstance(tail[1], str)
                    and NAME.fullmatch(tail[1])
                    and MAC.fullmatch(tail[4])
                ):
                    match = {"name": tail[1], f"ether-{tail[3]}": tail[4]}
                    matches = cls.setdefault("vyos-qos-match", [])
                    if any(m["name"] == match["name"] for m in matches):
                        _fail()
                    matches.append(match)
                elif (
                    len(tail) == 2
                    and tail[0] == "queue-type"
                    and kind == "priority-queue"
                    and tail[1] in QUEUES
                ):
                    _once(cls, "queue-type", tail[1])
                else:
                    _fail()
                return True
            if kind in {"limiter", "priority-queue"} and tail[:1] == ("default",):
                if (
                    len(tail) == 3
                    and tail[1] == "bandwidth"
                    and kind == "limiter"
                    and RATE.fullmatch(tail[2])
                ):
                    _once(row, "default-bandwidth", tail[2])
                elif len(tail) == 3 and tail[1] == "burst" and kind == "limiter":
                    _once(row, "default-burst", _burst(tail[2]))
                elif (
                    len(tail) == 3
                    and tail[1] == "exceed"
                    and tail[2] in ACTIONS
                    and kind == "limiter"
                ):
                    _once(row, "default-exceed", tail[2])
                elif (
                    len(tail) == 3
                    and tail[1] == "queue-type"
                    and kind == "priority-queue"
                    and tail[2] in QUEUES
                ):
                    _once(row, "default-queue-type", tail[2])
                else:
                    _fail()
                return True
        _fail()

    def data(self):
        return self.config if self.config["policy"] or self.config["vyos-qos-binding"] else None


def _option(value, allowed):
    return isinstance(value, str) and value in allowed


def validate(data):
    if (
        not isinstance(data, dict)
        or data.get("profile") != "vyos"
        or set(data) != {"profile", "policy", "vyos-qos-binding"}
    ):
        _fail()
    if (
        not data["policy"]
        or not isinstance(data["policy"], list)
        or not isinstance(data["vyos-qos-binding"], list)
        or len(data["policy"]) > 128
        or len(data["vyos-qos-binding"]) > 128
    ):
        _fail()
    policies = {}
    for row in data["policy"]:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("name"), str)
            or row["name"] in policies
        ):
            _fail()
        _name(row["name"])
        kind = row.get("kind")
        if not _option(kind, {"cake", "fair-queue", "priority-queue", "limiter"}):
            _fail()
        common = {"name", "kind", "vyos-qos-class"}
        permitted = {
            "cake": common
            | {"bandwidth", "flow-isolation", "flow-isolation-nat", "rtt-ms", "ack-filter"},
            "fair-queue": common | {"queue-limit", "hash-interval"},
            "priority-queue": common | {"default-queue-type"},
            "limiter": common | {"default-bandwidth", "default-burst", "default-exceed"},
        }[kind]
        if (
            (not set(row) - {"name", "kind"} and kind != "fair-queue")
            or set(row) - permitted
            or ("vyos-qos-class" in row and not row["vyos-qos-class"])
        ):
            _fail()
        if "bandwidth" in row and (
            not isinstance(row["bandwidth"], str) or not RATE.fullmatch(row["bandwidth"])
        ):
            _fail()
        if "flow-isolation-nat" in row and row["flow-isolation-nat"] is not True:
            _fail()
        if "flow-isolation" in row and not _option(row["flow-isolation"], CAKE_FLOW):
            _fail()
        if "rtt-ms" in row and (
            type(row["rtt-ms"]) is not int or not 1 <= row["rtt-ms"] <= 1000000000
        ):
            _fail()
        if "ack-filter" in row and not _option(row["ack-filter"], {"normal", "aggressive"}):
            _fail()
        for field, low, high in (("queue-limit", 1, 127), ("hash-interval", 0, 2147483647)):
            if field in row and (type(row[field]) is not int or not low <= row[field] <= high):
                _fail()
        if "default-burst" in row:
            _burst(row["default-burst"])
        if (
            kind == "limiter"
            and ("default-exceed" in row or "default-burst" in row)
            and "default-bandwidth" not in row
        ):
            _fail()
        if "default-bandwidth" in row and (
            not isinstance(row["default-bandwidth"], str)
            or not RATE.fullmatch(row["default-bandwidth"])
        ):
            _fail()
        if "default-exceed" in row and not _option(row["default-exceed"], ACTIONS):
            _fail()
        if kind == "priority-queue" and not _option(row.get("default-queue-type"), QUEUES):
            _fail()
        policies[row["name"]] = kind
        classes = row.get("vyos-qos-class", [])
        if not isinstance(classes, list) or (classes and kind not in {"limiter", "priority-queue"}):
            _fail()
        ids = set()
        for cls in classes:
            if (
                not isinstance(cls, dict)
                or type(cls.get("id")) is not int
                or not 1 <= cls["id"] <= (4090 if kind == "limiter" else 7)
                or cls["id"] in ids
            ):
                _fail()
            class_fields = {"id", "bandwidth", "burst", "exceed", "queue-type", "vyos-qos-match"}
            if (
                set(cls) - class_fields
                or (
                    kind == "limiter"
                    and set(cls) - {"id", "bandwidth", "burst", "exceed", "vyos-qos-match"}
                )
                or (kind == "priority-queue" and set(cls) - {"id", "queue-type", "vyos-qos-match"})
            ):
                _fail()
            if "bandwidth" in cls and (
                not isinstance(cls["bandwidth"], str) or not RATE.fullmatch(cls["bandwidth"])
            ):
                _fail()
            if "burst" in cls:
                _burst(cls["burst"])
            if kind == "limiter" and "bandwidth" not in cls:
                _fail()
            if set(cls) == {"id"} or ("vyos-qos-match" in cls and not cls["vyos-qos-match"]):
                _fail()
            if "exceed" in cls and not _option(cls["exceed"], ACTIONS):
                _fail()
            if "queue-type" in cls and not _option(cls["queue-type"], QUEUES):
                _fail()
            ids.add(cls["id"])
            match_names = set()
            matches = cls.get("vyos-qos-match", [])
            if not isinstance(matches, list):
                _fail()
            for match in matches:
                if not isinstance(match, dict) or not isinstance(match.get("name"), str):
                    _fail()
                _name(match["name"])
                if match["name"] in match_names:
                    _fail()
                if set(match) == {"name", "family", "field", "value"}:
                    if (
                        not _option(match["family"], {"ip", "ipv6"})
                        or match["field"] != "dscp"
                        or (
                            not _option(match["value"], DSCP)
                            and not (type(match["value"]) is int and 0 <= match["value"] <= 63)
                        )
                    ):
                        _fail()
                elif set(match) in ({"name", "ether-source"}, {"name", "ether-destination"}):
                    mac = match.get("ether-source", match.get("ether-destination"))
                    if not isinstance(mac, str) or not MAC.fullmatch(mac):
                        _fail()
                else:
                    _fail()
                match_names.add(match["name"])
    bound = set()
    for row in data["vyos-qos-binding"]:
        if (
            not isinstance(row, dict)
            or set(row) != {"interface", "direction", "policy"}
            or not _port(row["interface"])
        ):
            _fail()
        if not _option(row["direction"], {"ingress", "egress"}) or not _option(
            row["policy"], policies
        ):
            _fail()
        key = (row["interface"], row["direction"])
        if key in bound:
            _fail()
        bound.add(key)
        kind = policies[row["policy"]]
        if (kind == "limiter") != (row["direction"] == "ingress"):
            _fail()


def _render_policy(row):
    out = []
    base = f"set qos policy {row['kind']} {row['name']}"
    if row["kind"] == "fair-queue" and set(row) == {"name", "kind"}:
        # VyOS creates a usable SFQ policy from its documented defaults alone.
        out.append(base)
    if "bandwidth" in row:
        out.append(f"{base} bandwidth {row['bandwidth']}")
    if "flow-isolation" in row:
        out.append(f"{base} flow-isolation {row['flow-isolation']}")
    if row.get("flow-isolation-nat"):
        out.append(f"{base} flow-isolation-nat")
    if "rtt-ms" in row:
        out.append(f"{base} rtt {row['rtt-ms']}")
    if "ack-filter" in row:
        out.append(
            f"{base} ack-filter" + (" aggressive" if row["ack-filter"] == "aggressive" else "")
        )
    if "queue-limit" in row:
        out.append(f"{base} queue-limit {row['queue-limit']}")
    if "hash-interval" in row:
        out.append(f"{base} hash-interval {row['hash-interval']}")
    for key, cli in (
        ("default-bandwidth", "bandwidth"),
        ("default-burst", "burst"),
        ("default-exceed", "exceed"),
        ("default-queue-type", "queue-type"),
    ):
        if key in row:
            value = row[key]
            out.append(f"{base} default {cli} {value}")
    for cls in row.get("vyos-qos-class", []):
        prefix = f"{base} class {cls['id']}"
        if "bandwidth" in cls:
            out.append(f"{prefix} bandwidth {cls['bandwidth']}")
        if "burst" in cls:
            out.append(f"{prefix} burst {cls['burst']}")
        if "exceed" in cls:
            out.append(f"{prefix} exceed {cls['exceed']}")
        for match in cls.get("vyos-qos-match", []):
            if "family" in match:
                out.append(
                    f"{prefix} match {match['name']} {match['family']} dscp {match['value']}"
                )
            elif "ether-source" in match:
                out.append(f"{prefix} match {match['name']} ether source {match['ether-source']}")
            else:
                out.append(
                    f"{prefix} match {match['name']} ether destination {match['ether-destination']}"
                )
        if "queue-type" in cls:
            out.append(f"{prefix} queue-type {cls['queue-type']}")
    return out


def render(profile, data):
    validate(data)
    if profile != "vyos" or data["profile"] != profile:
        _fail()
    lines = []
    for row in data["policy"]:
        lines.extend(_render_policy(row))
    for row in data["vyos-qos-binding"]:
        lines.append(f"set qos interface {row['interface']} {row['direction']} {row['policy']}")
    return "".join(line + "\n" for line in lines)
