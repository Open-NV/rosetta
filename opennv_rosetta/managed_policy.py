"""Qualified local IOS XE Catalyst SD-WAN policy definitions and dual-stack Ethernet ACLs."""

from __future__ import annotations

import re

from .model import ConfigError, ip

PROFILE = "iosxe_sdwan"
_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,62}\Z")
_INTEGER = re.compile(r"0|[1-9][0-9]*\Z")
_ACTIONS = {"accept", "drop"}
_DEFAULT_ACTIONS = {"accept", "drop"}


def _fail():
    raise ConfigError("Invalid or unsupported local IOS XE SD-WAN policy setting")


def _name(value):
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        _fail()
    return value


def _number(value, low, high):
    if not isinstance(value, str) or len(value) > len(str(high)) or not _INTEGER.fullmatch(value):
        _fail()
    parsed = int(value)
    if not low <= parsed <= high:
        _fail()
    return parsed


def _once(target, key, value):
    if key in target:
        _fail()
    target[key] = value


def _policy_state(state):
    return state.setdefault(
        "managed-policy", {"policer": {}, "access-list": {}, "ipv6-access-list": {}}
    )


def _path_name(text, kind):
    match = re.fullmatch(re.escape(kind) + r" (\S+)", text)
    return _name(match[1]) if match else None


def _create_named(rows, name, value):
    if name in rows:
        _fail()
    rows[name] = value


def _sequence_number(text):
    match = re.fullmatch(r"sequence (\S+)", text)
    return _number(match[1], 0, 65535) if match else None


_ACL_TYPES = {4: "access-list", 6: "ipv6-access-list"}
_NETWORKS = ("source-ip", "destination-ip")
_OBJECTS = ("source-data-prefix-list", "destination-data-prefix-list")
_TAGS = ("source-tag-instance", "destination-tag-instance")
_INTERVALS = ("source-port", "destination-port", "packet-length")
_NUMBERS = {4: {"protocol": 255, "dscp": 63}, 6: {"next-header": 255, "traffic-class": 63}}
_PORT = re.compile(
    r"(?:GigabitEthernet|TenGigabitEthernet|TwentyFiveGigE|FortyGigabitEthernet|HundredGigE|Ethernet|ge)"
    r"[0-9]+(?:/[0-9]+){0,3}(?:\.[1-9][0-9]{0,4})?",
    re.ASCII,
)


def _intervals(value):
    """A single inclusive interval or an ordered list of individual values."""
    parts = value.split()
    if not parts or len(parts) > 65536:
        _fail()
    result = []
    seen = set()
    for part in parts:
        start, dash, end = part.partition("-")
        number = _number(start, 0, 65535)
        if number in seen:
            _fail()
        seen.add(number)
        row = {"first": number}
        if dash:
            if len(parts) != 1:
                _fail()
            row["last"] = _number(end, number + 1, 65535)
        result.append(row)
    return result


def _match_value(family, key, value):
    if key in _NETWORKS:
        if "/" not in value:
            value = ip(value, family=family) + ("/32" if family == 4 else "/128")
        return ip(value, "network", family)
    if key in _OBJECTS or key in _TAGS:
        return _name(value)
    if key in _INTERVALS:
        return _intervals(value)
    if key in _NUMBERS[family]:
        return _number(value, 0, _NUMBERS[family][key])
    if (key == "tcp" and value == "syn") or (key == "plp" and value in {"high", "low"}):
        return value
    _fail()


def _format_match(key, value):
    if key in _INTERVALS:
        if not isinstance(value, list) or not value:
            _fail()
        values = []
        for pair in value:
            if (
                not isinstance(pair, dict)
                or set(pair) not in ({"first"}, {"first", "last"})
                or any(
                    type(number) is not int or not 0 <= number <= 65535 for number in pair.values()
                )
            ):
                _fail()
            values.append(str(pair["first"]) + (f"-{pair['last']}" if "last" in pair else ""))
        return " ".join(values)
    return str(value)


