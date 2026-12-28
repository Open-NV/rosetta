"""Qualified local IOS XE Catalyst SD-WAN policy definitions and IPv4 ACLs."""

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
    return state.setdefault("managed-policy", {"policer": {}, "access-list": {}})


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
        name = _path_name(line, "access-list")
        if name is not None:
            _create_named(policy["access-list"], name, {"name": name, "policy-sequence": {}})
            return True
        if line == "access-list" or line.startswith("access-list "):
            _fail()
        # Other policy families are dispatched separately by the caller.
        return False

    if len(parents) == 2 and (name := _path_name(parents[1], "policer")):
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
        acl = policy["access-list"].get(acl_name)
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

    if len(parents) == 3 and line == "match":
        _once(sequence, "match", {})
        return True
    if len(parents) == 4 and parents[3] == "match":
        if line.startswith("source-ip ") or line.startswith("destination-ip "):
            field, value = line.split(maxsplit=1)
            target = sequence.get("match")
            if target is None:
                _fail()
            _once(target, field, ip(value, "network", 4))
            return True
        _fail()

    if len(parents) == 3 and (match := re.fullmatch(r"action (accept|drop)", line)):
        _once(sequence, "action", {"type": match[1]})
        return True
    if len(parents) == 4 and (match := re.fullmatch(r"action (accept|drop)", parents[3])):
        action = sequence.get("action")
        if action is None or action["type"] != match[1]:
            _fail()
        if line == "log":
            _once(action, "log", True)
            return True
        if count := re.fullmatch(r"count (\S+)", line):
            _once(action, "count", _name(count[1]))
            return True
        if policer := re.fullmatch(r"policer (\S+)", line):
            if action["type"] != "accept":
                _fail()
            _once(action, "policer", _name(policer[1]))
            return True
        _fail()

    _fail()


def data(state):
    """Return validated native intent or None when no local policy was consumed."""
    policy = state.get("managed-policy")
    if not policy or not (policy["policer"] or policy["access-list"]):
        return None
    result = {"profile": PROFILE}
    if policy["policer"]:
        result["policer"] = [policy["policer"][name] for name in sorted(policy["policer"])]
    if policy["access-list"]:
        rows = []
        for name in sorted(policy["access-list"]):
            acl = policy["access-list"][name]
            row = {
                "name": name,
                "policy-sequence": [
                    acl["policy-sequence"][n] for n in sorted(acl["policy-sequence"])
                ],
            }
            if "default-action" in acl:
                row["default-action"] = acl["default-action"]
            rows.append(row)
        result["access-list"] = rows
    validate(result)
    return result


def validate(data):
    if not isinstance(data, dict) or data.get("profile") != PROFILE:
        _fail()
    if set(data) - {"profile", "policer", "access-list"} or len(data) < 2:
        _fail()

    policer_rows = data.get("policer", [])
    acl_rows = data.get("access-list", [])
    if not isinstance(policer_rows, list) or not isinstance(acl_rows, list):
        _fail()
    if ("policer" in data and not policer_rows) or ("access-list" in data and not acl_rows):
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
            match = seq["match"]
            if (
                not isinstance(match, dict)
                or not match
                or set(match) - {"source-ip", "destination-ip"}
            ):
                _fail()
            for key, prefix in match.items():
                if not isinstance(prefix, str) or ip(prefix, "network", 4) != prefix:
                    _fail()
            action = seq["action"]
            if (
                not isinstance(action, dict)
                or not isinstance(action.get("type"), str)
                or action["type"] not in _ACTIONS
            ):
                _fail()
            if set(action) - {"type", "log", "count", "policer"}:
                _fail()
            if "log" in action and action["log"] is not True:
                _fail()
            if "count" in action:
                _name(action["count"])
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
    for acl in sorted(data.get("access-list", []), key=lambda item: item["name"]):
        result.append(f" access-list {acl['name']}")
        for seq in sorted(acl["policy-sequence"], key=lambda item: item["number"]):
            result.append(f"  sequence {seq['number']}")
            result.append("   match")
            for key in ("source-ip", "destination-ip"):
                if key in seq["match"]:
                    result.append(f"    {key} {seq['match'][key]}")
            action = seq["action"]
            result.append(f"   action {action['type']}")
            if "count" in action:
                result.append(f"    count {action['count']}")
            if "log" in action:
                result.append("    log")
            if "policer" in action:
                result.append(f"    policer {action['policer']}")
        if "default-action" in acl:
            result.append(f"  default-action {acl['default-action']}")
    return result


def review(data):
    validate(data)
    issues = set()
    if data.get("policer"):
        issues.add("iosxe-sdwan-policer-rate-burst-and-interface-review-required")
    if data.get("access-list"):
        issues.add("iosxe-sdwan-local-policy-attachment-and-implicit-drop-review-required")
    return issues
