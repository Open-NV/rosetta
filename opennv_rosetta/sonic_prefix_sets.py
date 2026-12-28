"""Typed SONiC PREFIX_SET, PREFIX and PREFIX_NOSEQ CONFIG_DB subset."""

import ipaddress
import re

from .model import ConfigError

PROFILES = {"sonic"}
TABLES = {"PREFIX_SET", "PREFIX"}


def _name(value):
    if not isinstance(value, str) or not value or "|" in value or any(c.isspace() for c in value):
        raise ConfigError("Invalid SONiC prefix-set name")
    return value


def _prefix(value):
    try:
        parsed = ipaddress.ip_network(value, strict=False)
    except (ValueError, TypeError):
        raise ConfigError("Invalid SONiC prefix-set member") from None
    if str(parsed) != value:
        raise ConfigError("Noncanonical SONiC prefix-set member")
    return parsed


def _mask_range(value, network):
    if not isinstance(value, str):
        raise ConfigError("Invalid SONiC prefix mask length range")
    if value == "exact":
        return value
    match = re.fullmatch(r"(0|[1-9][0-9]*)\.\.(0|[1-9][0-9]*)", value)
    if not match:
        raise ConfigError("Invalid SONiC prefix mask length range")
    low, high = map(int, match.groups())
    if not network.prefixlen <= low <= high <= network.max_prefixlen:
        raise ConfigError("SONiC prefix mask length range exceeds its network width")
    return value


def _sequence(value):
    if isinstance(value, str) and re.fullmatch(r"[1-9][0-9]*", value):
        value = int(value)
    if type(value) is not int or not 1 <= value <= 4294967295:
        raise ConfigError("Invalid SONiC prefix sequence number")
    return value


def _entry_key(key, sequenced):
    if not isinstance(key, str):
        raise ConfigError("Invalid SONiC prefix row key")
    parts = key.split("|")
    if len(parts) != (4 if sequenced else 3):
        raise ConfigError("Invalid SONiC prefix row key")
    name = _name(parts[0])
    if sequenced:
        sequence = _sequence(parts[1])
        address, mask_range = parts[2], parts[3]
    else:
        sequence = None
        address, mask_range = parts[1], parts[2]
    network = _prefix(address)
    _mask_range(mask_range, network)
    return name, sequence, network, mask_range


def parse(tables):
    sets = tables.get("PREFIX_SET", {})
    prefix_rows = tables.get("PREFIX", {})
    if not any((sets, prefix_rows)):
        return None
    if not all(isinstance(table, dict) for table in (sets, prefix_rows)):
        raise ConfigError("Invalid SONiC prefix-set table")
    data = {"profile": "sonic", "prefix-set": []}
    by_name = {}
    for name, fields in sets.items():
        _name(name)
        if not isinstance(fields, dict) or set(fields) - {"mode"}:
            raise ConfigError("Unsupported SONiC PREFIX_SET fields")
        row = {"name": name}
        if "mode" in fields:
            row["mode"] = fields["mode"]
        by_name[name] = row
    for key, fields in prefix_rows.items():
        parts = key.split("|") if isinstance(key, str) else []
        has_sequence = len(parts) == 4
        name, sequence, network, mask_range = _entry_key(key, has_sequence)
        if name not in by_name:
            raise ConfigError("SONiC prefix row references an undefined set")
        if not isinstance(fields, dict) or set(fields) - {"action"}:
            raise ConfigError("Unsupported SONiC PREFIX fields")
        entry = {"ip-prefix": str(network), "masklength-range": mask_range}
        if sequence is not None:
            entry["sequence-number"] = sequence
        if "action" in fields:
            entry["action"] = fields["action"]
        list_name = "sequenced-prefix" if sequence is not None else "unsequenced-prefix"
        by_name[name].setdefault(list_name, []).append(entry)
    data["prefix-set"] = list(by_name.values())
    validate(data)
    return data


