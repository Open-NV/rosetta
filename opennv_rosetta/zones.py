"""Conservative IOS, IOS XE, and managed IOS XE ZBF projection."""

from __future__ import annotations

import re

from .acl import number_class
from .model import ConfigError
from .sdwan import is_service_vpn

KEY = "cisco-zones"
PROFILES = {"ios", "iosxe", "iosxe_sdwan"}
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,62}")
# The base list comes from the IOS XE 17 guide. The XE 16.9 application-aware
# firewall example separately demonstrates HTTPS.
PROTOCOLS = {
    "ftp",
    "h323",
    "rtsp",
    "sccp",
    "sip",
    "tftp",
    "rcmd",
    "ldap",
    "http",
    "dns",
    "smtp",
    "pop3",
    "imap",
    "sunrpc",
    "pptp",
    "tcp",
    "udp",
    "icmp",
}


def _supported(profile, protocol):
    return protocol in PROTOCOLS or (profile == "iosxe" and protocol == "https")


def _need(ok, message="Invalid or unsupported zone firewall configuration"):
    if not ok:
        raise ConfigError(message)


def _name(value):
    _need(
        isinstance(value, str) and NAME.fullmatch(value) is not None, "Invalid firewall object name"
    )
    return value


def _add_match(row, profile, line):
    # Keep the existing protocol-only representation until a different
    # criterion appears. A mixed list preserves the order of all matches.
    if m := re.fullmatch(r"match protocol ([a-z0-9-]+)", line):
        _need(_supported(profile, m[1]), "Unsupported inspect protocol")
        if "protocol" in row:
            row["protocol"].append(m[1])
            return
        criterion = {"protocol": m[1]}
    elif profile == "iosxe" and (m := re.fullmatch(r"match access-group name (\S+)", line)):
        criterion = {"acl-name": _name(m[1])}
    elif profile == "iosxe" and (m := re.fullmatch(r"match access-group ([1-9][0-9]{0,3})", line)):
        criterion = {"acl-number": int(m[1])}
    elif profile == "iosxe" and (m := re.fullmatch(r"match class-map (\S+)", line)):
        criterion = {"class-map": _name(m[1])}
    else:
        raise ConfigError("Unsupported firewall class criterion")
    if "protocol" in row:
        row["match-entry"] = [
            {"position": index, "protocol": token}
            for index, token in enumerate(row.pop("protocol"), 1)
        ]
    entries = row["match-entry"]
    entries.append({"position": len(entries) + 1, **criterion})


def _class_protocols(profile, row, previous):
    """Validate each match and propagate nested application restrictions."""
    if "protocol" in row:
        _need(set(row) == {"name", "match", "protocol"})
        tokens = row["protocol"]
        _need(isinstance(tokens, list) and tokens)
        _need(all(isinstance(p, str) and _supported(profile, p) for p in tokens))
        _need(len(tokens) == len(set(tokens)), "Duplicate protocol match")
        return set(tokens)
    _need(profile == "iosxe" and set(row) == {"name", "match", "match-entry"})
    entries = row["match-entry"]
    _need(isinstance(entries, list) and entries)
    seen, protocols = set(), set()
    for index, entry in enumerate(entries, 1):
        _need(
            isinstance(entry, dict)
            and len(entry) == 2
            and type(entry.get("position")) is int
            and entry["position"] == index,
            "Expected consecutive firewall match positions",
        )
        key = next(k for k in entry if k != "position")
        value = entry[key]
        if key == "protocol":
            _need(isinstance(value, str) and _supported(profile, value))
            protocols.add(value)
        elif key == "acl-name":
            _name(value)
        elif key == "acl-number":
            _need(type(value) is int)
            number_class(str(value))
        elif key == "class-map":
            _need(_name(value) in previous, "Nested firewall class must already be declared")
            protocols.update(previous[value])
        else:
            raise ConfigError("Unknown firewall match")
        _need((key, value) not in seen, "Duplicate firewall match")
        seen.add((key, value))
    _need(any(key != "protocol" for key, _ in seen), "Use protocol for protocol-only matches")
    return protocols


