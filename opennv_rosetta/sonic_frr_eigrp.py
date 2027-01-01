"""Offline IPv4 EIGRP files for the FRR installation bundled with SONiC VS."""

from __future__ import annotations

import ipaddress
import json
import re
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from .model import ROOT as DEVICE
from .model import ConfigError

ROOT = "opennv-sonic-frr-eigrp:eigrp"
METRIC = ("bandwidth", "delay", "reliability", "load", "mtu")
PORT = {
    "eigrp bandwidth": "bandwidth",
    "delay": "delay",
    "ip hello-interval eigrp": "hello-interval",
    "ip hold-time eigrp": "hold-time",
}
INTEGER = re.compile(r"(?:0|[1-9][0-9]{0,9})")
ERROR = "Invalid or unsupported standalone EIGRP configuration"


def _require(condition):
    if not condition:
        raise ConfigError(ERROR)


@lru_cache(maxsize=1)
def _schema():
    folder = Path(__file__).with_name("yang")
    return DataModel.from_file(str(folder / "frr-eigrp-library.json"), [str(folder)])


def _number(token):
    _require(INTEGER.fullmatch(token))
    return int(token)


def _once(row, key, value):
    _require(key not in row)
    row[key] = value


def _prefix(value):
    net = ipaddress.IPv4Network(value)
    _require(value == str(net))
    return net


def _validate(candidate):
    try:
        _require(isinstance(candidate, dict) and set(candidate) == {ROOT})
        node = _schema().from_raw(deepcopy(candidate))
        node.validate(ctype=ContentType.config)
        _require(
            json.dumps(node.raw_value(), sort_keys=True) == json.dumps(candidate, sort_keys=True)
        )
        row = candidate[ROOT]
        _require(row.get("vrf") != "default")
        if "router-id" in row:
            addr = ipaddress.IPv4Address(row["router-id"])
            _require(
                str(addr) == row["router-id"] and not addr.is_multicast and not addr.is_unspecified
            )
        for prefix in row.get("network", []):
            _prefix(prefix)
        for port in row.get("interface", []):
            _require("vrf" not in row and len(port) > 1)
            for value in port.get("summary-address", []):
                _prefix(value)
        for section in ("interface", "passive-interface", "distribute-list"):
            for item in row.get(section, []):
                name = item["interface"] if section == "distribute-list" else item["name"]
                if "." in name:
                    _require(1 <= int(name.split(".")[1]) <= 4094)
        for rule in row.get("distribute-list", []):
            _require(rule["name"].lower() != "prefix")
        return row
    except (
        TypeError,
        ValueError,
        KeyError,
        AttributeError,
        IndexError,
        RecursionError,
        OverflowError,
        YangsonException,
    ):
        raise ConfigError(ERROR) from None


def _setting(row, line):
    if m := re.fullmatch(r"eigrp router-id (\S+)", line):
        _once(row, "router-id", m[1])
    elif m := re.fullmatch(r"(no )?passive-interface (\S+)", line):
        if m[2] == "default":
            _once(row, "passive-default", not m[1])
        else:
            row.setdefault("passive-interface", []).append({"name": m[2], "passive": not m[1]})
    elif m := re.fullmatch(r"(variance|maximum-paths) (\S+)", line):
        _once(row, m[1], _number(m[2]))
    elif m := re.fullmatch(r"network (\S+)", line):
        row.setdefault("network", []).append(m[1])
    elif m := re.fullmatch(r"redistribute (\S+)(?: metric (.+))?", line):
        item = {"protocol": m[1]}
        if m[2]:
            nums = m[2].split(" ")
            _require(len(nums) == 5)
            item["metric"] = dict(zip(METRIC, map(_number, nums), strict=True))
        row.setdefault("redistribute", []).append(item)
    elif m := re.fullmatch(r"distribute-list (prefix )?(\S+) (in|out)(?: (\S+))?", line):
        row.setdefault("distribute-list", []).append(
            {"name": m[2], "prefix-list": bool(m[1]), "direction": m[3], "interface": m[4] or ""}
        )
    else:
        raise ConfigError(ERROR)


