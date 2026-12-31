"""Replay the switch's host-facing filters without starting a guest."""

import ipaddress
import json
from copy import deepcopy
from pathlib import Path

import pytest

from lab.sonic.first_hop import run
from opennv_rosetta import ConfigError, check_device, merge, parse, translate

ROOT = Path(__file__).resolve().parents[2]
RECORD = ROOT / "fixtures/captures/sonic/first-hop/trial.json"
PLAN = run.inputs()
CASES = PLAN["cases"]
SHADOW = "sonic-first-hop-higher-priority-forward-or-redirect"
HEADERS = "sonic-first-hop-extension-headers-and-fragments-unverified"
ROUTER = "sonic-router-advertisement-port-trust-review-required"
SERVER = "sonic-dhcpv6-server-and-relay-path-review-required"


def fields(rule, family):
    """Compare native selectors to simulated hardware, independently of Rosetta."""
    result = {}
    for name, value in rule.items():
        if name in {"priority", "PACKET_ACTION"}:
            continue
        if name in {"IP_PROTOCOL", "NEXT_HEADER"}:
            name = "IPV6_NEXT_HEADER" if family == "L3V6" else "IP_PROTOCOL"
        if name == "VLAN_ID":
            name = "OUTER_VLAN_ID"
        if name in {"SRC_IPV6", "DST_IPV6"}:
            net = ipaddress.IPv6Network(value)
            mask = str(net.netmask)
            value = str(net.network_address)
        elif name in {"L4_SRC_PORT", "L4_DST_PORT"}:
            mask = "0xffff"
        elif name == "OUTER_VLAN_ID":
            mask = "0xfff"
        else:
            assert name in {
                "IP_PROTOCOL",
                "IPV6_NEXT_HEADER",
                "ICMPV6_TYPE",
                "ICMPV6_CODE",
                "ICMP_TYPE",
                "ICMP_CODE",
            }
            mask = "0xff"
        result["FIELD_" + name] = f"{value}&mask:{mask}"
    return result


def test_trial_identity_and_scope():
    data = json.loads(RECORD.read_text())
    assert data["image_config_id"] == run.IMAGE
    assert data["archive_sha256"] == run.PIN["artifact_sha256"]
    assert data["source_revision"] == run.PIN["source_revision"]
    assert data["inputs_sha256"] == run.digests()
    assert data["network"] == "none" and data["removed"] is True
    assert data["tap"] is True and data["forwarding_tested"] is False
    observed = data["observation"]
    assert set(observed["ports"]) == {"Ethernet0", "Ethernet4", "Ethernet8", "Ethernet12"}
    assert len(set(observed["ports"].values())) == 4
    assert [s["id"] for s in observed["steps"]] == list(CASES)
    assert len(CASES) == 13
    example = ROOT / "examples/sonic-host-filters.json"
    assert json.loads(example.read_text()) == CASES["sonic-fhs-combined"]


