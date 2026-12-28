"""Small typed policy-based-routing subset for EOS, IOS XR, and VyOS."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError
from .ospfv3 import interface_name as normalize_interface

PROFILES = {"eos", "iosxr", "vyos"}
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,62}")
_XR_IFACE = re.compile(
    r"(?:HundredGigE|TenGigE|GigabitEthernet|Bundle-Ether|BVI)[0-9]+(?:/[0-9]+){0,3}"
)
_EOS_IFACE = re.compile(r"(?:Ethernet|Port-Channel|Vlan)[0-9]+(?:/[0-9]+){0,2}")
_VYOS_IFACE = re.compile(r"(?:eth|bond|vif|vlan|lo|enp|ens)[A-Za-z0-9./_-]{0,31}")


def _fail(message="Invalid PBR configuration"):
    raise ConfigError(message)


def _name(value):
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        _fail("Invalid PBR identifier")
    return value


def _address(value, family):
    if not isinstance(value, str):
        _fail("Invalid PBR next hop")
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        _fail("Invalid PBR next hop")
    if (
        address.version != family
        or address.is_unspecified
        or address.is_multicast
        or address.is_loopback
        or address.is_link_local
        or address.is_reserved
        or "%" in value
    ):
        _fail("Invalid PBR next hop family")
    return str(address)


def _prefix(value, family):
    if not isinstance(value, str):
        _fail("Invalid PBR match prefix")
    try:
        prefix = ipaddress.ip_network(value, strict=True)
    except ValueError:
        _fail("Invalid PBR match prefix")
    if prefix.version != family:
        _fail("Invalid PBR match prefix family")
    return str(prefix)


def _iface(profile, value):
    if not isinstance(value, str):
        _fail("Invalid PBR interface")
    if profile == "eos":
        value = normalize_interface(profile, value)
    pattern = {"eos": _EOS_IFACE, "iosxr": _XR_IFACE, "vyos": _VYOS_IFACE}[profile]
    if not isinstance(value, str) or not pattern.fullmatch(value):
        _fail("Invalid PBR interface")
    return value


_EOS_CLASS = re.compile(r"(?:([1-9][0-9]{0,9}) )?class (\S+)")
_EOS_MATCH = re.compile(r"(?:([1-9][0-9]{0,9}) )?match (ip|ipv6) access-group (\S+)")


def _sequence(profile, row, previous=0):
    """Preserve explicit numbering. Implicit EOS steps advance by ten."""
    if "sequence" in row and profile != "eos":
        _fail("Rule numbering belongs to EOS PBR")
    number = row.get("sequence", previous + 10)
    if type(number) is not int or not previous < number <= 4294967295:
        _fail("Invalid or unordered EOS PBR sequence")
    return number


def _number_prefix(row):
    return f"{row['sequence']} " if "sequence" in row else ""


def validate(data, access_lists=None):
    if not isinstance(data, dict) or data.get("profile") not in PROFILES:
        _fail("Invalid PBR profile")
    profile = data["profile"]
    allowed = {
        "eos": {"profile", "class-map", "policy-map", "interface"},
        "iosxr": {"profile", "class-map", "policy-map", "interface"},
        "vyos": {"profile", "route"},
    }[profile]
    if set(data) - allowed:
        _fail("PBR data belongs to another profile")
    if profile == "vyos":
        routes = data.get("route", [])
        if not isinstance(routes, list) or not routes:
            _fail("Expected VyOS route policy")
        names = set()
        attached = set()
        for route in routes:
            if not isinstance(route, dict) or set(route) - {"name", "family", "interface", "rule"}:
                _fail("Malformed VyOS route policy")
            name = _name(route.get("name"))
            family = route.get("family")
            if family not in {"ipv4", "ipv6"} or name in names:
                _fail("Duplicate or invalid VyOS route policy")
            names.add(name)
            interfaces = route.get("interface", [])
            if (
                not isinstance(interfaces, list)
                or not interfaces
                or not all(isinstance(i, str) for i in interfaces)
            ):
                _fail("VyOS PBR requires an interface")
            if len(interfaces) != len(set(interfaces)):
                _fail("Duplicate PBR interface")
            for interface in interfaces:
                _iface(profile, interface)
                if (family, interface) in attached:
                    _fail("Duplicate ingress binding in PBR address family")
                attached.add((family, interface))
            rules = route.get("rule")
            if not isinstance(rules, list) or not rules:
                _fail("VyOS PBR requires a rule")
            seen = set()
            for rule in rules:
                if not isinstance(rule, dict) or set(rule) - {
                    "sequence",
                    "source-prefix",
                    "destination-prefix",
                    "table",
                }:
                    _fail("Malformed VyOS PBR rule")
                seq = rule.get("sequence")
                if type(seq) is not int or not 1 <= seq <= 999999 or seq in seen:
                    _fail("Invalid or duplicate PBR rule number")
                seen.add(seq)
                if (
                    not ("source-prefix" in rule or "destination-prefix" in rule)
                    or "table" not in rule
                ):
                    _fail("Incomplete VyOS PBR rule")
                for key in ("source-prefix", "destination-prefix"):
                    if (
                        key in rule
                        and _prefix(rule[key], 4 if family == "ipv4" else 6) != rule[key]
                    ):
                        _fail("Noncanonical VyOS PBR prefix")
                table = rule["table"]
                if not (table == "main" or type(table) is int and 1 <= table <= 200):
                    _fail("Invalid VyOS PBR table")
        return data

    classes = data.get("class-map", [])
    policies = data.get("policy-map", [])
    bindings = data.get("interface", [])
    if not all(isinstance(rows, list) for rows in (classes, policies, bindings)):
        _fail("Malformed PBR collections")
    class_names = set()
    class_families = {}
    for row in classes:
        if not isinstance(row, dict) or set(row) - {"sequence"} != {
            "name",
            "family",
            "acl",
            "match-mode",
        }:
            _fail("Malformed PBR class map")
        _sequence(profile, row)
        name = _name(row["name"])
        if (
            name in class_names
            or row["family"] not in {"ipv4", "ipv6"}
            or row["match-mode"] not in {"match-any", "match-all"}
        ):
            _fail("Duplicate or invalid PBR class map")
        class_names.add(name)
        class_families[name] = row["family"]
        _name(row["acl"])
    if access_lists is not None:
        if (
            not isinstance(access_lists, dict)
            or set(access_lists) != {"cli-acl"}
            or not isinstance(access_lists["cli-acl"], list)
        ):
            _fail("Malformed typed ACL data")
        acl_index = {
            (row.get("platform"), row.get("family"), row.get("name"))
            for row in access_lists["cli-acl"]
            if isinstance(row, dict)
        }
        for row in classes:
            if (profile, row["family"], row["acl"]) not in acl_index:
                _fail("Unresolved PBR ACL reference")
    policy_names = set()
    for policy in policies:
        if not isinstance(policy, dict) or set(policy) != {"name", "class"}:
            _fail("Malformed PBR policy map")
        name = _name(policy["name"])
        if name in policy_names:
            _fail("Duplicate PBR policy map")
        policy_names.add(name)
        rows = policy["class"]
        if not isinstance(rows, list) or not rows:
            _fail("Empty PBR policy map")
        seen = set()
        previous = 0
        for row in rows:
            if not isinstance(row, dict) or set(row) - {"sequence"} != {"name", "action", "value"}:
                _fail("Malformed PBR policy class")
            previous = _sequence(profile, row, previous)
            class_name = _name(row["name"])
            if (
                class_name in seen
                or class_name not in class_names
                and class_name != "class-default"
            ):
                _fail("Unresolved or duplicate PBR class")
            seen.add(class_name)
            if row["action"] == "nexthop":
                if not isinstance(row["value"], str):
                    _fail("Invalid PBR next hop")
                family = 4 if ":" not in row["value"] else 6
                if _address(row["value"], family) != row["value"]:
                    _fail("Noncanonical PBR next hop")
                if (
                    class_name != "class-default"
                    and (4 if class_families[class_name] == "ipv4" else 6) != family
                ):
                    _fail("PBR next hop and classifier families differ")
            elif row["action"] == "transmit" and row["value"] == "transmit":
                if profile != "iosxr" or class_name != "class-default" or row != rows[-1]:
                    _fail("Unsupported PBR action")
            else:
                _fail("Unsupported PBR action")
    seen_bindings = set()
    bound_interfaces = set()
    for row in bindings:
        if not isinstance(row, dict) or set(row) != {"name", "policy"}:
            _fail("Malformed PBR interface binding")
        name, policy = _iface(profile, row["name"]), _name(row["policy"])
        if (
            (name, policy) in seen_bindings
            or name in bound_interfaces
            or policy not in policy_names
        ):
            _fail("Duplicate or unresolved PBR binding")
        seen_bindings.add((name, policy))
        bound_interfaces.add(name)
    if not classes or not policies:
        _fail("PBR policy requires class and policy maps")
    return data


class Projection:
    def __init__(self, profile):
        if profile not in PROFILES:
            _fail("Unsupported PBR profile")
        self.profile = profile
        self.config = {"profile": profile}

    def _classes(self):
        return self.config.setdefault("class-map", [])

    def _policies(self):
        return self.config.setdefault("policy-map", [])

    def _class_row(self, name, match_mode, family=None, acl=None):
        rows = self._classes()
        row = next((item for item in rows if item["name"] == name), None)
        if row is None:
            row = {"name": name, "family": family, "acl": acl, "match-mode": match_mode}
            rows.append(row)
        elif family is not None:
            if row["family"] is None and row["acl"] is None:
                row.update(family=family, acl=acl)
            else:
                _fail("Duplicate or conflicting PBR class match")
            if row["match-mode"] != match_mode:
                _fail("Conflicting PBR class match mode")
        return row

    def _policy_row(self, name):
        rows = self._policies()
        row = next((item for item in rows if item["name"] == name), None)
        if row is None:
            row = {"name": name, "class": []}
            rows.append(row)
        return row

    def _attach(self, name, policy):
        rows = self.config.setdefault("interface", [])
        row = {"name": _iface(self.profile, name), "policy": _name(policy)}
        if row in rows or any(r["name"] == row["name"] for r in rows):
            _fail("Duplicate PBR interface attachment")
        rows.append(row)

    def consume(self, stmt):
        line, parents = stmt.command, stmt.parents
        if self.profile == "vyos":
            return self._vyos(stmt.fields)
        if self.profile == "eos":
            if not parents:
                if m := re.fullmatch(r"class-map type pbr (match-any|match-all) (\S+)", line):
                    name = _name(m[2])
                    if any(r["name"] == name for r in self._classes()):
                        _fail("Duplicate PBR class map")
                    self._class_row(name, m[1])
                    return True
                if m := re.fullmatch(r"policy-map type pbr (\S+)", line):
                    name = _name(m[1])
                    if any(r["name"] == name for r in self._policies()):
                        _fail("Duplicate PBR policy map")
                    self._policy_row(name)
                    return True
            if len(parents) == 1 and parents[0].startswith("class-map type pbr "):
                header = re.fullmatch(r"class-map type pbr (match-any|match-all) (\S+)", parents[0])
                if not header:
                    _fail("Malformed PBR class map scope")
                if m := _EOS_MATCH.fullmatch(line):
                    family = "ipv4" if m[2] == "ip" else "ipv6"
                    row = self._class_row(_name(header[2]), header[1], family, _name(m[3]))
                    if m[1]:
                        row["sequence"] = int(m[1])
                    return True
                if line.startswith("match "):
                    _fail("Unsupported EOS PBR match form")
            if len(parents) == 1 and (m := re.fullmatch(r"policy-map type pbr (\S+)", parents[0])):
                policy = self._policy_row(_name(m[1]))
                if c := _EOS_CLASS.fullmatch(line):
                    name = _name(c[2])
                    if any(r["name"] == name for r in policy["class"]):
                        _fail("Duplicate PBR policy class")
                    row = {"name": name, "action": None, "value": None}
                    if c[1]:
                        row["sequence"] = int(c[1])
                    policy["class"].append(row)
                    return True
            if (
                len(parents) == 2
                and parents[0].startswith("policy-map type pbr ")
                and (c := _EOS_CLASS.fullmatch(parents[1]))
            ):
                policy = self._policy_row(parents[0].split()[-1])
                name = c[2]
                row = next((x for x in policy["class"] if x["name"] == name), None)
                if row is None or row.get("sequence") != (int(c[1]) if c[1] else None):
                    _fail("Orphan PBR policy class")
                if m := re.fullmatch(r"set nexthop ([^ ]+)", line):
                    if row["action"] is not None:
                        _fail("Duplicate PBR action")
                    address = _address(m[1], 4 if ":" not in m[1] else 6)
                    row.update(action="nexthop", value=address)
                    return True
                if line.startswith("set "):
                    _fail("Unsupported EOS PBR action")
            if len(parents) == 1 and parents[0].startswith("interface "):
                m = re.fullmatch(r"service-policy type pbr input (\S+)", line)
                if m:
                    self._attach(parents[0][10:], m[1])
                    return True
                if line.startswith("service-policy type pbr "):
                    _fail("Unsupported EOS PBR direction")
            return False

        # IOS XR selected ACL classifier, redirect next hop, and transmit default.
        if not parents:
            if m := re.fullmatch(r"class-map type traffic (match-any|match-all) (\S+)", line):
                name = _name(m[2])
                if any(r["name"] == name for r in self._classes()):
                    _fail("Duplicate PBR class map")
                self._class_row(name, m[1])
                return True
            if m := re.fullmatch(r"policy-map type pbr (\S+)", line):
                name = _name(m[1])
                if any(r["name"] == name for r in self._policies()):
                    _fail("Duplicate PBR policy map")
                self._policy_row(name)
                return True
        if (
            self.profile == "iosxr"
            and len(parents) == 1
            and parents[0].startswith("class-map type traffic match-")
        ):
            header = re.fullmatch(r"class-map type traffic (match-any|match-all) (\S+)", parents[0])
            if not header:
                _fail("Malformed IOS XR PBR class map")
            class_name = _name(header[2])
            if m := re.fullmatch(r"match access-group (ipv4|ipv6) (\S+)", line):
                self._class_row(class_name, header[1], m[1], _name(m[2]))
                return True
            if line.startswith("match "):
                _fail("Unsupported IOS XR PBR match form")
            if line == "end-class-map":
                return True
        policy_parent = next((p for p in parents if p.startswith("policy-map type pbr ")), None)
        if self.profile == "iosxr" and policy_parent and len(parents) == 1:
            policy_name = _name(policy_parent.split()[-1])
            if m := re.fullmatch(r"class type traffic (\S+)", line):
                name = m[1]
                if name != "class-default":
                    _name(name)
                policy = self._policy_row(policy_name)
                if any(r["name"] == name for r in policy["class"]):
                    _fail("Duplicate PBR policy class")
                policy["class"].append({"name": name, "action": None, "value": None})
                return True
            if line == "end-policy-map":
                return True
        if self.profile == "iosxr" and policy_parent and len(parents) >= 2:
            policy = self._policy_row(_name(policy_parent.split()[-1]))
            class_parent = next((p for p in parents if p.startswith("class type traffic ")), None)
            if class_parent is None:
                return False
            class_name = class_parent.removeprefix("class type traffic ")
            row = next((r for r in policy["class"] if r["name"] == class_name), None)
            if row is None:
                _fail("Orphan IOS XR PBR policy class")
            if m := re.fullmatch(r"redirect (ipv4|ipv6) nexthop (\S+)", line):
                if row["action"] is not None:
                    _fail("Duplicate PBR action")
                row.update(action="nexthop", value=_address(m[2], 4 if m[1] == "ipv4" else 6))
                return True
            if line == "transmit":
                if row["name"] != "class-default" or row["action"] is not None:
                    _fail("Unsupported IOS XR transmit action")
                row.update(action="transmit", value="transmit")
                return True
            if line.startswith(("redirect ", "drop", "set ")):
                _fail("Unsupported IOS XR PBR action")
        if len(parents) == 1 and parents[0].startswith("interface "):
            if m := re.fullmatch(r"service-policy type pbr input (\S+)", line):
                self._attach(parents[0][10:], m[1])
                return True
            if line.startswith("service-policy type pbr "):
                _fail("Unsupported IOS XR PBR direction")
        return False

    def _vyos(self, fields):
        if (
            not isinstance(fields, (tuple, list))
            or len(fields) < 5
            or fields[0] != "set"
            or fields[1] != "policy"
        ):
            return False
        if fields[2] not in {"route", "route6"}:
            return False
        kind, name = fields[2], _name(fields[3])
        family = "ipv4" if kind == "route" else "ipv6"
        routes = self.config.setdefault("route", [])
        route = next((row for row in routes if row["name"] == name), None)
        if route is None:
            route = {"name": name, "family": family, "interface": [], "rule": []}
            routes.append(route)
        elif route["family"] != family:
            _fail("PBR route family conflict")
        tail = tuple(fields[4:])
        if len(tail) == 2 and tail[0] == "interface":
            interface = _iface("vyos", tail[1])
            if interface in route["interface"]:
                _fail("Duplicate PBR interface")
            route["interface"].append(interface)
            return True
        if len(tail) < 4 or tail[0] != "rule" or not re.fullmatch(r"[1-9][0-9]{0,5}", tail[1]):
            return False
        sequence = int(tail[1])
        rules = route["rule"]
        row = next((item for item in rules if item["sequence"] == sequence), None)
        if row is None:
            row = {"sequence": sequence}
            rules.append(row)
        leaf = tail[2:]
        if len(leaf) == 3 and leaf[:2] in (("source", "address"), ("destination", "address")):
            key = "source-prefix" if leaf[0] == "source" else "destination-prefix"
            value = _prefix(leaf[2], 4 if family == "ipv4" else 6)
        elif len(leaf) == 2 and leaf[0:1] == ("set",) and leaf[1] in {"table", "vrf"}:
            _fail("PBR set action requires an explicit value")
        elif len(leaf) == 3 and leaf[0:2] == ("set", "table"):
            key = "table"
            value = (
                "main"
                if leaf[2] == "main"
                else int(leaf[2])
                if re.fullmatch(r"[1-9][0-9]{0,2}", leaf[2])
                else None
            )
            if value is None or type(value) is int and value > 200:
                _fail("Invalid VyOS PBR table")
        else:
            _fail("Unsupported VyOS PBR rule leaf")
        if key in row:
            _fail("Duplicate VyOS PBR rule field")
        row[key] = value
        return True

    def data(self):
        if (
            not self.config.get("class-map")
            and not self.config.get("policy-map")
            and not self.config.get("route")
        ):
            return None
        return validate(self.config)


def render(profile, data):
    if profile not in PROFILES or not isinstance(data, dict) or data.get("profile") != profile:
        _fail("PBR profile mismatch")
    cfg = validate(data)
    lines = []
    if profile == "vyos":
        for route in cfg["route"]:
            root = (
                f"set policy {'route' if route['family'] == 'ipv4' else 'route6'} {route['name']}"
            )
            for rule in sorted(route["rule"], key=lambda r: r["sequence"]):
                base = f"{root} rule {rule['sequence']}"
                for key in ("source-prefix", "destination-prefix"):
                    if key in rule:
                        kind = "source" if key == "source-prefix" else "destination"
                        lines.append(f"{base} {kind} address {rule[key]}")
                lines.append(f"{base} set table {rule['table']}")
            for interface in route["interface"]:
                lines.append(f"{root} interface {interface}")
        return "\n".join(lines) + "\n"
    for row in cfg["class-map"]:
        if profile == "eos":
            lines.extend(
                [
                    f"class-map type pbr {row['match-mode']} {row['name']}",
                    f"   {_number_prefix(row)}match {'ip' if row['family'] == 'ipv4' else 'ipv6'} access-group {row['acl']}",
                ]
            )
        else:
            lines.extend(
                [
                    f"class-map type traffic {row['match-mode']} {row['name']}",
                    f" match access-group {row['family']} {row['acl']}",
                    " end-class-map",
                ]
            )
    for policy in cfg["policy-map"]:
        lines.append(f"policy-map type pbr {policy['name']}")
        for row in policy["class"]:
            if profile == "eos":
                lines.extend(
                    [
                        f"   {_number_prefix(row)}class {row['name']}",
                        f"      set nexthop {row['value']}",
                    ]
                )
            else:
                lines.append(f" class type traffic {row['name']}")
                if row["action"] == "nexthop":
                    family = "ipv6" if ":" in row["value"] else "ipv4"
                    lines.append(f"  redirect {family} nexthop {row['value']}")
                else:
                    lines.append("  transmit")
        if profile == "iosxr":
            lines.append(" end-policy-map")
    return "\n".join(lines) + ("\n" if lines else "")


def interface_lines(profile, name, data):
    if profile not in PROFILES or not isinstance(data, dict) or data.get("profile") != profile:
        _fail("PBR profile mismatch")
    cfg = validate(data)
    name = _iface(profile, name)
    if profile == "vyos":
        return []
    return [
        f"service-policy type pbr input {row['policy']}"
        for row in cfg.get("interface", [])
        if row["name"] == name
    ]


def interface_names(data):
    cfg = validate(data)
    if cfg["profile"] == "vyos":
        return {name for route in cfg["route"] for name in route["interface"]}
    return {row["name"] for row in cfg.get("interface", [])}