def validate(data):
    if (
        not isinstance(data, dict)
        or set(data) - {"profile", "prefix-set"}
        or data.get("profile") != "sonic"
        or not isinstance(data.get("prefix-set"), list)
    ):
        raise ConfigError("Invalid SONiC prefix-set profile")
    names = set()
    for group in data["prefix-set"]:
        if (
            not isinstance(group, dict)
            or set(group) - {"name", "mode", "sequenced-prefix", "unsequenced-prefix"}
            or "name" not in group
        ):
            raise ConfigError("Invalid SONiC prefix-set")
        name = _name(group["name"])
        if name in names:
            raise ConfigError("Duplicate SONiC prefix-set name")
        names.add(name)
        mode = group.get("mode", "IPv4")
        if mode not in {"IPv4", "IPv6"}:
            raise ConfigError("Invalid SONiC prefix-set mode")
        if any(
            not isinstance(group.get(key, []), list)
            for key in ("sequenced-prefix", "unsequenced-prefix")
        ):
            raise ConfigError("Invalid SONiC prefix-set members")
        seen_sequences, seen_unsequenced = set(), set()
        for entry in group.get("sequenced-prefix", []):
            if (
                not isinstance(entry, dict)
                or set(entry) - {"sequence-number", "ip-prefix", "masklength-range", "action"}
                or not {"sequence-number", "ip-prefix", "masklength-range"} <= set(entry)
            ):
                raise ConfigError("Invalid SONiC prefix-set member")
            network = _prefix(entry["ip-prefix"])
            expected = 4 if mode == "IPv4" else 6
            if network.version != expected:
                raise ConfigError("SONiC prefix family does not match its set mode")
            _mask_range(entry["masklength-range"], network)
            if "action" in entry and entry["action"] not in {"permit", "deny"}:
                raise ConfigError("Invalid SONiC prefix action")
            sequence = _sequence(entry["sequence-number"])
            if sequence in seen_sequences:
                raise ConfigError("Duplicate SONiC prefix sequence number")
            seen_sequences.add(sequence)
        for entry in group.get("unsequenced-prefix", []):
            if (
                not isinstance(entry, dict)
                or set(entry) - {"ip-prefix", "masklength-range", "action"}
                or not {"ip-prefix", "masklength-range"} <= set(entry)
            ):
                raise ConfigError("Invalid SONiC no-sequence prefix member")
            network = _prefix(entry["ip-prefix"])
            expected = 4 if mode == "IPv4" else 6
            if network.version != expected:
                raise ConfigError("SONiC prefix family does not match its set mode")
            _mask_range(entry["masklength-range"], network)
            if "action" in entry and entry["action"] not in {"permit", "deny"}:
                raise ConfigError("Invalid SONiC prefix action")
            key = (str(network), entry["masklength-range"])
            if key in seen_unsequenced:
                raise ConfigError("Duplicate SONiC no-sequence prefix member")
            seen_unsequenced.add(key)
    return data


def config_db(data):
    validate(data)
    result = {"PREFIX_SET": {}}
    prefixes = {}
    for group in data["prefix-set"]:
        result["PREFIX_SET"][group["name"]] = {"mode": group["mode"]} if "mode" in group else {}
        for entry in group.get("sequenced-prefix", []):
            key = "|".join(
                (
                    group["name"],
                    str(entry["sequence-number"]),
                    entry["ip-prefix"],
                    entry["masklength-range"],
                )
            )
            fields = {"action": entry["action"]} if "action" in entry else {}
            if key in prefixes:
                raise ConfigError("Duplicate SONiC prefix row key")
            prefixes[key] = fields
        for entry in group.get("unsequenced-prefix", []):
            fields = {"action": entry["action"]} if "action" in entry else {}
            key = "|".join((group["name"], entry["ip-prefix"], entry["masklength-range"]))
            if key in prefixes:
                raise ConfigError("Duplicate SONiC prefix row key")
            prefixes[key] = fields
    if prefixes:
        result["PREFIX"] = prefixes
    return result


class Projection:
    def __init__(self, platform):
        if platform != "sonic":
            raise ConfigError("SONiC prefix sets are profile-bound")
        self.tables = {}

    def consume(self, stmt):
        if not stmt.parents or stmt.parents[0] not in TABLES:
            return False
        if len(stmt.parents) != 1 or not isinstance(stmt.fields, dict):
            raise ConfigError("Invalid SONiC prefix row")
        table = stmt.parents[0]
        rows = self.tables.setdefault(table, {})
        if stmt.command in rows:
            raise ConfigError("Duplicate SONiC prefix row")
        if any(not isinstance(value, str) for value in stmt.fields.values()):
            raise ConfigError("Expected SONiC CONFIG_DB string attributes")
        rows[stmt.command] = dict(stmt.fields)
        return True

    def data(self):
        return parse(self.tables) if self.tables else None
