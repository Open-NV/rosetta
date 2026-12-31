"""ASR 9000 IOS XR LISP fragments. Keep global and per-EID settings separate."""

from __future__ import annotations

import re
from ipaddress import ip_address, ip_network

from .model import ConfigError

PROFILES = {"iosxr"}
_ROOT = "router lisp"
_AF = "lisp-address-family"
_TABLES = "lisp-eid-table"
_SETS = "lisp-locator-set"
_MAPPINGS = "lisp-database-mapping"
_DISTRIBUTE = "map-server rloc members distribute"
_FILTER = "decapsulation filter rloc source member locator-set"
_MODIFY = "map-server rloc members modify-discovered"


def _reject():
    raise ConfigError("Invalid or unsupported IOS XR LISP configuration")


def _number(value, maximum):
    if type(value) is not int or not 0 <= value <= maximum:
        _reject()


def _name(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}", value):
        _reject()


def _address(value, *, ipv4=False):
    if not isinstance(value, str) or "%" in value:
        _reject()
    try:
        address = ip_address(value)
    except ValueError:
        raise ConfigError("Invalid IOS XR LISP address") from None
    if (
        (ipv4 and address.version != 4)
        or address.is_multicast
        or address.is_unspecified
        or address.is_loopback
        or address.is_link_local
        or address.is_reserved
        or (address.version == 4 and int(address) < 2**24)
        or (address.version == 6 and address.ipv4_mapped)
    ):
        _reject()
    return str(address)


def _prefix(value):
    if not isinstance(value, str):
        _reject()
    try:
        net = ip_network(value)
    except ValueError:
        raise ConfigError("Invalid IOS XR LISP EID prefix") from None
    if net.version != 4 or str(net) != value:
        _reject()


def _items(parent, key):
    if key not in parent:
        return ()
    rows = parent[key]
    if not isinstance(rows, list) or not rows:
        _reject()
    return rows


def _literals(parent, key):
    seen = set()
    for value in _items(parent, key):
        if key == "map-request-prefix":
            _prefix(value)
        elif _address(value) != value:
            _reject()
        if value in seen:
            _reject()
        seen.add(value)


def _families(parent, *, scoped):
    seen = set()
    fields = {"afi", "etr", "map-resolver"}
    if scoped:
        fields.update({"itr", "map-request-prefix", _MAPPINGS})
    else:
        fields.update({"proxy-itr", "proxy-etr"})
    for row in _items(parent, _AF):
        if not isinstance(row, dict) or set(row) - fields:
            _reject()
        afi = row.get("afi")
        if afi not in ("ipv4", "ipv6") or afi in seen:
            _reject()
        seen.add(afi)
        for role in ("etr", "itr", "proxy-etr"):
            if role in row and row[role] is not True:
                _reject()
        if "proxy-itr" in row and _address(row["proxy-itr"], ipv4=True) != row["proxy-itr"]:
            _reject()
        _literals(row, "map-resolver")
        # The ASR 9000 example places these IPv4 entries in an EID table.
        if afi != "ipv4" and ("map-request-prefix" in row or _MAPPINGS in row):
            _reject()
        _literals(row, "map-request-prefix")
        keys = set()
        for mapping in _items(row, _MAPPINGS):
            if not isinstance(mapping, dict) or set(mapping) != {
                "prefix",
                "locator",
                "priority",
                "weight",
            }:
                _reject()
            _prefix(mapping["prefix"])
            locator = _address(mapping["locator"], ipv4=True)
            key = (mapping["prefix"], locator)
            if locator != mapping["locator"] or key in keys:
                _reject()
            keys.add(key)
            _number(mapping["priority"], 255)
            _number(mapping["weight"], 100)


def validate(data):
    if (
        not isinstance(data, dict)
        or data.get("profile") != "iosxr"
        or len(data) < 2
        or set(data) - {"profile", _AF, _TABLES, _SETS, "distribute", "default-locator-table"}
    ):
        _reject()
    for flag in ("distribute", "default-locator-table"):
        if flag in data and data[flag] is not True:
            _reject()
    _families(data, scoped=False)
    names = set()
    for row in _items(data, _SETS):
        if not isinstance(row, dict) or set(row) != {"name", "locator"}:
            _reject()
        _name(row["name"])
        if row["name"] in names:
            _reject()
        names.add(row["name"])
        _literals(row, "locator")
    tables, ids = set(), set()
    for row in _items(data, _TABLES):
        if not isinstance(row, dict) or set(row) - {
            "table",
            "instance-id",
            _AF,
            "source-locator-set",
            "modify-discovered",
        }:
            _reject()
        _name(row.get("table"))
        _number(row.get("instance-id"), 16777215)
        if row["table"] in tables or row["instance-id"] in ids:
            _reject()
        tables.add(row["table"])
        ids.add(row["instance-id"])
        _families(row, scoped=True)
        if "source-locator-set" in row:
            _name(row["source-locator-set"])
        if "modify-discovered" in row:
            mod = row["modify-discovered"]
            if (
                not isinstance(mod, dict)
                or set(mod) != {"action", "locator-set"}
                or mod["action"] not in ("add", "override")
            ):
                _reject()
            _name(mod["locator-set"])


