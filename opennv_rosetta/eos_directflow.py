"""Persistent Arista EOS DirectFlow rules, distinct from exported flow telemetry."""

from __future__ import annotations

import re
from ipaddress import IPv4Address, IPv4Network

from .model import ConfigError

KEY = "eos-directflow"
PROFILES = {"eos"}
_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_-]{0,62}")
_MAC = re.compile(r"[0-9a-fA-F]{4}(?:\.[0-9a-fA-F]{4}){2}")
_PORT = re.compile(r"(Ethernet|Port-Channel)([1-9][0-9]{0,3}(?:/[1-9][0-9]{0,2}){0,2})")
_LIMITS = {
    "priority": 65535,
    "hard-timeout": 4294967295,
    "idle-timeout": 4294967295,
    "cos": 7,
    "vlan": 4094,
    "vlan-mask": 4095,
    "ip-tos": 255,
    "source-port": 65535,
    "destination-port": 65535,
    "icmp-code": 255,
    "icmp-type": 255,
    "set-vlan": 4094,
    "set-ip-tos": 255,
    "set-cos": 7,
    "set-traffic-class": 7,
}
_MATCH = {
    "input-interface": "input interface",
    "vlan": "vlan",
    "cos": "cos",
    "ethertype": "ethertype",
    "source-mac": "source mac",
    "destination-mac": "destination mac",
    "source-ip": "source ip",
    "destination-ip": "destination ip",
    "ip-protocol": "ip protocol",
    "ip-tos": "ip tos",
    "source-port": "source port",
    "destination-port": "destination port",
    "tcp-flag": "tcp flag",
    "icmp-type": "icmp type",
    "icmp-code": "icmp code",
}
_ACTION = {
    "drop": "drop",
    "output-interface": "output interface",
    "next-hop": "output nexthop",
    "ingress-mirror": "ingress mirror",
    "egress-mirror": "egress mirror",
    "set-source-mac": "set source mac",
    "set-destination-mac": "set destination mac",
    "set-cos": "set cos",
    "set-vlan": "set vlan",
    "set-ip-tos": "set ip tos",
    "set-traffic-class": "set traffic-class",
}
_PORTS = {"input-interface", "output-interface", "ingress-mirror", "egress-mirror"}
_MASKS = {"source-mac", "destination-mac", "vlan"}


def _require(ok):
    if not ok:
        raise ConfigError("Invalid or unsupported EOS DirectFlow rule")


def _number(raw, key):
    _require(re.fullmatch(r"0|[1-9][0-9]{0,9}", raw))
    value = int(raw)
    _require((1 if key in {"vlan", "vlan-mask"} else 0) <= value <= _LIMITS[key])
    return value


def _port(raw, key):
    if raw == "cpu" and key == "output-interface":
        return raw
    match = re.fullmatch(r"(ethernet|port-channel) ?(\S+)", raw, re.I)
    _require(match)
    name = ("Ethernet" if match[1].lower() == "ethernet" else "Port-Channel") + match[2]
    _require(_PORT.fullmatch(name) and (name.startswith("Ethernet") or "/" not in name))
    return name


def _put(data, key, value):
    _require(key not in data)
    data[key] = value


def _field(data, key, raw):
    if key in _MASKS and " mask " in raw:
        raw, mask = raw.split(" mask ", 1)
        _field(data, key + "-mask", mask)
    if key in _LIMITS:
        value = _number(raw, key)
    elif key in _PORTS:
        value = _port(raw, key)
    elif key == "ethertype":
        _require(
            raw in {"ip", "arp"} or (re.fullmatch(r"0|[1-9][0-9]{0,4}", raw) and int(raw) <= 65535)
        )
        value = raw
    elif key == "ip-protocol":
        _require(
            raw in {"icmp", "tcp", "udp"}
            or (re.fullmatch(r"0|[1-9][0-9]{0,2}", raw) and int(raw) <= 255)
        )
        value = raw
    elif key == "tcp-flag":
        _require(raw in {"ack", "fin", "psh", "rst", "syn", "urg"})
        value = raw
    elif key.endswith(("-mac", "-mac-mask")):
        _require(_MAC.fullmatch(raw))
        value = raw
    elif key in {"next-hop", "source-ip", "destination-ip"}:
        if key == "next-hop" and raw.startswith("vrf "):
            match = re.fullmatch(r"vrf (\S+) (\S+)", raw)
            _require(match and _NAME.fullmatch(match[1]))
            _put(data, "next-hop-vrf", match[1])
            raw = match[2]
        try:
            if "/" in raw and key != "next-hop":
                _require(str(IPv4Network(raw, strict=True)) == raw)
            else:
                IPv4Address(raw)
        except ValueError:
            raise ConfigError("Invalid DirectFlow IPv4 address or prefix") from None
        value = raw
    else:
        raise ConfigError("Unsupported DirectFlow field")
    _put(data, key, value)


def _consume_flow(row, command):
    if command == "persistent":
        _put(row, "persistent", True)
    elif command.startswith("priority "):
        _field(row, "priority", command[9:])
    elif match := re.fullmatch(r"timeout (idle|hard) (\S+)", command):
        _field(row, match[1] + "-timeout", match[2])
    elif command == "action drop":
        _put(row.setdefault("action", {}), "drop", True)
    else:
        kind, _, text = command.partition(" ")
        _require(kind in {"match", "action"})
        for key, keyword in (_MATCH if kind == "match" else _ACTION).items():
            if text.startswith(keyword + " "):
                _field(row.setdefault(kind, {}), key, text[len(keyword) + 1 :])
                return
        # Transient rules, removal and session commands have no saved projection.
        raise ConfigError("Unsupported EOS DirectFlow statement")