def _validate_match(family, match):
    if not isinstance(match, dict) or not match:
        _fail()
    for key, value in match.items():
        if key in _NUMBERS[family] and type(value) is not int:
            _fail()
        if _match_value(family, key, _format_match(key, value)) != value:
            _fail()
    if "tcp" in match and match.get("protocol" if family == 4 else "next-header", 6) != 6:
        _fail()


def _condition(sequence, family, line):
    field, space, value = line.partition(" ")
    if not space or "match" not in sequence:
        _fail()
    _once(sequence["match"], field, _match_value(family, field, value.strip()))


def _action_detail(action, line):
    if line == "log":
        _once(action, "log", True)
    elif m := re.fullmatch(r"(count|policer|class)\s+(\S+)", line):
        if m[1] != "count" and action["type"] != "accept":
            _fail()
        _once(action, m[1], _name(m[2]))
    else:
        _fail()


def attach(port, line):
    """SD-WAN interface scope is distinct from IOS ip access-group."""
    m = re.fullmatch(r"(ipv6 )?access-list\s+(\S+)\s+(in|out)", line)
    if not m:
        return False
    family = "ipv6" if m[1] else "ipv4"
    rows = port.setdefault("local-access-group", [])
    if any((r["family"], r["direction"]) == (family, m[3]) for r in rows):
        _fail()
    rows.append({"family": family, "name": _name(m[2]), "direction": m[3]})
    return True


def validate_bindings(port):
    if "local-access-group" not in port:
        return
    bindings = port["local-access-group"]
    if not bindings or not _PORT.fullmatch(port["name"]):
        _fail()
    seen = set()
    for entry in bindings:
        _name(entry["name"])
        key = entry["family"], entry["direction"]
        if key in seen or key[0] not in {"ipv4", "ipv6"} or key[1] not in {"in", "out"}:
            _fail()
        seen.add(key)


def attachment_lines(port):
    for row in port.get("local-access-group", []):
        command = "ipv6 access-list" if row["family"] == "ipv6" else "access-list"
        yield f"  {command} {row['name']} {row['direction']}"


def consume(state, stmt) -> bool:
    """Consume supported children beneath the caller-owned `policy` node."""
    parents = stmt.parents
    line = stmt.command
    if not parents or parents[0] != "policy":
        return False

    policy = _policy_state(state)
    if parents == ("policy",):
        name = _path_name(line, "policer")
        if name is not None:
            _create_named(policy["policer"], name, {"name": name})
            return True
        if line == "policer" or line.startswith("policer "):
            _fail()
        if line == "ipv6":
            _once(state, "local-ipv6-block", True)
            return True

    # Accept both "ipv6 access-list NAME" and the nested "ipv6" submode.
    family = 4
    if parents[1:2] == ("ipv6",):
        parents = ("policy", *parents[2:])
        family = 6
    elif len(parents) >= 2 and parents[1].startswith("ipv6 access-list "):
        parents = ("policy", parents[1][5:], *parents[2:])
        family = 6
    elif len(parents) == 1 and line.startswith("ipv6 access-list "):
        family, line = 6, line[5:]
    table = policy[_ACL_TYPES[family]]
    if len(parents) == 1:
        name = _path_name(line, "access-list")
        if name is not None:
            _create_named(table, name, {"name": name, "policy-sequence": {}})
            return True
        if family == 6 or line == "access-list" or line.startswith("access-list "):
            _fail()
        return False

    if family == 4 and len(parents) == 2 and (name := _path_name(parents[1], "policer")):
        row = policy["policer"].get(name)
        if row is None:
            _fail()
        if match := re.fullmatch(r"rate (\S+)", line):
            # RFC 7951 encodes YANG uint64 leaves as quoted decimal strings.
            _once(row, "rate", str(_number(match[1], 8, 10_000_000_000)))
        elif match := re.fullmatch(r"burst (\S+)", line):
            _once(row, "burst", _number(match[1], 15_000, 10_000_000))
        elif match := re.fullmatch(r"exceed (drop|remark)", line):
            _once(row, "exceed", match[1])
        else:
            _fail()
        return True

    acl = None
    acl_name = None
    if len(parents) >= 2 and (acl_name := _path_name(parents[1], "access-list")):
        acl = table.get(acl_name)
    if acl is None:
        return False

    if len(parents) == 2:
        if match := re.fullmatch(r"default-action (accept|drop)", line):
            _once(acl, "default-action", match[1])
            return True
        if (number := _sequence_number(line)) is not None:
            sequences = acl["policy-sequence"]
            if number in sequences:
                _fail()
            sequences[number] = {"number": number}
            return True
        _fail()

    number = _sequence_number(parents[2]) if len(parents) >= 3 else None
    if number is None or number not in acl["policy-sequence"]:
        _fail()
    sequence = acl["policy-sequence"][number]

    if len(parents) == 3 and (line == "match" or line.startswith("match ")):
        _once(sequence, "match", {})
        if line != "match":
            _condition(sequence, family, line[6:])
        return True
    if len(parents) == 4 and parents[3] == "match":
        _condition(sequence, family, line)
        return True

    if len(parents) == 3 and (match := re.fullmatch(r"action (accept|drop)(?: (.+))?", line)):
        _once(sequence, "action", {"type": match[1]})
        if match[2]:
            _action_detail(sequence["action"], match[2])
        return True
    if len(parents) == 4 and (match := re.fullmatch(r"action (accept|drop)", parents[3])):
        action = sequence.get("action")
        if action is None or action["type"] != match[1]:
            _fail()
        _action_detail(action, line)
        return True
    _fail()