@pytest.mark.parametrize("case_id", CASES)
def test_readback_and_programming(case_id):
    step = next(
        s for s in json.loads(RECORD.read_text())["observation"]["steps"] if s["id"] == case_id
    )
    native = CASES[case_id]
    assert step["readback"] == native
    text = json.dumps(native)
    device = parse("sonic", text)
    assert json.loads(translate("sonic", device)) == native
    assert merge(device, device) == device
    result = check_device("sonic", text, readback=json.dumps(step["readback"]))
    assert result.comparison in {"identical", "equivalent-model"}
    issues = set(result.candidate.issues)
    guard = not case_id.endswith("-control")
    assert (HEADERS in issues) == guard
    assert (ROUTER in issues) == ("fhs-ra" in case_id or case_id.endswith("-combined"))
    assert (SERVER in issues) == ("dhcpv6" in case_id or case_id.endswith("-combined"))
    assert SHADOW not in issues
    (table,) = native["ACL_TABLE"].values()
    assert step["table_status"] == "Active"
    assert step["rule_status"] == dict.fromkeys(native["ACL_RULE"], "Active")
    assert step["removed"] is True
    assert step["oper"] == dict.fromkeys(PLAN["ports"], "up")
    bound = {p: g for p, g in step["ingress"].items() if g not in (None, "oid:0x0")}
    assert set(bound) == set(table["ports"])
    assert len(step["members"]) == len(bound) == len(set(bound.values()))
    assert {v["ACL_TABLE_GROUP_ID"] for v in step["members"].values()} == set(bound.values())
    (table_id,) = step["stages"]
    assert step["stages"][table_id] == "SAI_ACL_STAGE_INGRESS"
    assert {v["ACL_TABLE_ID"] for v in step["members"].values()} == {table_id}
    by_priority = {e["PRIORITY"]: e for e in step["entries"].values()}
    assert len(by_priority) == len(native["ACL_RULE"]) == len(step["entries"])
    for rule in native["ACL_RULE"].values():
        entry = by_priority[rule["priority"]]
        assert entry["TABLE_ID"] == table_id and entry["ADMIN_STATE"] == "true"
        assert {k: v for k, v in entry.items() if k.startswith("FIELD_")} == fields(
            rule, table["type"]
        )
        assert {
            k: v for k, v in entry.items() if k.startswith("ACTION_") and k != "ACTION_COUNTER"
        } == {"ACTION_PACKET_ACTION": "SAI_PACKET_ACTION_" + rule["PACKET_ACTION"]}


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("VLAN_ID", "221"),
        ("ICMPV6_CODE", "1"),
        ("ICMPV6_TYPE", "133"),
        ("PACKET_ACTION", "FORWARD"),
    ],
)
def test_changed_rule_is_not_safe_to_merge(field, value):
    native = deepcopy(CASES["sonic-fhs-combined"])
    before = json.dumps(native)
    native["ACL_RULE"]["CLIENT6|DENY_RA"][field] = value
    after = json.dumps(native)
    assert check_device("sonic", before, readback=after).comparison == "different"
    with pytest.raises(ConfigError):
        merge(parse("sonic", before), parse("sonic", after))


@pytest.mark.parametrize(
    ("qualifiers", "priority", "expected"),
    [
        ({"IP_TYPE": "IPV6ANY"}, "3100", True),
        ({"IP_PROTOCOL": "58"}, "3100", True),
        ({"NEXT_HEADER": "58", "VLAN_ID": "220"}, "3100", True),
        ({"NEXT_HEADER": "58", "VLAN_ID": "221"}, "3100", False),
        ({"NEXT_HEADER": "58", "ICMPV6_TYPE": "135"}, "3100", False),
        ({"NEXT_HEADER": "58"}, "2901", False),
    ],
)
def test_higher_priority_permit_on_same_port(qualifiers, priority, expected):
    native = deepcopy(CASES["sonic-fhs-combined"])
    native["ACL_RULE"]["CLIENT6|ALLOW"] = {
        "priority": priority,
        "PACKET_ACTION": "FORWARD",
        **qualifiers,
    }
    issues = check_device("sonic", json.dumps(native)).candidate.issues
    assert (SHADOW in issues) == expected
    assert "sonic-first-hop-outer-vlan-scope-review-required" in issues
    assert "sonic-first-hop-limited-match-review-required" in issues


@pytest.mark.parametrize("mutation", ["egress", "permit", "solicit", "client"])
def test_unrelated_rules_are_not_guard_rules(mutation):
    native = deepcopy(CASES["sonic-fhs-ra"])
    row = native["ACL_RULE"]["CLIENT6|DENY_RA"]
    if mutation == "egress":
        native["ACL_TABLE"]["CLIENT6"]["stage"] = "EGRESS"
    elif mutation == "permit":
        row["PACKET_ACTION"] = "FORWARD"
    elif mutation == "solicit":
        row["ICMPV6_TYPE"] = "133"
    else:
        del row["ICMPV6_TYPE"]
        row.update(NEXT_HEADER="17", L4_SRC_PORT="546", L4_DST_PORT="547")
    assert {HEADERS, ROUTER, SERVER}.isdisjoint(
        check_device("sonic", json.dumps(native)).candidate.issues
    )


@pytest.mark.parametrize("source", ["547", "10547", None])
def test_dhcpv6_server_source_is_not_fixed(source):
    native = deepcopy(CASES["sonic-fhs-dhcpv6-client"])
    row = native["ACL_RULE"]["CLIENT6|DENY_SERVER"]
    if source is None:
        del row["L4_SRC_PORT"]
    else:
        row["L4_SRC_PORT"] = source
    issues = check_device("sonic", json.dumps(native)).candidate.issues
    assert SERVER in issues
    assert ("sonic-dhcpv6-alternate-source-ports-unverified" in issues) == (source is not None)
