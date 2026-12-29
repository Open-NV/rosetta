"""Strict VyOS bridge-filter subset for MAC, interface, and transport matches."""

from __future__ import annotations

import re

from .model import ConfigError
from .vyos_bridge import NAME, PORT

PROFILES = {"vyos"}
_HOOKS = {"forward", "input", "output", "prerouting"}
_ACTIONS = {"accept", "drop"}
_FIELDS = {
    "action",
    "source-mac-address",
    "source-mac-address-mask",
    "destination-mac-address",
    "destination-mac-address-mask",
    "inbound-interface",
    "outbound-interface",
    "protocol",
    "source-port",
    "destination-port",
}
_MAC = re.compile(r"(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}")
_PROTOCOLS = {"tcp", "udp", "tcp_udp"}


def _fail(message: str = "Unsupported VyOS bridge MAC-filter configuration") -> None:
    raise ConfigError(message)


def _mac(value: object, label: str) -> str:
    if not isinstance(value, str) or not _MAC.fullmatch(value):
        _fail(f"Invalid {label} MAC address")
    return value.lower()


def _number(value: object) -> int:
    if not isinstance(value, str) or not re.fullmatch(r"[1-9][0-9]{0,5}", value):
        _fail("Bridge firewall rule number must be 1 through 999999")
    result = int(value)
    if result > 999999:
        _fail("Bridge firewall rule number must be 1 through 999999")
    return result


def _interface(value: object, label: str) -> str:
    if not isinstance(value, str):
        _fail(f"Invalid {label} interface name")
    member = PORT.fullmatch(value)
    if not NAME.fullmatch(value) and not (member and (member[1] is None or int(member[1]) <= 4094)):
        _fail(f"Invalid {label} interface name")
    return value


def _port(value: object, label: str) -> int:
    if not isinstance(value, str) or not re.fullmatch(r"[1-9][0-9]{0,4}", value):
        _fail(f"Invalid {label} port")
    result = int(value)
    if result > 65535:
        _fail(f"Invalid {label} port")
    return result


def _chain(data: dict, hook: str) -> dict:
    for row in data["filter-set"]:
        if row["hook"] == hook:
            return row
    row = {"hook": hook, "bridge-rule": []}
    data["filter-set"].append(row)
    return row


def _rule(chain: dict, number: int) -> dict:
    for row in chain["bridge-rule"]:
        if row["number"] == number:
            return row
    row = {"number": number, "command-order": []}
    chain["bridge-rule"].append(row)
    return row


def _set_field(row: dict, field: str, value: object) -> None:
    if field in row:
        _fail("Duplicate bridge firewall rule setting")
    row[field] = value
    row["command-order"].append(field)


class Projection:
    """Collect base bridge filters with a lossless, bounded criterion subset."""

    def __init__(self, profile: str):
        if not isinstance(profile, str) or profile not in PROFILES:
            _fail("Bridge MAC filters are supported only for VyOS")
        self.profile = profile
        self.settings = {"profile": profile, "filter-set": []}

    def consume(self, stmt) -> bool:
        fields = stmt.fields
        if not isinstance(fields, tuple) or len(fields) < 3 or fields[0] not in {"set", "delete"}:
            return False
        if fields[1:3] != ("firewall", "bridge"):
            return False
        if fields[0] == "delete":
            _fail("Bridge-filter delete commands are not candidate settings")
        if len(fields) < 6 or fields[3] not in _HOOKS or fields[4] != "filter":
            return False

        hook = fields[3]
        tail = fields[5:]
        chain = _chain(self.settings, hook)
        if tail[0] == "default-action":
            if len(tail) != 2 or tail[1] not in _ACTIONS:
                _fail("Unsupported bridge firewall default action")
            if "default-action" in chain:
                _fail("Duplicate bridge firewall default action")
            chain["default-action"] = tail[1]
            return True

        if tail[0] != "rule" or len(tail) < 4:
            _fail("Unsupported bridge firewall filter path")
        number = _number(tail[1])
        rule = _rule(chain, number)
        path = tail[2:]
        if path[0] == "action":
            if len(path) != 2 or path[1] not in _ACTIONS:
                _fail("Only bridge firewall accept and drop actions are modeled")
            _set_field(rule, "action", path[1])
            return True
        if path[0] == "protocol":
            if len(path) != 2 or path[1] not in _PROTOCOLS:
                _fail("Only TCP and UDP bridge protocols are modeled")
            _set_field(rule, "protocol", path[1])
            return True
        if path[0] in {"inbound-interface", "outbound-interface"}:
            field = path[0]
            if len(path) != 3 or path[1] != "name":
                _fail("Only exact bridge firewall interface names are modeled")
            if field == "inbound-interface" and hook not in {"forward", "input", "prerouting"}:
                _fail("Inbound interface criteria are unsupported at this bridge hook")
            if field == "outbound-interface" and hook not in {"forward", "output"}:
                _fail("Outbound interface criteria are unsupported at this bridge hook")
            _set_field(rule, field, _interface(path[2], field))
            return True
        if path[0] in {"source", "destination"} and len(path) == 3 and path[1] == "port":
            field = path[0] + "-port"
            _set_field(rule, field, _port(path[2], field))
            return True
        if len(path) != 3 or path[0] not in {"source", "destination"}:
            _fail("Unsupported criterion in a MAC-filter rule")
        side, match_kind, value = path
        if match_kind not in {"mac-address", "mac-address-mask"}:
            _fail("Only source and destination MAC criteria are modeled")
        key = f"{side}-{match_kind}"
        _set_field(rule, key, _mac(value, key))
        return True

    def data(self) -> dict | None:
        if not self.settings["filter-set"]:
            return None
        return validate(self.settings)


