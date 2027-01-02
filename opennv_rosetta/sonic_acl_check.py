"""Compare a SONiC ACL configuration with saved CONFIG_DB and STATE_DB observations."""

import json

from .model import ROOT, ConfigError
from .native import decode_json
from .parsers import parse


def _require(ok):
    if not ok:
        raise ConfigError("Incomplete SONiC ACL observation")


def _scope(data):
    # Restrict parsing to the ACL slice. A full switch can have unrelated
    # PORT settings and other tables outside this projection.
    _require(isinstance(data, dict))
    _require({k for k in data if k.startswith("ACL_")} == {"ACL_RULE", "ACL_TABLE"})
    result = {key: data[key] for key in ("ACL_TABLE", "ACL_RULE")}
    _require(all(isinstance(value, dict) and value for value in result.values()))
    model = parse("sonic", json.dumps(result))[ROOT]["packet-filters"]
    _require(
        all(
            rule["action"] in ("accept", "drop")
            for table in model["access-list"]
            for rule in table["rule"]
        )
    )
    return result


def _ipv6_headers(desired, observed):
    """Compare the three captured header bytes by priority within one L3V6 table."""
    _require(isinstance(observed, dict) and len(desired["ACL_TABLE"]) == 1)
    table = next(iter(desired["ACL_TABLE"].values()))
    _require(table.get("type") == "L3V6")
    fields = {
        "NEXT_HEADER": "IPV6_NEXT_HEADER",
        "ICMPV6_TYPE": "ICMPV6_TYPE",
        "ICMPV6_CODE": "ICMPV6_CODE",
    }
    expected = {}
    for rule in desired["ACL_RULE"].values():
        priority = str(rule["priority"])
        _require(priority not in expected and "IP_PROTOCOL" not in rule)
        expected[priority] = {
            field: f"{rule[key]}&mask:0xff" for key, field in fields.items() if key in rule
        }
    for priority, row in observed.items():
        _require(priority.isdecimal() and isinstance(row, dict))
        _require(set(row) <= set(fields.values()) and all(isinstance(v, str) for v in row.values()))
    return {
        "expected": len(expected),
        "missing": len(expected.keys() - observed.keys()),
        "unexpected": len(observed.keys() - expected.keys()),
        "changed": sum(expected[k] != observed[k] for k in expected.keys() & observed.keys()),
    }


def _check(expected, sample):
    _require(isinstance(sample, dict))
    if "observation" in sample:
        _require(not sample.keys() & {"config_readback", "state_db", "header_matches"})
        sample = sample["observation"]
    desired = _scope(expected)
    actual = _scope(sample["config_readback"])
    status = sample["state_db"]
    _require(isinstance(status, dict) and set(status) == {"tables", "rules"})
    checks = {}
    for key, group in (("ACL_TABLE", "tables"), ("ACL_RULE", "rules")):
        targets, rows, state = desired[key], actual[key], status[group]
        _require(isinstance(state, dict))
        for row in state.values():
            _require(isinstance(row, dict) and isinstance(row.get("status"), str) and row["status"])
        shared = targets.keys() & rows.keys()
        checks[group] = {
            "expected": len(targets),
            "missing": len(targets.keys() - rows.keys()),
            "unexpected": len(rows.keys() - targets.keys()),
            "changed": sum(targets[k] != rows[k] for k in shared),
            "missing_status": len(targets.keys() - state.keys()),
            "unexpected_status": len(state.keys() - targets.keys()),
            "not_active": sum(
                state[k]["status"] != "Active" for k in targets.keys() & state.keys()
            ),
        }
    if "header_matches" in sample:
        checks["ipv6_headers"] = _ipv6_headers(desired, sample["header_matches"])
    return {
        "passed_known_checks": not any(
            value for row in checks.values() for key, value in row.items() if key != "expected"
        ),
        **checks,
        "forwarding_verified": False,
    }


def check_sonic_acl(configuration, observation):
    """Check exact saved ACL rows and status. Never expose raw input in the report."""
    try:
        _require(isinstance(configuration, str) and isinstance(observation, str))
        return _check(decode_json(configuration), decode_json(observation))
    except (ConfigError, TypeError, KeyError, ValueError, AttributeError, RecursionError):
        raise ConfigError("Cannot validate SONiC ACL configuration and status") from None
