"""Classic IOS campus fabric. EID families share an IPv4 locator underlay."""

from __future__ import annotations

import re
from ipaddress import ip_address, ip_interface, ip_network

from .model import ConfigError, ip

PROFILES = {"ios"}
_ROUTER = "router lisp"
_FAMILY = "lisp-address-family"
_FLAGS = ("sgt", "proxy-etr", "map-server", "map-resolver")
_PORT = r"(?:Fast|Gigabit|TenGigabit|FortyGigabit|HundredGigabit)?Ethernet[0-9]+(?:/[0-9]+)+"


def _fail():
    raise ConfigError("Invalid or unsupported IOS campus VXLAN configuration")


def _locator(value):
    ip(value, family=4)
    address = ip_address(value)
    if (
        address.is_multicast
        or address.is_loopback
        or address.is_link_local
        or address.is_reserved
        or int(address) < 2**24
    ):
        _fail()


def _pool(value):
    if ip(value, kind="network") != value:
        _fail()
    network = ip_network(value)
    if network.is_multicast or network.is_link_local or network.is_loopback:
        _fail()


def validate(data):
    """Check native restrictions in addition to YANG list keys, ranges and mandatory leaves."""
    if not data.keys() - {"profile", "encapsulation", "campus-source"}:
        _fail()
    if any(values == [] for values in data.values()):
        _fail()
    for source in data.get("campus-source", []):
        if not re.fullmatch(_PORT, source["name"]) or not re.fullmatch(
            r"Loopback[0-9]+", source["source-locator"]
        ):
            _fail()
    for group in data.get("lisp-locator-set", []):
        for locator in group["campus-locator"]:
            _locator(locator["address"])
            if type(locator["priority"]) is not int or type(locator["weight"]) is not int:
                _fail()
    for table in data.get("lisp-eid-table", []):
        if type(table["instance-id"]) is not int:
            _fail()
        for prefix in table["map-request-prefix"]:
            _pool(prefix)
    for site in data.get("campus-site", []):
        for item in site["campus-eid-prefix"]:
            if type(item["instance-id"]) is not int:
                _fail()
            _pool(item["prefix"])
    for row in data.get(_FAMILY, []):
        if len(row) == 1 or row.get("itr-map-resolver") == []:
            _fail()
        if "proxy-itr" in row:
            _locator(row["proxy-itr"])
        for resolver in row.get("itr-map-resolver", []):
            _locator(resolver)


def validate_device(data, device):
    ports = {
        row["name"]: row["config"] for row in device.get("interfaces", {}).get("interface", [])
    }
    for source in data.get("campus-source", []):
        port = ports.get(source["name"])
        if (
            port is None
            or port.get("routed") is False
            or port.keys() & {"vrf", "mode", "access-vlan", "native-vlan", "trunk-vlans"}
        ):
            _fail()


class Projection:
    """Claim a single router lisp stanza only if it explicitly selects VXLAN."""

    def __init__(self, profile):
        self.active = False
        self.seen = False
        self.fabric = {"profile": profile}
        self.sections = {}
        self.families = {}

    def prepare(self, statements):
        self.active = any(
            s.parents == (_ROUTER,) and s.command == "encapsulation vxlan" for s in statements
        )

    def consume(self, statement):
        if not self.active:
            return False
        line, parents = statement.command, statement.parents
        if not parents and line == _ROUTER:
            if self.seen:
                _fail()
            self.seen = True
            return True
        if len(parents) == 1 and parents[0].startswith("interface "):
            if match := re.fullmatch(r"ip lisp source-locator (\S+)", line):
                self.fabric.setdefault("campus-source", []).append(
                    {"name": parents[0].split(" ", 1)[1], "source-locator": match[1]}
                )
                return True
        if not parents or parents[0] != _ROUTER:
            return False
        if not self.seen or len(parents) > 2:
            _fail()
        if len(parents) == 2:
            self._child(parents[1], line)
        elif line == "encapsulation vxlan" and "encapsulation" not in self.fabric:
            self.fabric["encapsulation"] = "vxlan"
        elif match := re.fullmatch(r"locator-set (\S+)", line):
            self._section(line, "lisp-locator-set", {"name": match[1]})
        elif match := re.fullmatch(
            r"eid-table (?:default|vrf (\S+)) instance-id ([0-9]{1,8})", line
        ):
            if match[1] == "default":
                _fail()
            self._section(
                line,
                "lisp-eid-table",
                {"table": match[1] or "default", "instance-id": int(match[2])},
            )
        elif match := re.fullmatch(r"site (\S+)", line):
            self._section(line, "campus-site", {"name": match[1]})
        elif match := re.fullmatch(r"(ipv4|ipv6) (.+)", line):
            self._family(*match.groups())
        else:
            _fail()
        return True

    def _section(self, line, key, row):
        if line in self.sections:
            _fail()
        self.sections[line] = row
        self.fabric.setdefault(key, []).append(row)

    def _child(self, parent, line):
        row = self.sections.get(parent)
        if row is None:
            _fail()
        if parent.startswith("locator-set ") and (
            match := re.fullmatch(r"(\S+) priority ([0-9]{1,3}) weight ([0-9]{1,3})", line)
        ):
            row.setdefault("campus-locator", []).append(
                {"address": match[1], "priority": int(match[2]), "weight": int(match[3])}
            )
        elif parent.startswith("eid-table ") and (
            match := re.fullmatch(r"map-cache (\S+) map-request", line)
        ):
            row.setdefault("map-request-prefix", []).append(match[1])
        elif parent.startswith("site ") and (
            match := re.fullmatch(
                r"eid-prefix (?:instance-id ([0-9]{1,8}) )?(\S+)( accept-more-specifics)?", line
            )
        ):
            item = {"instance-id": int(match[1] or 0), "prefix": match[2]}
            if match[3]:
                item["accept-more-specifics"] = True
            row.setdefault("campus-eid-prefix", []).append(item)
        else:
            _fail()

    def _family(self, afi, command):
        row = self.families.setdefault(afi, {"afi": afi})
        if command in _FLAGS and command not in row:
            row[command] = True
        elif (match := re.fullmatch(r"proxy-itr (\S+)", command)) and "proxy-itr" not in row:
            row["proxy-itr"] = match[1]
        elif match := re.fullmatch(r"itr map-resolver (\S+)", command):
            row.setdefault("itr-map-resolver", []).append(match[1])
        else:
            _fail()

    def data(self):
        if not self.active:
            return None
        if self.families:
            self.fabric[_FAMILY] = list(self.families.values())
        return self.fabric