class Projection:
    def __init__(self, profile):
        _require(profile == "eos")
        self.root = None
        self.flows = {}

    def consume(self, statement):
        parents, line = statement.parents, statement.command
        if line == "directflow":
            _require(not parents and self.root is None)
            self.root = {"profile": "eos"}
        elif not parents or parents[0] != "directflow":
            return False
        elif len(parents) == 1:
            if line in {"shutdown", "no shutdown"}:
                _put(self.root, "enabled", line == "no shutdown")
            else:
                _require(line.startswith("flow ") and _NAME.fullmatch(line[5:]))
                row = {"name": line[5:]}
                _put(self.flows, line, row)
                self.root.setdefault("flow", []).append(row)
        else:
            _require(len(parents) == 2 and parents[1] in self.flows)
            _consume_flow(self.flows[parents[1]], line)
        return True

    def data(self):
        if self.root is not None:
            validate(self.root)
        return self.root


def _fields(group, mapping):
    _require(isinstance(group, dict) and group)
    allowed = set(mapping)
    if mapping is _MATCH:
        allowed.update(key + "-mask" for key in _MASKS if key in group)
    elif "next-hop" in group:
        allowed.add("next-hop-vrf")
    _require(group.keys() <= allowed)
    for key, value in group.items():
        if key == "drop":
            _require(value is True)
        elif key == "next-hop-vrf":
            _require(isinstance(value, str) and _NAME.fullmatch(value))
        else:
            _require(type(value) is (int if key in _LIMITS else str))
            checked = {}
            _field(checked, key, str(value))
            _require(checked == {key: value})


def _rule(row):
    _require(isinstance(row, dict) and {"name", "match", "action"} <= row.keys())
    _require(
        row.keys()
        <= {"name", "priority", "persistent", "idle-timeout", "hard-timeout", "match", "action"}
    )
    _require(isinstance(row["name"], str) and _NAME.fullmatch(row["name"]))
    _require(row.get("persistent", True) is True)
    for key in ("priority", "idle-timeout", "hard-timeout"):
        if key in row:
            _require(type(row[key]) is int and 0 <= row[key] <= _LIMITS[key])
    match, action = row["match"], row["action"]
    _fields(match, _MATCH)
    _fields(action, _ACTION)
    ip = {"source-ip", "destination-ip"} & match.keys()
    if ip:
        _require(
            match.keys()
            <= {
                "source-ip",
                "destination-ip",
                "input-interface",
                "vlan",
                "vlan-mask",
                "cos",
                "ethertype",
            }
        )
    proto = match.get("ip-protocol")
    if ip or proto or "ip-tos" in match or "set-ip-tos" in action:
        _require(match.get("ethertype", "ip") in {"ip", "2048"})
    if match.keys() & {"source-port", "destination-port"}:
        _require(proto in {"tcp", "udp", "6", "17"})
    if match.keys() & {"icmp-code", "icmp-type"}:
        _require(proto in {"icmp", "1"})
    if "tcp-flag" in match:
        _require(proto in {"tcp", "6"})
    if "drop" in action:
        _require(len(action) == 1)
    _require(not ("next-hop" in action and "output-interface" in action))


def validate(data):
    _require(isinstance(data, dict) and data.keys() <= {"profile", "enabled", "flow"})
    _require(data.get("profile") == "eos" and len(data) > 1)
    if "enabled" in data:
        _require(type(data["enabled"]) is bool)
    if "flow" in data:
        _require(isinstance(data["flow"], list) and data["flow"])
        seen = set()
        for row in data["flow"]:
            _rule(row)
            _require(row["name"] not in seen)
            seen.add(row["name"])


def _lines(group, mapping):
    for key, keyword in mapping.items():
        if key not in group:
            continue
        value = group[key]
        if key == "drop":
            yield keyword
            continue
        if key in _PORTS and value != "cpu":
            match = _PORT.fullmatch(value)
            value = match[1].lower() + " " + match[2]
        if key == "next-hop" and "next-hop-vrf" in group:
            value = f"vrf {group['next-hop-vrf']} {value}"
        if key + "-mask" in group:
            value = f"{value} mask {group[key + '-mask']}"
        yield f"{keyword} {value}"


def render(profile, data):
    _require(profile == "eos")
    validate(data)
    lines = ["directflow"]
    if data.get("enabled") is False:
        lines.append("   shutdown")
    for row in data.get("flow", []):
        lines.append("   flow " + row["name"])
        if "persistent" in row:
            lines.append("      persistent")
        for key, cmd in (
            ("priority", "priority"),
            ("idle-timeout", "timeout idle"),
            ("hard-timeout", "timeout hard"),
        ):
            if key in row:
                lines.append(f"      {cmd} {row[key]}")
        for kind, fields in (("match", _MATCH), ("action", _ACTION)):
            lines.extend(f"      {kind} {s}" for s in _lines(row[kind], fields))
        lines.append("      exit")
    if data.get("enabled"):
        lines.append("   no shutdown")
    lines.append("   exit")
    return "\n".join(lines) + "\n"
