"""Typed parsing and rendering for a deliberately small ACL profile."""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Mapping

from . import sonic_redirect
from .model import ConfigError

_SONIC_PROTOCOLS = {"1": "icmp", "6": "tcp", "17": "udp", "58": "icmpv6", "47": "gre", "89": "ospf"}
_PROTOCOL_NUMBERS = {v: k for k, v in _SONIC_PROTOCOLS.items()}

_ACTIONS = {"accept", "drop"}
_PROTOCOLS = {"tcp", "udp", "tcp_udp", "icmp", "icmpv6", "gre", "ospf", "all"}
_MATCH_KINDS = {
    "source-prefix",
    "destination-prefix",
    "protocol",
    "next-header",
    "source-port",
    "destination-port",
    "source-port-range",
    "destination-port-range",
    "tcp-flag",
    "tcp-flag-not",
    "icmp-type",
    "icmpv6-type",
    "icmp-code",
    "icmpv6-code",
    "outer-vlan-id",
    "ip-type",
}
_SONIC_FIELDS = {
    "priority",
    "PRIORITY",
    "PACKET_ACTION",
    "REDIRECT_ACTION",
    "SRC_IP",
    "DST_IP",
    "SRC_IPV6",
    "DST_IPV6",
    "IP_TYPE",
    "IP_PROTOCOL",
    "NEXT_HEADER",
    "L4_SRC_PORT",
    "L4_DST_PORT",
    "L4_SRC_PORT_RANGE",
    "L4_DST_PORT_RANGE",
    "ICMP_TYPE",
    "ICMPV6_TYPE",
    "ICMP_CODE",
    "ICMPV6_CODE",
    "VLAN_ID",
}
_SONIC_TABLE_FIELDS = {"policy_desc", "type", "stage", "ports"}
_TCP_FLAGS = {"syn", "ack", "fin", "rst", "urg", "psh", "ecn", "cwr"}
_ICMPV6_TYPES = {
    "destination-unreachable",
    "packet-too-big",
    "time-exceeded",
    "echo-request",
    "echo-reply",
    "mld-listener-query",
    "mld-listener-report",
    "mld-listener-reduction",
    "nd-router-solicit",
    "nd-router-advert",
    "nd-neighbor-solicit",
    "nd-neighbor-advert",
    "nd-redirect",
    "parameter-problem",
    "router-renumbering",
    "ind-neighbor-solicit",
    "ind-neighbor-advert",
    "mld2-listener-report",
}
_ICMP_TYPES = {
    "echo-reply",
    "destination-unreachable",
    "source-quench",
    "redirect",
    "echo-request",
    "router-advertisement",
    "router-solicitation",
    "time-exceeded",
    "parameter-problem",
    "timestamp-request",
    "timestamp-reply",
    "info-request",
    "info-reply",
    "address-mask-request",
    "address-mask-reply",
}


def _safe_name(value: object) -> bool:
    return (
        isinstance(value, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,62}", value) is not None
    )


def _number(value: object, low: int, high: int) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        number = value
    elif isinstance(value, str) and re.fullmatch(r"[0-9]{1,5}", value):
        number = int(value)
    else:
        return None
    return number if low <= number <= high else None


def _prefix(value: object, family: str) -> str | None:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-fA-F.:]+/[0-9]{1,3}", value):
        return None
    try:
        network = ipaddress.ip_network(value, strict=True)
    except ValueError:
        return None
    if network.version != (4 if family == "ipv4" else 6):
        return None
    return str(network)


def _port(value: object) -> str | None:
    number = _number(value, 1, 65535)
    return str(number) if number is not None else None


def _canonical_number(value: object, low: int, high: int) -> str | None:
    if not isinstance(value, str) or re.fullmatch(r"0|[1-9][0-9]{0,3}", value) is None:
        return None
    number = int(value)
    return value if low <= number <= high else None


def _port_range(value: object) -> str | None:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,5}-[0-9]{1,5}", value):
        return None
    low, high = (int(part) for part in value.split("-", 1))
    return value if 1 <= low <= high <= 65535 else None