def global_loopbacks(interfaces):
    """Return IPv4 underlay addresses, excluding VRF and disabled loopbacks."""
    return {
        row["name"]: {
            str(ip_interface(value).ip)
            for value in row["config"].get("address", [])
            if ip_interface(value).version == 4
        }
        for row in interfaces
        if row["name"].startswith("Loopback")
        and "vrf" not in row["config"]
        and row["config"].get("enabled", True)
    }


def references(data, interfaces, vrfs, ref):
    loopbacks = global_loopbacks(interfaces)
    local = set().union(*loopbacks.values())
    for index, table in enumerate(data.get("lisp-eid-table", []), 1):
        if table["table"] != "default":
            ref("ios-campus-vrf", index, table["table"] in vrfs)
    for index, source in enumerate(data.get("campus-source", []), 1):
        ref("ios-campus-source-locator", index, bool(loopbacks.get(source["source-locator"])))
    for index, group in enumerate(data.get("lisp-locator-set", []), 1):
        for locator in group["campus-locator"]:
            ref("ios-campus-local-locator", index, locator["address"] in local)
    for index, row in enumerate(data.get(_FAMILY, []), 1):
        if "proxy-itr" in row:
            ref("ios-campus-proxy-itr", index, row["proxy-itr"] in local)


def render_definitions(profile, data):
    # The router stanza follows the VRFs and interfaces it references.
    return ""


def interface_commands(profile, data):
    return {
        row["name"]: ["ip lisp source-locator " + row["source-locator"]]
        for row in data.get("campus-source", [])
    }


def render(profile, data):
    lines = [_ROUTER, " encapsulation vxlan"]
    for group in data.get("lisp-locator-set", []):
        lines.append(" locator-set " + group["name"])
        for member in group["campus-locator"]:
            lines.append("  {address} priority {priority} weight {weight}".format(**member))
        lines.append(" exit")
    for table in data.get("lisp-eid-table", []):
        scope = table["table"]
        if scope != "default":
            scope = "vrf " + scope
        lines.append(f" eid-table {scope} instance-id {table['instance-id']}")
        lines.extend(f"  map-cache {pool} map-request" for pool in table["map-request-prefix"])
        lines.append(" exit")
    for site in data.get("campus-site", []):
        lines.append(" site " + site["name"])
        for item in site["campus-eid-prefix"]:
            iid = item["instance-id"]
            scope = f"instance-id {iid} " if iid else ""
            more = " accept-more-specifics" if item.get("accept-more-specifics") else ""
            lines.append(f"  eid-prefix {scope}{item['prefix']}{more}")
        lines.append(" exit")
    for row in data.get(_FAMILY, []):
        prefix = f" {row['afi']} "
        lines.extend(prefix + key for key in _FLAGS if row.get(key))
        if "proxy-itr" in row:
            lines.append(prefix + "proxy-itr " + row["proxy-itr"])
        lines.extend(
            prefix + "itr map-resolver " + addr for addr in row.get("itr-map-resolver", [])
        )
    return "\n".join(lines) + "\n"