def validate(data):
    _need(
        isinstance(data, dict)
        and isinstance(data.get("profile"), str)
        and data["profile"] in PROFILES
    )
    _need(set(data) <= {"profile", "zone", "inspect-class", "inspect-policy", "zone-pair"})
    profile = data["profile"]
    zones = data.get("zone", [])
    _need(isinstance(zones, list))
    zone_map = {}
    vpns = set()
    for row in zones:
        _need(isinstance(row, dict) and set(row) <= {"name", "vpn"} and "name" in row)
        name = _name(row["name"])
        _need(name.lower() != "self" and name not in zone_map, "Repeated or reserved firewall zone")
        if "vpn" in row:
            _need(
                profile == "iosxe_sdwan"
                and type(row["vpn"]) is int
                and (row["vpn"] == 0 or is_service_vpn(str(row["vpn"])))
            )
            _need(row["vpn"] not in vpns, "Managed firewall VPN belongs to multiple zones")
            vpns.add(row["vpn"])
        zone_map[name] = row
    classes = data.get("inspect-class", [])
    _need(isinstance(classes, list))
    class_map = {}
    for row in classes:
        _need(isinstance(row, dict) and "name" in row and row.get("match") in ("all", "any"))
        name = _name(row["name"])
        _need(name.lower() != "class-default" and name not in class_map)
        class_map[name] = _class_protocols(profile, row, class_map)
    policies = data.get("inspect-policy", [])
    _need(isinstance(policies, list))
    policy_map = {}
    for row in policies:
        _need(isinstance(row, dict) and set(row) == {"name", "inspect-rule"})
        name = _name(row["name"])
        _need(
            name not in policy_map and isinstance(row["inspect-rule"], list) and row["inspect-rule"]
        )
        seen, default_seen = set(), False
        for rule in row["inspect-rule"]:
            _need(
                isinstance(rule, dict)
                and set(rule) in ({"class", "action"}, {"class", "action", "log"})
            )
            if "log" in rule:
                _need(
                    profile == "iosxe" and rule["action"] == "drop" and rule["log"] is True,
                    "Logged drops require an IOS XE drop action",
                )
            cls, action = rule["class"], rule["action"]
            _need(isinstance(cls, str) and action in {"inspect", "pass", "drop"})
            is_default = cls == "class-default"
            _need(not default_seen, "class-default must be the final policy rule")
            if is_default:
                _need(action in {"pass", "drop"}, "class-default supports only pass or drop")
                default_seen = True
            else:
                _need(cls in class_map, "Policy references an undeclared inspect class")
                _need(cls not in seen, "Duplicate class in firewall policy")
                seen.add(cls)
        policy_map[name] = row
    pairs = data.get("zone-pair", [])
    _need(isinstance(pairs, list))
    pair_keys = set()
    for row in pairs:
        _need(isinstance(row, dict) and set(row) == {"name", "source", "destination", "policy"})
        name, src, dst, pol = map(
            _name, (row["name"], row["source"], row["destination"], row["policy"])
        )
        _need(src == "self" or src in zone_map, "Zone pair references unknown source zone")
        _need(dst == "self" or dst in zone_map, "Zone pair references unknown destination zone")
        _need(src != dst and pol in policy_map, "Invalid zone pair or policy reference")
        if "self" in (src, dst):
            for rule in policy_map[pol]["inspect-rule"]:
                _need(
                    "https" not in class_map.get(rule["class"], set()),
                    "Application-aware HTTPS matches are outside self-zone scope",
                )
        _need(
            (src, dst) not in pair_keys and name not in pair_keys,
            "Duplicate zone-pair direction or name",
        )
        pair_keys.add((src, dst))
        pair_keys.add(name)
    if profile == "iosxe_sdwan":
        _need(
            not classes and not policies and not pairs,
            "Managed IOS XE projection is limited to documented zone declarations",
        )
    _need(bool(zones or classes or policies or pairs), "Empty firewall configuration")