def _parse(text):
    _require(isinstance(text, str) and len(text) <= 65536)
    text = text.replace("\r\n", "\n").removesuffix("\n")
    _require(re.fullmatch(r"[ -~]+(?:\n[ -~]+)*", text))
    row = {}
    port = None
    active = False
    summaries = set()
    for line in text.splitlines():
        if line == "!" or line == "exit":
            _require(active or line == "!")
            active = False
            port = None
        elif m := re.fullmatch(r"router eigrp (\S+)(?: vrf (\S+))?", line):
            _require(not active)
            _once(row, "autonomous-system", _number(m[1]))
            if m[2]:
                row["vrf"] = m[2]
            active = True
        elif m := re.fullmatch(r"interface (\S+)", line):
            _require(not active)
            port = {"name": m[1]}
            row.setdefault("interface", []).append(port)
            active = True
        else:
            _require(active and line.startswith(" "))
            line = line.lstrip(" ")
            if port is None:
                _setting(row, line)
            elif m := re.fullmatch(r"ip summary-address eigrp (\S+) (\S+)", line):
                summaries.add(_number(m[1]))
                port.setdefault("summary-address", []).append(m[2])
            else:
                name, _, val = line.rpartition(" ")
                _require(name in PORT)
                _once(port, PORT[name], _number(val))
    _require("autonomous-system" in row and summaries <= {row["autonomous-system"]})
    candidate = {ROOT: row}
    _validate(candidate)
    return candidate


def parse(text):
    """Parse a single routing process, optionally accompanied by interface sections."""
    return _parse(text)


def render(candidate):
    """Render native text only when parsing it recovers the full supplied model."""
    row = _validate(candidate)
    lines = []
    asn = row["autonomous-system"]
    for iface in row.get("interface", []):
        lines.append("interface " + iface["name"])
        for keyword, field in PORT.items():
            if field in iface:
                lines.append(f" {keyword} {iface[field]}")
        for value in iface.get("summary-address", []):
            lines.append(f" ip summary-address eigrp {asn} {value}")
        lines.append("!")
    lines.append(f"router eigrp {asn}" + (" vrf " + row["vrf"] if "vrf" in row else ""))
    if "router-id" in row:
        lines.append(" eigrp router-id " + row["router-id"])
    if "passive-default" in row:
        lines.append((" " if row["passive-default"] else " no ") + "passive-interface default")
    for item in row.get("passive-interface", []):
        lines.append((" " if item["passive"] else " no ") + "passive-interface " + item["name"])
    for keyword in ("variance", "maximum-paths"):
        if keyword in row:
            lines.append(f" {keyword} {row[keyword]}")
    for network in row.get("network", []):
        lines.append(" network " + network)
    for item in row.get("redistribute", []):
        line = " redistribute " + item["protocol"]
        if "metric" in item:
            line += " metric " + " ".join(str(item["metric"][name]) for name in METRIC)
        lines.append(line)
    for item in row.get("distribute-list", []):
        line = " distribute-list " + ("prefix " if item["prefix-list"] else "")
        lines.append(
            line
            + item["name"]
            + " "
            + item["direction"]
            + (" " + item["interface"] if item["interface"] else "")
        )
    text = "\n".join([*lines, "!", ""])
    _require(_parse(text) == candidate)
    return text


def _portable(row):
    # A narrower network selector is not equivalent to a passive port: it can
    # also withdraw a previously advertised connected prefix.
    _require(set(row) == {"autonomous-system", "router-id", "network"} and row["network"])
    networks = []
    for value in row["network"]:
        net = _prefix(value)
        _require(net.prefixlen > 0 and not any(net.overlaps(other) for other in networks))
        networks.append(net)
    return networks


def _classic(profile, text):
    from .parsers import parse as device_parse
    from .render import translate

    _require(profile in ("ios", "iosxe"))
    device = device_parse(profile, text)
    # Never discard an unrecognized control or unrelated interface setting.
    _require(
        [s.strip() for s in text.splitlines() if s.strip() not in ("", "!")]
        == [
            s.strip() for s in translate(profile, device).splitlines() if s.strip() not in ("", "!")
        ]
    )
    body = device[DEVICE]
    _require(set(body) == {"routing"} and set(body["routing"]) == {"eigrp-process"})
    processes = body["routing"]["eigrp-process"]
    _require(len(processes) == 1 and processes[0]["syntax"] == "classic")
    cfg = processes[0].get("config", {})
    _require(
        set(cfg) == {"router-id", "eigrp-network", "auto-summary"} and cfg["auto-summary"] is False
    )
    row = {
        "autonomous-system": int(processes[0]["id"]),
        "router-id": cfg["router-id"],
        "network": [],
    }
    for item in cfg["eigrp-network"]:
        wildcard = item["wildcard"]
        _require(wildcard != "implicit")
        bits = int(ipaddress.IPv4Address(wildcard))
        _require(not bits & (bits + 1))
        prefix_length = 32 - bits.bit_length()
        value = f"{item['address']}/{prefix_length}"
        try:
            _prefix(value)
        except ValueError:
            raise ConfigError(ERROR) from None
        row["network"].append(value)
    _portable(row)
    return {ROOT: row}


