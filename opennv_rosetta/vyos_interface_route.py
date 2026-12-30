"""VyOS static routes whose forwarding action is an outgoing interface."""

from __future__ import annotations

import re

from .model import ConfigError, ip

_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,14}")
_RESERVED = (
    "bond",
    "br",
    "dum",
    "eth",
    "lan",
    "eno",
    "ens",
    "enp",
    "enx",
    "gnv",
    "ipoe",
    "l2tp",
    "vtun",
    "ppp",
    "peth",
    "tun",
    "vti",
    "vxlan",
    "wg",
    "wlan",
    "wwan",
)
# VyOS interface families supported here: Ethernet and its VLAN units, plus
# the logical interfaces used by the current profile model.
_INTERFACE = re.compile(
    r"(?:(?:eth|bond)(?:0|[1-9][0-9]{0,4})(?:\.[1-9][0-9]{0,3}){0,2}|"
    r"(?:br|dum|vti|wg|tun|vxlan|macsec)(?:0|[1-9][0-9]{0,4})|lo)"
)


def _fail(message="Invalid or unsupported VyOS interface static route"):
    raise ConfigError(message)


def check_vrf_name(value, what):
    if (
        not isinstance(value, str)
        or not _NAME.fullmatch(value)
        or value == "lo"
        or value.startswith(_RESERVED)
    ):
        _fail(f"Invalid VyOS route {what}")


def check_interface(value):
    if (
        not isinstance(value, str)
        or len(value) > 15
        or not _INTERFACE.fullmatch(value)
        or any(int(tag) > 4094 for tag in value.split(".")[1:])
    ):
        _fail("VyOS interface route requires a supported Ethernet or logical interface")


def _table(vrf):
    if vrf is None:
        return "default"
    check_vrf_name(vrf, "VRF name")
    if vrf == "default":
        _fail("Explicit default VRF cannot be represented bijectively")
    return vrf


def _check_row(row):
    required = {"table", "prefix", "interface"}
    optional = {"disabled", "distance", "next-hop-vrf"}
    if not isinstance(row, dict) or not required <= set(row) or set(row) - required - optional:
        _fail()
    table = row["table"]
    if table != "default":
        check_vrf_name(table, "VRF name")
    if not isinstance(row["prefix"], str):
        _fail()
    family = 6 if ":" in row["prefix"] else 4
    parsed = ip(row["prefix"], "network", family)
    if row["prefix"] != parsed:
        _fail("VyOS interface route prefix must be canonical")
    check_interface(row["interface"])
    if "disabled" in row and row["disabled"] is not True:
        _fail("Disabled VyOS route must be explicitly true")
    if "distance" in row and (type(row["distance"]) is not int or not 1 <= row["distance"] <= 255):
        _fail("VyOS route distance is outside 1..255")
    if "next-hop-vrf" in row:
        check_vrf_name(row["next-hop-vrf"], "next-hop VRF name")


class Projection:
    """Collect keyed interface-only IPv4 and IPv6 static route rows."""

    def __init__(self):
        self.rows: list[dict] = []
        self._index = {}

    def consume(self, vrf, kind, prefix, interface, tail) -> bool:
        if kind not in {"route", "route6"}:
            return False
        network = ip(prefix, "network", 4 if kind == "route" else 6)
        table = _table(vrf)
        check_interface(interface)
        key = (table, network, interface)
        row = self._index.get(key)
        match tail:
            case []:
                leaf, value = None, None
            case ["disable"]:
                leaf, value = "disabled", True
            case ["distance", raw] if re.fullmatch(r"[1-9][0-9]{0,2}", raw) and int(raw) <= 255:
                leaf, value = "distance", int(raw)
            case ["vrf", name]:
                check_vrf_name(name, "next-hop VRF name")
                leaf, value = "next-hop-vrf", name
            case _:
                _fail("Unsupported VyOS interface route option")
        if row is None:
            row = self._index[key] = {"table": table, "prefix": network, "interface": interface}
            self.rows.append(row)
        elif not leaf or len(row) == 3 or leaf in row:
            _fail("Duplicate or conflicting VyOS interface route")
        if leaf:
            row[leaf] = value
        return True


def validate(rows):
    if not isinstance(rows, list):
        _fail()
    seen = set()
    for row in rows:
        _check_row(row)
        key = (row["table"], row["prefix"], row["interface"])
        if key in seen:
            _fail("Duplicate or conflicting VyOS interface route")
        seen.add(key)


def lines(rows) -> list[str]:
    validate(rows)
    result = []
    for row in rows:
        table = row["table"]
        prefix = row["prefix"]
        kind = "route" if ":" not in prefix else "route6"
        scope = "" if table == "default" else f"vrf name {table} "
        base = f"set {scope}protocols static {kind} {prefix} interface {row['interface']}"
        if len(row) == 3:
            result.append(base)
        if row.get("disabled") is True:
            result.append(f"{base} disable")
        if "distance" in row:
            result.append(f"{base} distance {row['distance']}")
        if "next-hop-vrf" in row:
            result.append(f"{base} vrf {row['next-hop-vrf']}")
    return result
