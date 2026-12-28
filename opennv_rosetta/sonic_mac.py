"""Typed Netberg SONiC MAC-qualified ACL CONFIG_DB subset."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence

from .model import ConfigError
from .native import Statement

PROFILES = {"sonic"}
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,62}")
_MAC = re.compile(r"(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}")
_PORT = re.compile(r"(?:Ethernet[0-9]+|PortChannel[1-9][0-9]{0,3})")
_TABLE_FIELDS = {"policy_desc", "type", "stage", "ports"}
_RULE_FIELDS = {"PACKET_ACTION", "PRIORITY", "SRC_MAC", "DST_MAC", "IP_TYPE"}
_IP_TYPES = {"ANY", "IP", "IPV4", "IPV4ANY", "IPV6ANY", "NON_IPv4", "NON_IPv6"}


def _fail():
    raise ConfigError("Invalid SONiC MAC ACL configuration")


def _name(value):
    return isinstance(value, str) and _NAME.fullmatch(value) is not None


def _uint(value, low, high):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        number = value
    elif isinstance(value, str) and len(value) <= 5 and re.fullmatch(r"0|[1-9][0-9]*", value):
        number = int(value)
    else:
        return None
    return number if low <= number <= high else None


def _mac(value):
    if not isinstance(value, str) or not _MAC.fullmatch(value):
        _fail()
    canonical = value.lower()
    octets = bytes.fromhex(canonical.replace(":", ""))
    if octets[0] & 1:
        _fail()
    return canonical


def _address_family(ip_type, table_type):
    if ip_type is None:
        return
    if ip_type not in _IP_TYPES:
        _fail()
    if table_type == "L3" and ip_type in {"IPV6ANY", "NON_IPv4"}:
        _fail()
    if table_type == "L3V6" and ip_type in {"IPV4", "IPV4ANY", "NON_IPv6"}:
        _fail()


class Projection:
    """Collect only ACL tables selected by an explicit MAC match field.

    Call :meth:`prepare` once before consuming statements. This preselection
    lets the shared parser route only MAC-qualified ACL table names here while
    leaving all ordinary IP ACL rows to ``filter_native``.
    """

    def __init__(self, profile: str):
        if profile != "sonic":
            raise ConfigError("Unsupported SONiC MAC ACL profile")
        self.profile = profile
        self._selected: set[str] = set()
        self._tables: dict[str, dict] = {}
        self._rules: dict[str, dict[str, dict]] = {}

    def prepare(self, statements: Sequence[Statement]) -> None:
        if not isinstance(statements, Sequence) or isinstance(statements, (str, bytes)):
            _fail()
        selected = set()
        for statement in statements:
            if (
                isinstance(statement, Statement)
                and statement.parents == ("ACL_RULE",)
                and isinstance(statement.fields, Mapping)
                and ({"SRC_MAC", "DST_MAC"} & set(statement.fields))
            ):
                if "|" not in statement.command:
                    _fail()
                table, _rule = statement.command.split("|", 1)
                if not _name(table):
                    _fail()
                selected.add(table)
        self._selected = selected

    def consume(self, statement: Statement) -> bool:
        if not isinstance(statement, Statement) or len(statement.parents) != 1:
            return False
        table_name = statement.parents[0]
        if table_name == "ACL_TABLE":
            if statement.command not in self._selected:
                return False
            self._consume_table(statement.command, statement.fields)
            return True
        if table_name != "ACL_RULE" or "|" not in statement.command:
            return False
        name, rule_name = statement.command.split("|", 1)
        if name not in self._selected:
            return False
        self._consume_rule(name, rule_name, statement.fields)
        return True

    def _consume_table(self, name, fields):
        if (
            not _name(name)
            or not isinstance(fields, Mapping)
            or set(fields) - _TABLE_FIELDS
            or fields.get("type") not in {"L3", "L3V6"}
            or fields.get("stage") not in {"ingress", "egress", "INGRESS", "EGRESS"}
            or not isinstance(fields.get("ports"), list)
            or not fields["ports"]
            or not all(isinstance(port, str) and _PORT.fullmatch(port) for port in fields["ports"])
            or len(fields["ports"]) != len(set(fields["ports"]))
        ):
            _fail()
        description = fields.get("policy_desc")
        if description is not None and (
            not isinstance(description, str) or not description or len(description) > 255
        ):
            _fail()
        row = {
            "name": name,
            "type": fields["type"],
            "stage": fields["stage"].upper(),
            "ports": list(fields["ports"]),
        }
        if description is not None:
            row["description"] = description
        previous = self._tables.get(name)
        if previous is not None and previous != row:
            _fail()
        self._tables[name] = row

    def _consume_rule(self, table, name, fields):
        if (
            not _name(table)
            or not _name(name)
            or not isinstance(fields, Mapping)
            or set(fields) - _RULE_FIELDS
            or not (set(fields) & {"SRC_MAC", "DST_MAC"})
            or {"SRC_MAC", "DST_MAC"} <= set(fields)
        ):
            _fail()
        priority = _uint(fields.get("PRIORITY"), 1, 65535)
        action = fields.get("PACKET_ACTION")
        if priority is None or action not in {"DROP", "FORWARD"}:
            _fail()
        ip_type = fields.get("IP_TYPE")
        if ip_type is not None and not isinstance(ip_type, str):
            _fail()
        if table in self._tables:
            _address_family(ip_type, self._tables[table]["type"])
        row = {
            "name": name,
            "priority": priority,
            "action": action.lower(),
        }
        if "SRC_MAC" in fields:
            row["source-mac"] = _mac(fields["SRC_MAC"])
        if "DST_MAC" in fields:
            row["destination-mac"] = _mac(fields["DST_MAC"])
        if ip_type is not None:
            row["ip-type"] = ip_type
        rows = self._rules.setdefault(table, {})
        previous = rows.get(name)
        if previous is not None and previous != row:
            _fail()
        if any(item["priority"] == priority and key != name for key, item in rows.items()):
            _fail()
        rows[name] = row

    def data(self) -> dict | None:
        if not self._selected:
            return None
        if set(self._tables) != self._selected or set(self._rules) != self._selected:
            _fail()
        result = {
            "profile": "sonic",
            "table": [
                {
                    **self._tables[name],
                    "mac-entry": [self._rules[name][key] for key in sorted(self._rules[name])],
                }
                for name in sorted(self._tables)
            ],
        }
        validate(result)
        return result


def validate(data: dict) -> None:
    if (
        not isinstance(data, dict)
        or set(data) != {"profile", "table"}
        or data["profile"] != "sonic"
    ):
        _fail()
    tables = data["table"]
    if not isinstance(tables, list) or not tables:
        _fail()
    names = set()
    for table in tables:
        if not isinstance(table, dict) or set(table) - {
            "name",
            "type",
            "stage",
            "ports",
            "description",
            "mac-entry",
        }:
            _fail()
        name = table.get("name")
        if (
            not _name(name)
            or name in names
            or table.get("type") not in {"L3", "L3V6"}
            or table.get("stage") not in {"INGRESS", "EGRESS"}
        ):
            _fail()
        names.add(name)
        ports = table.get("ports")
        if (
            not isinstance(ports, list)
            or not ports
            or len(ports) != len(set(ports))
            or not all(isinstance(port, str) and _PORT.fullmatch(port) for port in ports)
        ):
            _fail()
        if "description" in table and (
            not isinstance(table["description"], str)
            or not table["description"]
            or len(table["description"]) > 255
        ):
            _fail()
        rules = table.get("mac-entry")
        if not isinstance(rules, list) or not rules:
            _fail()
        rule_names = set()
        priorities = set()
        for rule in rules:
            if not isinstance(rule, dict) or set(rule) - {
                "name",
                "priority",
                "action",
                "source-mac",
                "destination-mac",
                "ip-type",
            }:
                _fail()
            if (
                not _name(rule.get("name"))
                or rule["name"] in rule_names
                or _uint(rule.get("priority"), 1, 65535) is None
                or rule["priority"] in priorities
                or rule.get("action") not in {"drop", "forward"}
                or ("source-mac" in rule) == ("destination-mac" in rule)
            ):
                _fail()
            rule_names.add(rule["name"])
            priorities.add(rule["priority"])
            for field in ("source-mac", "destination-mac"):
                if field in rule and _mac(rule[field]) != rule[field]:
                    _fail()
            if "ip-type" in rule:
                _address_family(rule["ip-type"], table["type"])


def config_db(data: dict) -> dict:
    validate(data)
    table_rows = {}
    rule_rows = {}
    for table in data["table"]:
        row = {
            "type": table["type"],
            "stage": table["stage"].lower(),
            "ports": list(table["ports"]),
        }
        if "description" in table:
            row["policy_desc"] = table["description"]
        table_rows[table["name"]] = row
        for rule in table["mac-entry"]:
            fields = {
                "PACKET_ACTION": rule["action"].upper(),
                "PRIORITY": str(rule["priority"]),
            }
            if "source-mac" in rule:
                fields["SRC_MAC"] = rule["source-mac"]
            if "destination-mac" in rule:
                fields["DST_MAC"] = rule["destination-mac"]
            if "ip-type" in rule:
                fields["IP_TYPE"] = rule["ip-type"]
            rule_rows[f"{table['name']}|{rule['name']}"] = fields
    return {"ACL_TABLE": table_rows, "ACL_RULE": rule_rows}


def render(profile: str, data: dict) -> str:
    if profile != "sonic":
        raise ConfigError("SONiC MAC ACL data requires SONiC")
    return json.dumps(config_db(data), indent=2, ensure_ascii=False) + "\n"