class Projection:
    def __init__(self, profile):
        _need(
            isinstance(profile, str) and profile in PROFILES, "Unsupported Cisco firewall profile"
        )
        self.profile = profile
        self.zones, self.classes, self.policies, self.pairs = [], [], [], []
        self._policies = {}
        self._classes = {}
        self._zones = {}
        self._pairs = {}

    def consume(self, statement):
        c, p = statement.command, statement.parents
        managed = self.profile == "iosxe_sdwan"
        if not p:
            if m := re.fullmatch(r"zone security (\S+)", c):
                row = {"name": _name(m[1])}
                self._zones[c] = row
                self.zones.append(row)
            elif m := re.fullmatch(r"class-map type inspect match-(any|all) (\S+)", c):
                _need(not managed)
                row = {"name": _name(m[2]), "match": m[1], "protocol": []}
                self._classes[c] = row
                self.classes.append(row)
            elif m := re.fullmatch(r"policy-map type inspect (\S+)", c):
                _need(not managed)
                row = {"name": _name(m[1]), "inspect-rule": []}
                self._policies[c] = row
                self.policies.append(row)
            elif m := re.fullmatch(r"zone-pair security (\S+) source (\S+) destination (\S+)", c):
                _need(not managed)
                row = {
                    "name": _name(m[1]),
                    "source": _name(m[2]),
                    "destination": _name(m[3]),
                    "policy": "",
                }
                self._pairs[c] = row
                self.pairs.append(row)
            elif c.startswith(
                (
                    "zone security",
                    "zone-pair security",
                    "class-map type inspect",
                    "policy-map type inspect",
                )
            ):
                raise ConfigError("Unsupported zone firewall declaration")
            else:
                return False
        elif p[0] in self._zones:
            zone = self._zones[p[0]]
            m = re.fullmatch(r"vpn (0|[1-9][0-9]{0,4})", c)
            _need(managed and len(p) == 1 and m and "vpn" not in zone, "Invalid zone VPN")
            zone["vpn"] = int(m[1])
        elif p[0] in self._classes:
            _need(len(p) == 1)
            _add_match(self._classes[p[0]], self.profile, c)
        elif p[0] in self._policies:
            rules = self._policies[p[0]]["inspect-rule"]
            defaults = {"class class-default"}
            if self.profile == "iosxe":
                defaults.add("class type inspect class-default")
            if len(p) == 1:
                if c in defaults:
                    rules.append({"class": "class-default"})
                else:
                    m = re.fullmatch(r"class type inspect (\S+)", c)
                    _need(m and m[1].lower() != "class-default")
                    rules.append({"class": _name(m[1])})
            else:
                _need(len(p) == 2 and rules)
                rule = rules[-1]
                expected = (
                    defaults
                    if rule["class"] == "class-default"
                    else {"class type inspect " + rule["class"]}
                )
                _need(p[1] in expected and "action" not in rule)
                if self.profile == "iosxe" and c == "drop log":
                    rule.update(action="drop", log=True)
                else:
                    _need(c in {"inspect", "pass", "drop"})
                    rule["action"] = c
        elif p[0] in self._pairs:
            row = self._pairs[p[0]]
            m = re.fullmatch(r"service-policy type inspect (\S+)", c)
            _need(len(p) == 1 and m and not row["policy"])
            row["policy"] = _name(m[1])
        else:
            return False
        return True

    def data(self):
        if not (self.zones or self.classes or self.policies or self.pairs):
            return None
        data = {"profile": self.profile}
        if self.zones:
            data["zone"] = self.zones
        if self.classes:
            data["inspect-class"] = self.classes
        if self.policies:
            data["inspect-policy"] = self.policies
        if self.pairs:
            data["zone-pair"] = self.pairs
        validate(data)
        return data


def render(profile, data):
    validate(data)
    _need(profile == data["profile"], "Firewall data requires its source profile")
    lines = []
    for z in data.get("zone", []):
        lines.append(f"zone security {z['name']}\n")
        if "vpn" in z:
            lines.append(f" vpn {z['vpn']}\n")
    for row in data.get("inspect-class", []):
        lines.append(f"class-map type inspect match-{row['match']} {row['name']}\n")
        for proto in row.get("protocol", []):
            lines.append(f" match protocol {proto}\n")
        for criterion in row.get("match-entry", []):
            for key, label in (
                ("acl-name", "access-group name"),
                ("acl-number", "access-group"),
                ("class-map", "class-map"),
                ("protocol", "protocol"),
            ):
                if key in criterion:
                    lines.append(f" match {label} {criterion[key]}\n")
                    break
    for row in data.get("inspect-policy", []):
        lines.append(f"policy-map type inspect {row['name']}\n")
        for rule in row["inspect-rule"]:
            prefix = (
                " class class-default"
                if rule["class"] == "class-default"
                else f" class type inspect {rule['class']}"
            )
            lines.append(prefix + "\n")
            suffix = " log" if rule.get("log") else ""
            lines.append(f"  {rule['action']}{suffix}\n")
    for row in data.get("zone-pair", []):
        lines.append(
            f"zone-pair security {row['name']} source {row['source']} destination {row['destination']}\n"
        )
        lines.append(f" service-policy type inspect {row['policy']}\n")
    return "".join(lines)


def validate_interfaces(device):
    from .ethernet import CATALYST

    profile = device.get(KEY, {}).get("profile")
    vrfs = {}
    for port in device.get("interfaces", {}).get("interface", []):
        cfg = port["config"]
        member = cfg.get("zone-member")
        if not member:
            continue
        if profile is None:
            profile = member["profile"]
        name = _name(member["zone"])
        _need(
            profile == member["profile"] and name.lower() != "self",
            "Invalid firewall zone membership",
        )
        _need(
            re.fullmatch(rf"(?:{CATALYST}|Port-channel[1-9][0-9]*)(?:\.[1-9][0-9]*)?", port["name"])
            and "dtp-mode" not in cfg,
            "Expected routed Ethernet zone membership",
        )
        vrf = cfg.get("vrf")
        _need(vrfs.setdefault(name, vrf) == vrf, "Zone membership cannot span VRFs")
