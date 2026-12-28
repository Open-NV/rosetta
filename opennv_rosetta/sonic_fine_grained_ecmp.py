"""Conservative typed SONiC fine-grained ECMP CONFIG_DB subset."""

import ipaddress
import re

from .model import ConfigError

PROFILES = {"sonic"}
MODES = {"route-based", "nexthop-based", "prefix-based"}


def _uint(value, maximum=65535):
    if isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]{0,4}", value):
        value = int(value)
    if type(value) is not int or not 0 <= value <= maximum:
        raise ConfigError("Invalid SONiC fine-grained ECMP integer")
    return value


def _ip(value, network=False):
    try:
        parsed = (
            ipaddress.ip_network(value, strict=False) if network else ipaddress.ip_address(value)
        )
    except (ValueError, TypeError):
        raise ConfigError("Invalid SONiC fine-grained ECMP address") from None
    if str(parsed) != value:
        raise ConfigError("Noncanonical SONiC fine-grained ECMP address")
    return str(parsed)


def parse(tables):
    groups = tables.get("FG_NHG", {})
    prefixes = tables.get("FG_NHG_PREFIX", {})
    members = tables.get("FG_NHG_MEMBER", {})
    if not any((groups, prefixes, members)):
        return None
    data = {"profile": "sonic", "group": [], "prefix": [], "next-hop-member": []}
    for name, fields in groups.items():
        if not isinstance(name, str) or not name or not isinstance(fields, dict):
            raise ConfigError("Invalid SONiC FG_NHG row")
        if set(fields) - {"bucket_size", "match_mode", "max_next_hops"} or not {
            "bucket_size",
            "match_mode",
        } <= set(fields):
            raise ConfigError("Unsupported SONiC FG_NHG fields")
        mode = fields["match_mode"]
        if mode not in MODES:
            raise ConfigError("Invalid SONiC FG_NHG match mode")
        row = {"name": name, "bucket-size": _uint(fields["bucket_size"]), "match-mode": mode}
        if "max_next_hops" in fields:
            row["max-next-hops"] = _uint(fields["max_next_hops"], 128)
        # Pinned YANG requires max_next_hops for prefix-based; older validated readbacks omit it.
        if mode == "prefix-based" and "max-next-hops" not in row:
            row["legacy-missing-max-next-hops"] = True
        data["group"].append(row)
    for prefix, fields in prefixes.items():
        if not isinstance(fields, dict) or set(fields) != {"FG_NHG"}:
            raise ConfigError("Invalid SONiC FG_NHG_PREFIX row")
        data["prefix"].append({"prefix": _ip(prefix, True), "group": fields["FG_NHG"]})
    for address, fields in members.items():
        if (
            not isinstance(fields, dict)
            or set(fields) - {"FG_NHG", "bank", "link"}
            or not {"FG_NHG", "bank"} <= set(fields)
        ):
            raise ConfigError("Invalid SONiC FG_NHG_MEMBER row")
        row = {"next-hop": _ip(address), "group": fields["FG_NHG"], "bank": _uint(fields["bank"])}
        if "link" in fields:
            row["link"] = fields["link"]
        data["next-hop-member"].append(row)
    validate(data)
    return data