def _match(kind: str, value: object, family: str) -> dict | None:
    if (
        not isinstance(kind, str)
        or kind not in _MATCH_KINDS
        or not isinstance(value, str)
        or not value
    ):
        return None
    if kind in {"source-prefix", "destination-prefix"}:
        parsed = _prefix(value, family)
    elif kind == "protocol":
        parsed = value.lower() if value.lower() in _PROTOCOLS else None
    elif kind == "next-header":
        number = _number(value, 0, 255)
        parsed = value if family == "ipv6" and number is not None and str(number) == value else None
    elif kind in {"source-port", "destination-port"}:
        parsed = _port(value)
    elif kind in {"source-port-range", "destination-port-range"}:
        parsed = _port_range(value)
    elif kind in {"tcp-flag", "tcp-flag-not"}:
        parsed = value.lower() if value.lower() in _TCP_FLAGS else None
    elif kind == "icmp-type":
        if family != "ipv4":
            return None
        parsed = _number(value, 0, 255)
        parsed = (
            str(parsed)
            if parsed is not None
            else value.lower()
            if value.lower() in _ICMP_TYPES
            else None
        )
    elif kind == "icmp-code":
        if family != "ipv4":
            return None
        parsed = _canonical_number(value, 0, 255)
    elif kind == "icmpv6-code":
        if family != "ipv6":
            return None
        parsed = _canonical_number(value, 0, 255)
    elif kind == "outer-vlan-id":
        parsed = _canonical_number(value, 1, 4094)
    elif kind == "ip-type":
        parsed = value.upper() if value.upper() in {"IPV4ANY", "IPV6ANY", "IP"} else None
        if parsed == "IPV4ANY" and family != "ipv4":
            parsed = None
        if parsed == "IPV6ANY" and family != "ipv6":
            parsed = None
    else:
        if family != "ipv6":
            return None
        parsed = value.lower() if value.lower() in _ICMPV6_TYPES else None
        if parsed is None and re.fullmatch(r"[0-9]{1,3}", value) and 0 <= int(value) <= 255:
            parsed = str(int(value))
    return {"kind": kind, "value": parsed} if parsed is not None else None


_CUSTOM_MATCHES = {
    "ipv4": {"source-prefix": "SRC_IP", "destination-prefix": "DST_IP"},
    "ipv6": {"source-prefix": "SRC_IPV6", "destination-prefix": "DST_IPV6"},
}


def _type_family(row):
    if not isinstance(row, Mapping) or set(row) != {"name", "matches", "actions", "bind-points"}:
        raise ConfigError("Malformed SONiC ACL type")
    if not _safe_name(row["name"]) or row["name"].upper() in {
        "L3",
        "L3V6",
        "L2",
        "CTRLPLANE",
        "MIRROR",
        "MIRRORV6",
    }:
        raise ConfigError("Invalid or reserved SONiC ACL type")
    for key in ("matches", "actions", "bind-points"):
        values = row[key]
        if (
            not isinstance(values, list)
            or not values
            or not all(isinstance(v, str) for v in values)
            or len(values) != len(set(values))
        ):
            raise ConfigError("Invalid SONiC ACL type attributes")
    if row["actions"] != ["PACKET_ACTION"] or set(row["bind-points"]) - {"PORT", "PORTCHANNEL"}:
        raise ConfigError("Unsupported SONiC ACL type capabilities")
    for family, matches in _CUSTOM_MATCHES.items():
        if set(row["matches"]) <= set(matches.values()):
            return family
    raise ConfigError("Mixed or unsupported custom ACL type matches")