def data(state):
    """Return validated native intent or None when no local policy was consumed."""
    policy = state.get("managed-policy")
    if state.get("local-ipv6-block") and not policy["ipv6-access-list"]:
        _fail()
    if not policy or not any(policy.values()):
        return None
    result = {"profile": PROFILE}
    if policy["policer"]:
        result["policer"] = [policy["policer"][name] for name in sorted(policy["policer"])]
    for kind in _ACL_TYPES.values():
        if not policy[kind]:
            continue
        rows = []
        for name in sorted(policy[kind]):
            acl = policy[kind][name]
            row = {
                "name": name,
                "policy-sequence": [
                    acl["policy-sequence"][n] for n in sorted(acl["policy-sequence"])
                ],
            }
            if "default-action" in acl:
                row["default-action"] = acl["default-action"]
            rows.append(row)
        result[kind] = rows
    validate(result)
    return result


def validate(data):
    if not isinstance(data, dict) or data.get("profile") != PROFILE:
        _fail()
    if set(data) - {"profile", "policer", *_ACL_TYPES.values()} or len(data) < 2:
        _fail()

    policer_rows = data.get("policer", [])
    if not isinstance(policer_rows, list) or ("policer" in data and not policer_rows):
        _fail()
    policers = {}
    for row in policer_rows:
        if not isinstance(row, dict) or set(row) != {"name", "rate", "burst", "exceed"}:
            _fail()
        name = _name(row["name"])
        if name in policers:
            _fail()
        _number(row["rate"], 8, 10_000_000_000)
        if type(row["burst"]) is not int or not 15_000 <= row["burst"] <= 10_000_000:
            _fail()
        if not isinstance(row["exceed"], str) or row["exceed"] not in {"drop", "remark"}:
            _fail()
        policers[name] = row

    for family, kind in _ACL_TYPES.items():
        if kind in data:
            _validate_acls(family, data[kind], policers)