def validate(data: dict) -> dict:
    if not isinstance(data, dict) or data.get("profile") != "vyos":
        _fail("Bridge MAC-filter data requires the VyOS profile")
    if set(data) != {"profile", "filter-set"}:
        _fail("Invalid VyOS bridge-filter fields")
    chains = data["filter-set"]
    if not isinstance(chains, list) or not chains:
        _fail("At least one bridge filter set is required")

    seen_hooks = set()
    checked_chains = []
    for chain in chains:
        if not isinstance(chain, dict) or set(chain) != {
            "hook",
            "default-action",
            "bridge-rule",
        }:
            _fail("Each modeled bridge filter requires a hook, default action, and rules")
        hook = chain["hook"]
        if not isinstance(hook, str) or hook not in _HOOKS or hook in seen_hooks:
            _fail("Invalid or duplicate bridge filter hook")
        seen_hooks.add(hook)
        if not isinstance(chain["default-action"], str) or chain["default-action"] not in _ACTIONS:
            _fail("Unsupported bridge filter default action")
        rows = chain["bridge-rule"]
        if not isinstance(rows, list) or not rows:
            _fail("A bridge MAC filter must contain at least one rule")

        checked_rows = []
        seen_numbers = set()
        previous = 0
        for row in rows:
            if not isinstance(row, dict):
                _fail("Invalid bridge filter rule")
            allowed = {"number", "action", "command-order", *(_FIELDS - {"action"})}
            if set(row) - allowed or not {"number", "action", "command-order"} <= set(row):
                _fail("Invalid bridge filter rule fields")
            number = row["number"]
            if type(number) is not int or not 1 <= number <= 999999:
                _fail("Bridge firewall rule number must be 1 through 999999")
            if number in seen_numbers or number <= previous:
                _fail("Bridge firewall rule numbers must be unique and increasing")
            seen_numbers.add(number)
            previous = number
            if not isinstance(row["action"], str) or row["action"] not in _ACTIONS:
                _fail("Only bridge firewall accept and drop actions are modeled")

            criteria = {}
            for side in ("source", "destination"):
                address_key = f"{side}-mac-address"
                mask_key = f"{side}-mac-address-mask"
                if mask_key in row and address_key not in row:
                    _fail("A MAC mask requires a matching MAC address")
                if address_key in row:
                    criteria[address_key] = _mac(row[address_key], address_key)
                if mask_key in row:
                    mask = _mac(row[mask_key], mask_key)
                    if mask == "00:00:00:00:00:00":
                        _fail("An all-zero MAC mask matches every address")
                    criteria[mask_key] = mask
            for field in ("inbound-interface", "outbound-interface"):
                if field in row:
                    allowed_hooks = (
                        {"forward", "input", "prerouting"}
                        if field == "inbound-interface"
                        else {"forward", "output"}
                    )
                    if hook not in allowed_hooks:
                        _fail(f"{field} is unsupported at the {hook} hook")
                    criteria[field] = _interface(row[field], field)
            protocol = row.get("protocol")
            if protocol is not None:
                if not isinstance(protocol, str) or protocol not in _PROTOCOLS:
                    _fail("Only TCP and UDP bridge protocols are modeled")
                criteria["protocol"] = protocol
            has_ports = False
            for field in ("source-port", "destination-port"):
                if field in row:
                    value = row[field]
                    if type(value) is not int or not 1 <= value <= 65535:
                        _fail(f"Invalid {field}")
                    criteria[field] = value
                    has_ports = True
            if has_ports and protocol not in _PROTOCOLS:
                _fail("Transport ports require an explicit TCP or UDP protocol")
            if not criteria:
                _fail("Every modeled rule must contain a supported match criterion")

            order = row["command-order"]
            expected = {"action", *criteria}
            if (
                set(row) - {"number", "command-order"} != expected
                or not isinstance(order, list)
                or any(not isinstance(item, str) for item in order)
                or len(order) != len(set(order))
                or set(order) != expected
            ):
                _fail("Bridge rule command order does not match its settings")
            checked_rows.append(
                {
                    "number": number,
                    **{field: row[field] for field in order},
                    "command-order": list(order),
                }
            )
        checked_chains.append(
            {
                "hook": hook,
                "default-action": chain["default-action"],
                "bridge-rule": checked_rows,
            }
        )
    return {"profile": "vyos", "filter-set": checked_chains}


def render(profile: str, data: dict) -> str:
    checked = validate(data)
    if profile != "vyos" or checked["profile"] != profile:
        _fail("VyOS bridge filters cannot be rendered for another profile")
    output = []
    for chain in checked["filter-set"]:
        root = f"set firewall bridge {chain['hook']} filter"
        output.append(f"{root} default-action {chain['default-action']}\n")
        for row in chain["bridge-rule"]:
            base = f"{root} rule {row['number']}"
            for field in row["command-order"]:
                value = row[field]
                if field == "action":
                    output.append(f"{base} action {value}\n")
                elif field == "protocol":
                    output.append(f"{base} protocol {value}\n")
                elif field in {"inbound-interface", "outbound-interface"}:
                    output.append(f"{base} {field} name {value}\n")
                elif field in {"source-port", "destination-port"}:
                    side = field.removesuffix("-port")
                    output.append(f"{base} {side} port {value}\n")
                else:
                    side, criterion = field.split("-", 1)
                    output.append(f"{base} {side} {criterion} {value}\n")
    return "".join(output)