def _validate_type_binding(acl, types):
    name = acl.get("sonic-type")
    if not isinstance(name, str) or name not in types or acl["native-platform"] != "sonic":
        raise ConfigError("Unresolved SONiC ACL type")
    row = types[name]
    if _type_family(row) != acl["family"] or not acl.get("ports"):
        raise ConfigError("SONiC ACL type family or binding mismatch")
    for port in acl["ports"]:
        kind = None
        if isinstance(port, str) and re.fullmatch(r"Ethernet[0-9]+", port):
            kind = "PORT"
        if isinstance(port, str) and re.fullmatch(r"PortChannel[1-9][0-9]{0,3}", port):
            kind = "PORTCHANNEL"
        if kind not in row["bind-points"]:
            raise ConfigError("Port incompatible with SONiC ACL type")
    mapping = _CUSTOM_MATCHES[acl["family"]]
    for rule in acl["rule"]:
        if any(mapping.get(m["kind"]) not in row["matches"] for m in rule["match"]):
            raise ConfigError("Rule exceeds declared SONiC type matches")


class FilterNative:
    """Collect one platform's native ACL rows or VyOS set commands."""

    def __init__(self):
        self._types: dict[str, dict] = {}
        self._tables: dict[str, dict] = {}
        self._pending_rules: dict[str, dict] = {}
        self._vyos: dict[str, dict] = {}

    def sonic(self, table: str, key: str, fields: Mapping) -> bool:
        """Consume one ACL_TABLE or ACL_RULE row; unsupported rows return false."""
        if (
            not isinstance(table, str)
            or not isinstance(key, str)
            or not isinstance(fields, Mapping)
        ):
            return False
        if table == "ACL_TABLE_TYPE":
            if set(fields) != {"MATCHES", "ACTIONS", "BIND_POINTS"} or key in self._types:
                return False
            row = {
                "name": key,
                "matches": fields["MATCHES"],
                "actions": fields["ACTIONS"],
                "bind-points": fields["BIND_POINTS"],
            }
            _type_family(row)
            self._types[key] = row
            return True
        if table == "ACL_TABLE":
            if not _safe_name(key) or set(fields) - _SONIC_TABLE_FIELDS:
                return False
            kind = fields.get("type")
            if not isinstance(kind, str):
                return False
            family = {"L3": "ipv4", "L3V6": "ipv6"}.get(kind)
            if kind in self._types:
                family = _type_family(self._types[kind])
            stage = fields.get("stage")
            ports = fields.get("ports", [])
            if family is None or not isinstance(stage, str) or stage not in {"INGRESS", "EGRESS"}:
                return False
            if not ports:
                return False
            if not isinstance(ports, list) or not all(_safe_name(port) for port in ports):
                return False
            if len(set(ports)) != len(ports):
                return False
            current = {
                "name": key,
                "native-platform": "sonic",
                "family": family,
                "style": "standard" if family == "ipv4" else "ipv6",
                "stage": stage,
                "ports": list(ports),
                "rule": [],
            }
            if kind in self._types:
                current["sonic-type"] = kind
            if "policy_desc" in fields:
                if not isinstance(fields["policy_desc"], str) or not fields["policy_desc"]:
                    return False
                current["description"] = fields["policy_desc"]
            previous = self._tables.get(key)
            if previous is not None and previous != current | {"rule": previous["rule"]}:
                return False
            self._tables[key] = current | {"rule": previous["rule"] if previous else []}
            for rule_key, rule_fields in list(self._pending_rules.items()):
                if rule_key.startswith(key + "|"):
                    if not self.sonic("ACL_RULE", rule_key, rule_fields):
                        return False
                    del self._pending_rules[rule_key]
            return True
        if table != "ACL_RULE" or "|" not in key or set(fields) - _SONIC_FIELDS:
            return False
        if (
            not all(isinstance(v, str) for v in fields.values())
            or {"priority", "PRIORITY"} <= fields.keys()
        ):
            return False
        name, row_key = key.split("|", 1)
        if not _safe_name(name) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", row_key):
            return False
        family = self._tables.get(name, {}).get("family")
        priority = _number(fields.get("priority", fields.get("PRIORITY")), 1, 65535)
        if priority is None:
            return False
        try:
            action = sonic_redirect.action(fields, family)
        except ConfigError:
            return False
        if family is None:
            previous = self._pending_rules.get(key)
            if previous is not None and previous != dict(fields):
                return False
            self._pending_rules[key] = dict(fields)
            return True
        matches = []
        mapping = {
            "SRC_IP": "source-prefix",
            "DST_IP": "destination-prefix",
            "SRC_IPV6": "source-prefix",
            "DST_IPV6": "destination-prefix",
            "IP_PROTOCOL": "protocol",
            "NEXT_HEADER": "next-header",
            "IP_TYPE": "ip-type",
            "L4_SRC_PORT": "source-port",
            "L4_DST_PORT": "destination-port",
            "L4_SRC_PORT_RANGE": "source-port-range",
            "L4_DST_PORT_RANGE": "destination-port-range",
            "ICMP_TYPE": "icmp-type",
            "ICMPV6_TYPE": "icmpv6-type",
            "ICMP_CODE": "icmp-code",
            "ICMPV6_CODE": "icmpv6-code",
            "VLAN_ID": "outer-vlan-id",
        }
        for field, kind in mapping.items():
            if field not in fields:
                continue
            value = fields[field]
            if field == "IP_PROTOCOL":
                value = _SONIC_PROTOCOLS.get(value)
            converted = _match(kind, value, family)
            if converted is None:
                return False
            if kind in {"source-prefix", "destination-prefix"} and ("IPV6" in field) != (
                family == "ipv6"
            ):
                return False
            matches.append(converted)
        allowed_meta = {"priority", "PRIORITY", "PACKET_ACTION", "REDIRECT_ACTION"}
        if not set(fields).issubset(allowed_meta | set(mapping)) or not matches:
            return False
        rule = {
            "sequence": len(self._tables[name]["rule"]) + 1,
            "native-key": key,
            "priority": priority,
            **action,
            "match": matches,
        }
        prior = [item for item in self._tables[name]["rule"] if item["native-key"] == key]
        if prior:
            return prior[0] == rule
        self._tables[name]["rule"].append(rule)
        if family == "ipv4" and any(item["kind"] != "source-prefix" for item in matches):
            self._tables[name]["style"] = "extended"
        return True

    def vyos(self, fields) -> bool:
        """Consume a tokenized VyOS `set firewall ... name ...` command."""
        if isinstance(fields, str):
            from .native import inspect

            try:
                statements = inspect("vyos", fields).statements
            except ConfigError:
                return False
            if len(statements) != 1:
                return False
            fields = statements[0].fields
        if not isinstance(fields, (tuple, list)) or len(fields) < 7 or fields[0] != "set":
            return False
        if fields[1] != "firewall" or fields[2] not in {"ipv4", "ipv6"} or fields[3] != "name":
            return False
        family = fields[2]
        name = fields[4]
        if not _safe_name(name):
            return False
        current = self._vyos.get(name)
        if current is not None and current["family"] != family:
            return False
        tail = list(fields[5:])
        if tail[:1] == ["default-action"] and len(tail) == 2:
            action = tail[1]
            if not isinstance(action, str) or action not in _ACTIONS:
                return False
            row = current or {
                "name": name,
                "native-platform": "vyos",
                "family": family,
                "style": "ipv6" if family == "ipv6" else "standard",
                "rule": [],
            }
            self._vyos[name] = row
            return self._put(row, "default-action", action)
        if len(tail) < 4 or tail[0] != "rule" or not re.fullmatch(r"[1-9][0-9]{0,5}", tail[1]):
            return False
        sequence = int(tail[1])
        tail = tail[2:]
        if tail[0] == "action" and len(tail) == 2:
            if tail[1] not in _ACTIONS:
                return False
            current_rule = (
                next((item for item in current["rule"] if item["sequence"] == sequence), None)
                if current
                else None
            )
            if current_rule is not None and current_rule["action"] not in {None, tail[1]}:
                return False
            row = current or {
                "name": name,
                "native-platform": "vyos",
                "family": family,
                "style": "ipv6" if family == "ipv6" else "standard",
                "rule": [],
            }
            rule = current_rule or {"sequence": sequence, "action": None, "match": []}
            if current_rule is None:
                row["rule"].append(rule)
                row["rule"].sort(key=lambda item: item["sequence"])
            self._vyos[name] = row
            rule["action"] = tail[1]
            return True
        kind = value = None
        if tail[:2] in (["source", "address"], ["destination", "address"]) and len(tail) == 3:
            kind = "source-prefix" if tail[0] == "source" else "destination-prefix"
            value = _prefix(tail[2], family)
        elif tail[0] == "protocol" and len(tail) == 2:
            kind, value = "protocol", tail[1]
        elif tail[0] in {"source", "destination"} and len(tail) == 3 and tail[1] == "port":
            kind = "source-port" if tail[0] == "source" else "destination-port"
            if isinstance(tail[2], str) and "-" in tail[2]:
                kind += "-range"
                value = _port_range(tail[2])
            else:
                value = _port(tail[2])
        elif tail[0] == "tcp" and tail[1:2] == ["flags"] and len(tail) == 3:
            kind, value = "tcp-flag", tail[2]
        elif tail[0] == "tcp" and tail[1:3] == ["flags", "not"] and len(tail) == 4:
            kind, value = "tcp-flag-not", tail[3]
        elif tail[:2] == ["icmp", "type-name"] and len(tail) == 3 and tail[2] in _ICMP_TYPES:
            kind, value = "icmp-type", tail[2]
        elif tail[:2] == ["icmpv6", "type-name"] and len(tail) == 3 and tail[2] in _ICMPV6_TYPES:
            kind, value = "icmpv6-type", tail[2]
        elif tail[:2] == ["icmpv6", "type"] and len(tail) == 3 and tail[2].isdecimal():
            kind, value = "icmpv6-type", tail[2]
        elif tail[:2] == ["icmpv6", "code"] and len(tail) == 3:
            kind, value = "icmpv6-code", _canonical_number(tail[2], 0, 255)
        if kind is None:
            return False
        converted = _match(kind, value, family)
        if converted is None:
            return False
        row = current or {
            "name": name,
            "native-platform": "vyos",
            "family": family,
            "style": "ipv6" if family == "ipv6" else "standard",
            "rule": [],
        }
        rule = next((item for item in row["rule"] if item["sequence"] == sequence), None)
        if rule is None:
            rule = {"sequence": sequence, "action": None, "match": []}
            row["rule"].append(rule)
            row["rule"].sort(key=lambda item: item["sequence"])
        if kind == "icmpv6-code" and any(item["kind"] == kind for item in rule["match"]):
            return False
        self._vyos[name] = row
        if converted not in rule["match"]:
            rule["match"].append(converted)
        if kind != "source-prefix":
            row["style"] = "extended" if family == "ipv4" else "ipv6"
        return True

    @staticmethod
    def _put(row: dict, key: str, value) -> bool:
        if key in row and row[key] != value:
            return False
        row[key] = value
        return True

    def data(self) -> dict:
        """Return the candidate value for top-level `device['packet-filters']`."""
        if self._pending_rules:
            raise ConfigError("SONiC ACL rule references a missing table")
        if self._vyos and self._tables:
            raise ConfigError("Mixed native ACL platforms")
        if self._types and not self._tables:
            raise ConfigError("SONiC ACL type requires an associated table")
        if self._tables:
            # CONFIG_DB mappings have no evaluation order. Preserve native rule
            # keys and assign stable sequence numbers by descending priority.
            tables = []
            for table in self._tables.values():
                ordered = sorted(table["rule"], key=lambda row: -row["priority"])
                rules = [dict(row, sequence=i) for i, row in enumerate(ordered, 1)]
                tables.append(dict(table, rule=rules))
            filters = {"access-list": tables}
            if self._types:
                filters["sonic-table-type"] = list(self._types.values())
            return validate_filters(filters)
        if self._vyos:
            return validate_filters({"access-list": list(self._vyos.values())})
        return {}