def to_frr(profile, text):
    """Convert explicit contiguous Cisco wildcard selectors without widening them."""
    return render(_classic(profile, text))


def from_frr(profile, text):
    """Translate the same restricted subset back to classic Cisco syntax."""
    from .render import translate

    _require(profile in ("ios", "iosxe"))
    data = parse(text)
    row = data[ROOT]
    networks = _portable(row)
    cfg = {
        "router-id": row["router-id"],
        "auto-summary": False,
        "eigrp-network": [
            {"address": str(n.network_address), "wildcard": str(n.hostmask)} for n in networks
        ],
    }
    proc = {
        "profile": profile,
        "id": str(row["autonomous-system"]),
        "syntax": "classic",
        "config": cfg,
    }
    result = translate(profile, {DEVICE: {"routing": {"eigrp-process": [proc]}}})
    _require(_classic(profile, result) == data)
    return result


def _peer(port, address):
    _require(
        re.fullmatch(r"(?:Ethernet|PortChannel|Vlan|eth)(?:0|[1-9][0-9]*)(?:\.[1-9][0-9]*)?", port)
        and len(port) <= 15
    )
    _require("." not in port or int(port.split(".")[1]) <= 4094)
    try:
        ip = ipaddress.IPv4Address(address)
        _require(
            str(ip) == address
            and not (
                ip.is_multicast or ip.is_unspecified or ip.is_loopback or int(ip) == 4294967295
            )
        )
    except ValueError:
        raise ConfigError(ERROR) from None
    return port, address


def neighbors(text, asn):
    """Read an unfiltered single-AS FRR 10.7.1 IPv4 neighbor table."""
    _require(isinstance(text, str) and len(text) <= 65536)
    lines = [line.split() for line in text.replace("\r\n", "\n").split("\n") if line.strip()]
    _require(len(lines) >= 3 and lines[0] == ["EIGRP", "neighbors", "for", f"AS({asn})"])
    _require(lines[1] == "H Address Interface Hold Uptime SRTT RTO Q Seq".split())
    _require(lines[2] == "(sec) (ms) Cnt Num".split())
    result = set()
    for fields in lines[3:]:
        _require(
            len(fields) == 9
            and all(re.fullmatch("[0-9]{1,10}", fields[i]) for i in (0, 3, 5, 6, 7, 8))
        )
        _require(re.fullmatch("[0-9:wdhms]+", fields[4]) and int(fields[3]) > 0)
        peer = _peer(fields[2], fields[1])
        _require(peer not in result)
        result.add(peer)
    return result


def check(intended, running, table, expected):
    """Compare saved settings and all peers without printing addresses or port names."""
    wanted = parse(intended)[ROOT]
    current = parse(running)[ROOT]
    _require("vrf" not in wanted and "vrf" not in current)
    _require(isinstance(expected, (list, tuple)) and expected)
    targets = set()
    for entry in expected:
        _require(isinstance(entry, str) and entry.count("=") == 1)
        targets.add(_peer(*entry.split("=")))
    _require(len(targets) == len(expected))
    actual = neighbors(table, wanted["autonomous-system"])
    issues = []
    if wanted != current:
        issues.append("running-config-differs")
    if actual - targets:
        issues.append("unexpected-neighbor")
    if targets - actual:
        issues.append("expected-neighbor-missing")
    for settings in (wanted, current):
        specific = {item["name"]: item["passive"] for item in settings.get("passive-interface", [])}
        if any(specific.get(port, settings.get("passive-default", False)) for port, _ in actual):
            issues.append("neighbor-on-passive-interface")
            break
    return {
        "matched": not issues,
        "expected_neighbors": len(targets),
        "observed_neighbors": len(actual),
        "issues": issues,
        "deployment_blocked": True,
    }