def _once(row, key, value):
    if key in row:
        _reject()
    row[key] = value


def _family_command(row, line):
    if line in ("itr", "etr", "proxy-etr"):
        _once(row, line, True)
    elif match := re.fullmatch(r"proxy-itr (\S+)", line):
        _once(row, "proxy-itr", _address(match[1], ipv4=True))
    elif match := re.fullmatch(r"itr map-resolver (\S+)", line):
        row.setdefault("map-resolver", []).append(_address(match[1]))
    elif match := re.fullmatch(r"map-cache (\S+) map-request", line):
        row.setdefault("map-request-prefix", []).append(match[1])
    elif match := re.fullmatch(
        r"database-mapping (\S+) (\S+) priority ([0-9]{1,3}) weight ([0-9]{1,3})", line
    ):
        row.setdefault(_MAPPINGS, []).append(
            {
                "prefix": match[1],
                "locator": _address(match[2], ipv4=True),
                "priority": int(match[3]),
                "weight": int(match[4]),
            }
        )
    else:
        _reject()


class Projection:
    def __init__(self, profile):
        if profile != "iosxr":
            _reject()
        self.root = {"profile": profile}
        self.scopes = {}

    def consume(self, statement):
        line, parents = statement.command, statement.parents
        if not parents and line == _ROOT:
            _once(self.scopes, (_ROOT,), self.root)
            return True
        if not parents or parents[0] != _ROOT:
            return False
        parent = self.scopes.get(parents)
        if parent is None:
            _reject()
        if "afi" in parent:
            _family_command(parent, line)
        elif "locator" in parent:
            parent["locator"].append(_address(line))
        elif match := re.fullmatch(r"address-family (ipv4|ipv6) unicast", line):
            self._child(parent, parents, line, _AF, {"afi": match[1]})
        elif parent is self.root:
            if line == _DISTRIBUTE:
                _once(parent, "distribute", True)
            elif line == "locator-table default":
                _once(parent, "default-locator-table", True)
            elif match := re.fullmatch(r"locator-set (\S+)", line):
                self._child(parent, parents, line, _SETS, {"name": match[1], "locator": []})
            elif match := re.fullmatch(
                r"eid-table (?:default|vrf (\S+)) instance-id ([0-9]{1,8})", line
            ):
                if match[1] == "default":
                    _reject()
                self._child(
                    parent,
                    parents,
                    line,
                    _TABLES,
                    {"table": match[1] or "default", "instance-id": int(match[2])},
                )
            else:
                _reject()
        elif match := re.fullmatch(_FILTER + r" (\S+)", line):
            _once(parent, "source-locator-set", match[1])
        elif match := re.fullmatch(_MODIFY + r" (add|override) locator-set (\S+)", line):
            _once(parent, "modify-discovered", {"action": match[1], "locator-set": match[2]})
        else:
            _reject()
        return True

    def _child(self, parent, parents, line, field, child):
        _once(self.scopes, (*parents, line), child)
        parent.setdefault(field, []).append(child)

    def data(self):
        if not self.scopes:
            return None
        validate(self.root)
        return self.root


def _render_families(parent, indent):
    for row in parent.get(_AF, []):
        yield f"{indent}address-family {row['afi']} unicast"
        if row.get("etr"):
            yield indent + " etr"
        for addr in row.get("map-resolver", []):
            yield f"{indent} itr map-resolver {addr}"
        if row.get("itr"):
            yield indent + " itr"
        if "proxy-itr" in row:
            yield f"{indent} proxy-itr {row['proxy-itr']}"
        if row.get("proxy-etr"):
            yield indent + " proxy-etr"
        for prefix in row.get("map-request-prefix", []):
            yield f"{indent} map-cache {prefix} map-request"
        for entry in row.get(_MAPPINGS, []):
            yield (
                f"{indent} database-mapping {entry['prefix']} {entry['locator']}"
                f" priority {entry['priority']} weight {entry['weight']}"
            )
        yield indent + "!"


def render(profile, data):
    if profile != "iosxr":
        _reject()
    validate(data)
    lines = [_ROOT, *_render_families(data, " ")]
    for row in data.get(_SETS, []):
        lines.append(" locator-set " + row["name"])
        lines.extend("  " + address for address in row["locator"])
        lines.append(" !")
    for row in data.get(_TABLES, []):
        table = "default" if row["table"] == "default" else "vrf " + row["table"]
        lines.append(f" eid-table {table} instance-id {row['instance-id']}")
        lines.extend(_render_families(row, "  "))
        if "source-locator-set" in row:
            lines.append(f"  {_FILTER} {row['source-locator-set']}")
        if mod := row.get("modify-discovered"):
            lines.append(f"  {_MODIFY} {mod['action']} locator-set {mod['locator-set']}")
        lines.append(" !")
    if data.get("distribute"):
        lines.append(" " + _DISTRIBUTE)
    if data.get("default-locator-table"):
        lines.append(" locator-table default")
    return "\n".join([*lines, "!", ""])