def validate_filters(filters: object) -> dict:
    """Validate the explicit packet-filter sub-tree and return a safe copy."""
    if not isinstance(filters, Mapping) or set(filters) not in (
        {"access-list"},
        {"access-list", "sonic-table-type"},
    ):
        raise ConfigError("Invalid packet-filter data")
    types = {}
    custom = filters.get("sonic-table-type", [])
    if not isinstance(custom, list):
        raise ConfigError("Invalid custom ACL types")
    for definition in custom:
        _type_family(definition)
        if definition["name"] in types:
            raise ConfigError("Duplicate SONiC ACL type")
        types[definition["name"]] = definition
    rows = filters["access-list"]
    if not isinstance(rows, list):
        raise ConfigError("Invalid packet-filter data")
    names = set()
    copied = []
    for acl in rows:
        if not isinstance(acl, Mapping):
            raise ConfigError("Invalid packet-filter data")
        allowed = {
            "name",
            "native-platform",
            "family",
            "style",
            "stage",
            "ports",
            "description",
            "default-action",
            "sonic-type",
            "rule",
        }
        if set(acl) - allowed:
            raise ConfigError("Invalid packet-filter data")
        name, platform, family, style = (
            acl.get(key) for key in ("name", "native-platform", "family", "style")
        )
        if (
            not _safe_name(name)
            or name in names
            or not isinstance(platform, str)
            or platform not in {"sonic", "vyos"}
            or not isinstance(family, str)
            or family not in {"ipv4", "ipv6"}
        ):
            raise ConfigError("Invalid packet-filter identity")
        names.add(name)
        if not isinstance(style, str) or style not in (
            {"standard", "extended"} if family == "ipv4" else {"ipv6"}
        ):
            raise ConfigError("Invalid packet-filter style")
        if platform == "sonic":
            if "default-action" in acl:
                raise ConfigError("SONiC ACL tables require explicit rule actions")
            if acl.get("stage") not in {"INGRESS", "EGRESS"} or not isinstance(
                acl.get("ports"), list
            ):
                raise ConfigError("Invalid SONiC ACL binding")
        elif "stage" in acl or "ports" in acl:
            raise ConfigError("VyOS ACL has SONiC-only fields")
        if "default-action" in acl and (
            not isinstance(acl["default-action"], str) or acl["default-action"] not in _ACTIONS
        ):
            raise ConfigError("Invalid ACL default action")
        rules = acl.get("rule")
        if not isinstance(rules, list) or not rules:
            raise ConfigError("ACL requires at least one rule")
        priorities = set()
        native_keys = set()
        sequences = set()
        validated_rules = []
        for rule in rules:
            if not isinstance(rule, Mapping) or set(rule) - {
                "sequence",
                "native-key",
                "priority",
                "action",
                "sonic-redirect",
                "match",
            }:
                raise ConfigError("Invalid ACL rule")
            sequence = _number(rule.get("sequence"), 1, 999999)
            action = rule.get("action")
            if (
                sequence is None
                or sequence in sequences
                or not isinstance(action, str)
                or action not in _ACTIONS | {"redirect"}
            ):
                raise ConfigError("Invalid ACL rule identity or action")
            sonic_redirect.validate(acl, rule)
            sequences.add(sequence)
            if platform == "sonic":
                native_key = rule.get("native-key")
                if (
                    not isinstance(native_key, str)
                    or not re.fullmatch(re.escape(name) + r"\|[A-Za-z0-9_-]{1,64}", native_key)
                    or native_key in native_keys
                ):
                    raise ConfigError("SONiC ACL native key is missing or mismatched")
                native_keys.add(native_key)
                if _number(rule.get("priority"), 1, 65535) is None:
                    raise ConfigError("Invalid SONiC ACL priority")
                if rule["priority"] in priorities:
                    raise ConfigError("Ambiguous SONiC ACL priority")
                priorities.add(rule["priority"])
            elif set(rule) & {"native-key", "priority"}:
                raise ConfigError("VyOS ACL has SONiC-only rule fields")
            matches = rule.get("match")
            if not isinstance(matches, list) or not matches:
                raise ConfigError("ACL rule requires at least one match")
            validated_matches = []
            for item in matches:
                if not isinstance(item, Mapping) or set(item) != {"kind", "value"}:
                    raise ConfigError("Invalid ACL match")
                converted = _match(item["kind"], item["value"], family)
                if converted is None:
                    raise ConfigError("Invalid ACL match value")
                validated_matches.append(converted)
            conditions = {item["kind"]: item["value"] for item in validated_matches}
            proto = conditions.get("protocol")
            if "next-header" in conditions:
                if platform != "sonic" or proto is not None:
                    raise ConfigError("SONiC IPv6 next header requires a single protocol selector")
                proto = _SONIC_PROTOCOLS.get(conditions["next-header"])
            if len(conditions) != len(validated_matches):
                raise ConfigError("Repeated ACL match")
            if (platform != "sonic" or acl.get("sonic-type")) and {
                "icmp-code",
                "outer-vlan-id",
            } & conditions.keys():
                raise ConfigError("Match requires a built-in SONiC L3 or L3V6 table")
            if "icmpv6-code" in conditions:
                if platform == "sonic" and acl.get("sonic-type"):
                    raise ConfigError("Match requires a built-in SONiC L3V6 table")
                if platform not in {"sonic", "vyos"}:
                    raise ConfigError("Unsupported ICMPv6 code match")
                if platform == "vyos" and (
                    "icmpv6-type" not in conditions or not conditions["icmpv6-type"].isdigit()
                ):
                    raise ConfigError("VyOS ICMPv6 code requires a numeric ICMPv6 type")
            if (
                ({"icmp-type", "icmp-code"} & conditions.keys() and proto != "icmp")
                or ({"icmpv6-type", "icmpv6-code"} & conditions.keys() and proto != "icmpv6")
                or (family == "ipv6" and proto == "icmp")
                or (family == "ipv4" and proto == "icmpv6")
            ):
                raise ConfigError("Conflicting ICMP selector")
            for label in ("source-port", "destination-port"):
                if label in conditions and label + "-range" in conditions:
                    raise ConfigError("Overlapping port selectors")
                if (label in conditions or label + "-range" in conditions) and proto not in {
                    "tcp",
                    "udp",
                    "tcp_udp",
                }:
                    raise ConfigError("Port selectors require a transport protocol")
            if {"tcp-flag", "tcp-flag-not"} & conditions.keys() and proto != "tcp":
                raise ConfigError("TCP flags require TCP")
            if platform == "sonic":
                if proto is not None and proto not in _PROTOCOL_NUMBERS:
                    raise ConfigError("Unsupported SONiC protocol number")
                if any(
                    key in conditions and not conditions[key].isdigit()
                    for key in ("icmp-type", "icmpv6-type")
                ):
                    raise ConfigError("SONiC ICMP types must be numeric")
            validated_rules.append(dict(rule) | {"match": validated_matches})
        copied.append(dict(acl) | {"rule": validated_rules})
    referenced = set()
    for acl in copied:
        if "sonic-type" in acl:
            _validate_type_binding(acl, types)
            referenced.add(acl["sonic-type"])
    if types.keys() != referenced:
        raise ConfigError("SONiC ACL type must be used")
    result = {"access-list": copied}
    if types:
        result["sonic-table-type"] = [
            {"name": r["name"], **{k: list(r[k]) for k in ("matches", "actions", "bind-points")}}
            for r in custom
        ]
    return result