def _validate_acls(family, acl_rows, policers):
    if not isinstance(acl_rows, list) or not acl_rows:
        _fail()
    acl_names = set()
    for acl in acl_rows:
        if not isinstance(acl, dict) or set(acl) - {"name", "policy-sequence", "default-action"}:
            _fail()
        name = _name(acl.get("name"))
        if name in acl_names:
            _fail()
        acl_names.add(name)
        if "default-action" in acl and (
            not isinstance(acl["default-action"], str)
            or acl["default-action"] not in _DEFAULT_ACTIONS
        ):
            _fail()
        sequences = acl.get("policy-sequence")
        if not isinstance(sequences, list) or not sequences:
            _fail()
        numbers = set()
        for seq in sequences:
            if not isinstance(seq, dict) or set(seq) != {"number", "match", "action"}:
                _fail()
            number = seq["number"]
            if type(number) is not int or not 0 <= number <= 65535 or number in numbers:
                _fail()
            numbers.add(number)
            _validate_match(family, seq["match"])
            action = seq["action"]
            if (
                not isinstance(action, dict)
                or not isinstance(action.get("type"), str)
                or action["type"] not in _ACTIONS
            ):
                _fail()
            if set(action) - {"type", "log", "count", "policer", "class"}:
                _fail()
            if "log" in action and action["log"] is not True:
                _fail()
            if "count" in action:
                _name(action["count"])
            if "class" in action:
                _name(action["class"])
                if action["type"] != "accept":
                    _fail()
            if "policer" in action:
                if action["type"] != "accept" or _name(action["policer"]) not in policers:
                    _fail()


def lines(data):
    """Render policy children with their native indentation, excluding `policy`."""
    validate(data)
    result = []
    for row in sorted(data.get("policer", []), key=lambda item: item["name"]):
        result.append(f" policer {row['name']}")
        for key in ("burst", "rate", "exceed"):
            result.append(f"  {key} {row[key]}")
    result.extend(_acl_lines(data.get("access-list", []), 4))
    if "ipv6-access-list" in data:
        result.append(" ipv6")
        result.extend(" " + command for command in _acl_lines(data["ipv6-access-list"], 6))
    return result


def _acl_lines(acls, family):
    result = []
    fields = (*_NETWORKS, *_OBJECTS, *_TAGS, *_NUMBERS[family], *_INTERVALS, "tcp", "plp")
    for acl in sorted(acls, key=lambda item: item["name"]):
        result.append(f" access-list {acl['name']}")
        for seq in sorted(acl["policy-sequence"], key=lambda item: item["number"]):
            result.append(f"  sequence {seq['number']}")
            result.append("   match")
            for key in fields:
                if key in seq["match"]:
                    result.append(f"    {key} {_format_match(key, seq['match'][key])}")
            action = seq["action"]
            result.append(f"   action {action['type']}")
            if "count" in action:
                result.append(f"    count {action['count']}")
            if "log" in action:
                result.append("    log")
            for field in ("class", "policer"):
                if field in action:
                    result.append(f"    {field} {action[field]}")
        if "default-action" in acl:
            result.append(f"  default-action {acl['default-action']}")
    return result


def review(data):
    validate(data)
    issues = set()
    if data.get("policer"):
        issues.add("iosxe-sdwan-policer-rate-burst-and-interface-review-required")
    if any(data.get(k) for k in _ACL_TYPES.values()):
        issues.add("iosxe-sdwan-local-policy-attachment-and-implicit-drop-review-required")
    if any(
        set(sequence["match"]) & set(_TAGS)
        for kind in _ACL_TYPES.values()
        for acl in data.get(kind, [])
        for sequence in acl["policy-sequence"]
    ):
        issues.add("sdwan-local-tag-instance-controller-definition-review-required")
    for kind in _ACL_TYPES.values():
        for acl in data.get(kind, []):
            for seq in acl["policy-sequence"]:
                if "class" in seq["action"]:
                    issues.add("sdwan-local-policy-qos-class-review-required")
                if set(seq["match"]) & {"source-port", "destination-port"} and seq["match"].get(
                    "protocol", seq["match"].get("next-header")
                ) not in {6, 17}:
                    issues.add("sdwan-local-policy-port-protocol-review-required")
    return issues