def validate(data):
    if (
        not isinstance(data, dict)
        or data.get("profile") != "sonic"
        or set(data) - {"profile", "group", "prefix", "next-hop-member"}
    ):
        raise ConfigError("Invalid SONiC fine-grained ECMP profile")
    groups = data.get("group", [])
    if not isinstance(groups, list) or not groups:
        raise ConfigError("Fine-grained ECMP needs at least one group")
    names = set()
    for row in groups:
        if (
            not isinstance(row, dict)
            or set(row)
            - {"name", "bucket-size", "match-mode", "max-next-hops", "legacy-missing-max-next-hops"}
            or not {"name", "bucket-size", "match-mode"} <= set(row)
        ):
            raise ConfigError("Invalid SONiC fine-grained ECMP group")
        if not isinstance(row["name"], str) or not row["name"] or row["name"] in names:
            raise ConfigError("Duplicate or invalid SONiC FG_NHG name")
        names.add(row["name"])
        if type(row["bucket-size"]) is not int:
            raise ConfigError("Invalid SONiC bucket size")
        _uint(row["bucket-size"])
        if not isinstance(row["match-mode"], str) or row["match-mode"] not in MODES:
            raise ConfigError("Invalid SONiC FG_NHG match mode")
        if "max-next-hops" in row:
            if (
                row["match-mode"] != "prefix-based"
                or type(row["max-next-hops"]) is not int
                or not 1 <= row["max-next-hops"] <= 128
                or "legacy-missing-max-next-hops" in row
            ):
                raise ConfigError("Invalid prefix-based maximum next hops")
        if (
            row["match-mode"] == "prefix-based"
            and "max-next-hops" not in row
            and row.get("legacy-missing-max-next-hops") is not True
        ):
            raise ConfigError("Prefix-based FG_NHG requires max-next-hops in pinned YANG")
        if "legacy-missing-max-next-hops" in row and (
            row["legacy-missing-max-next-hops"] is not True or row["match-mode"] != "prefix-based"
        ):
            raise ConfigError("Invalid legacy FG_NHG marker")
    if any(not isinstance(data.get(key, []), list) for key in ("prefix", "next-hop-member")):
        raise ConfigError("Invalid SONiC fine-grained ECMP lists")
    prefix_keys, member_keys = set(), set()
    for row in data.get("prefix", []):
        if not isinstance(row, dict) or set(row) != {"prefix", "group"}:
            raise ConfigError("Invalid SONiC FG_NHG_PREFIX model")
        key = _ip(row["prefix"], True)
        if key in prefix_keys:
            raise ConfigError("Duplicate SONiC FG_NHG_PREFIX")
        prefix_keys.add(key)
        if not isinstance(row["group"], str) or row["group"] not in names:
            raise ConfigError("Unresolved SONiC FG_NHG_PREFIX group")
    for row in data.get("next-hop-member", []):
        if (
            not isinstance(row, dict)
            or set(row) - {"next-hop", "group", "bank", "link"}
            or not {"next-hop", "group", "bank"} <= set(row)
        ):
            raise ConfigError("Invalid SONiC FG_NHG_MEMBER model")
        key = _ip(row["next-hop"])
        if key in member_keys:
            raise ConfigError("Duplicate SONiC FG_NHG_MEMBER next-hop")
        member_keys.add(key)
        if not isinstance(row["group"], str) or row["group"] not in names:
            raise ConfigError("Unresolved SONiC FG_NHG_MEMBER group")
        if type(row["bank"]) is not int:
            raise ConfigError("Invalid SONiC next-hop bank")
        _uint(row["bank"])
        if "link" in row and (
            not isinstance(row["link"], str)
            or not re.fullmatch(r"(?:Ethernet[0-9]+|PortChannel[0-9]+)", row["link"])
        ):
            raise ConfigError("Invalid SONiC FG_NHG_MEMBER link")
    return data


def config_db(data):
    validate(data)
    groups = {}
    for row in data["group"]:
        fields = {"bucket_size": str(row["bucket-size"]), "match_mode": row["match-mode"]}
        if "max-next-hops" in row:
            fields["max_next_hops"] = str(row["max-next-hops"])
        groups[row["name"]] = fields
    out = {"FG_NHG": groups}
    if data.get("prefix"):
        out["FG_NHG_PREFIX"] = {row["prefix"]: {"FG_NHG": row["group"]} for row in data["prefix"]}
    if data.get("next-hop-member"):
        out["FG_NHG_MEMBER"] = {
            row["next-hop"]: {
                "FG_NHG": row["group"],
                "bank": str(row["bank"]),
                **({"link": row["link"]} if "link" in row else {}),
            }
            for row in data["next-hop-member"]
        }
    return out


class Projection:
    def __init__(self, platform):
        if platform != "sonic":
            raise ConfigError("SONiC fine-grained ECMP is profile-bound")
        self.tables = {}

    def consume(self, stmt):
        if not stmt.parents or stmt.parents[0] not in {"FG_NHG", "FG_NHG_PREFIX", "FG_NHG_MEMBER"}:
            return False
        if (
            len(stmt.parents) != 1
            or not isinstance(stmt.command, str)
            or not isinstance(stmt.fields, dict)
        ):
            raise ConfigError("Invalid SONiC fine-grained ECMP row")
        rows = self.tables.setdefault(stmt.parents[0], {})
        if stmt.command in rows:
            raise ConfigError("Duplicate SONiC fine-grained ECMP row")
        if any(not isinstance(value, str) for value in stmt.fields.values()):
            raise ConfigError("Expected SONiC CONFIG_DB string attributes")
        rows[stmt.command] = dict(stmt.fields)
        return True

    def data(self):
        return parse(self.tables) if self.tables else None