def render(platform: str, filters: object, db: dict | None = None) -> list[str]:
    """Render typed ACLs as VyOS set lines or add rows to a SONiC DB mapping."""
    validated = validate_filters(filters)
    if not isinstance(platform, str) or platform not in {"sonic", "vyos"}:
        raise ConfigError("Unknown filter target")
    if any(acl["native-platform"] != platform for acl in validated["access-list"]):
        raise ConfigError("ACL native platform mismatch")
    if platform == "sonic":
        if db is None or not isinstance(db, dict):
            raise ConfigError("SONiC rendering requires a mutable database mapping")
        for definition in validated.get("sonic-table-type", []):
            entries = db.setdefault("ACL_TABLE_TYPE", {})
            name = definition["name"]
            fields = {
                "MATCHES": definition["matches"],
                "ACTIONS": definition["actions"],
                "BIND_POINTS": definition["bind-points"],
            }
            if name in entries and entries[name] != fields:
                raise ConfigError("Conflicting SONiC ACL type")
            entries[name] = fields
        table_rows = db.setdefault("ACL_TABLE", {})
        rule_rows = db.setdefault("ACL_RULE", {})
        for acl in validated["access-list"]:
            table = {
                "type": acl.get("sonic-type", "L3" if acl["family"] == "ipv4" else "L3V6"),
                "stage": acl["stage"],
                "ports": list(acl["ports"]),
            }
            if "description" in acl:
                table["policy_desc"] = acl["description"]
            if acl["name"] in table_rows and table_rows[acl["name"]] != table:
                raise ConfigError("Conflicting SONiC ACL table")
            table_rows[acl["name"]] = table
            for rule in acl["rule"]:
                fields = {"priority": str(rule["priority"])}
                if rule["action"] == "redirect":
                    fields.update(sonic_redirect.fields(rule["sonic-redirect"], acl["family"]))
                else:
                    fields["PACKET_ACTION"] = "FORWARD" if rule["action"] == "accept" else "DROP"
                for match in rule["match"]:
                    kind, value = match["kind"], match["value"]
                    field = {
                        "source-prefix": "SRC_IP" if acl["family"] == "ipv4" else "SRC_IPV6",
                        "destination-prefix": "DST_IP" if acl["family"] == "ipv4" else "DST_IPV6",
                        "protocol": "IP_PROTOCOL",
                        "next-header": "NEXT_HEADER",
                        "ip-type": "IP_TYPE",
                        "source-port": "L4_SRC_PORT",
                        "destination-port": "L4_DST_PORT",
                        "source-port-range": "L4_SRC_PORT_RANGE",
                        "destination-port-range": "L4_DST_PORT_RANGE",
                        "icmp-type": "ICMP_TYPE",
                        "icmpv6-type": "ICMPV6_TYPE",
                        "icmp-code": "ICMP_CODE",
                        "icmpv6-code": "ICMPV6_CODE",
                        "outer-vlan-id": "VLAN_ID",
                    }.get(kind)
                    if field is None:
                        raise ConfigError("Unsupported SONiC ACL match")
                    fields[field] = _PROTOCOL_NUMBERS[value] if kind == "protocol" else str(value)
                key = rule["native-key"]
                if key in rule_rows and rule_rows[key] != fields:
                    raise ConfigError("Conflicting SONiC ACL rule")
                rule_rows[key] = fields
        return []
    lines = []
    for acl in validated["access-list"]:
        family = acl["family"]
        if "default-action" in acl:
            lines.append(
                f"set firewall {family} name {acl['name']} default-action {acl['default-action']}"
            )
        for rule in sorted(acl["rule"], key=lambda item: item["sequence"]):
            base = f"set firewall {family} name {acl['name']} rule {rule['sequence']}"
            for match in rule["match"]:
                kind, value = match["kind"], match["value"]
                suffix = {
                    "source-prefix": f"source address {value}",
                    "destination-prefix": f"destination address {value}",
                    "protocol": f"protocol {value}",
                    "source-port": f"source port {value}",
                    "destination-port": f"destination port {value}",
                    "source-port-range": f"source port {value}",
                    "destination-port-range": f"destination port {value}",
                    "tcp-flag": f"tcp flags {value}",
                    "tcp-flag-not": f"tcp flags not {value}",
                    "icmp-type": f"icmp type {value}",
                    "icmpv6-type": (
                        f"icmpv6 type {value}" if value.isdecimal() else f"icmpv6 type-name {value}"
                    ),
                    "icmpv6-code": f"icmpv6 code {value}",
                }.get(kind)
                if kind == "icmp-type" and not value.isdecimal():
                    suffix = f"icmp type-name {value}"
                if suffix is None:
                    raise ConfigError("Unsupported VyOS ACL match")
                lines.append(f"{base} {suffix}")
            lines.append(f"{base} action {rule['action']}")
    return lines
