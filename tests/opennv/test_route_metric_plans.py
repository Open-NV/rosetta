"""Keep guest probes, documentation cases and independent policy expectations aligned."""

import json
from pathlib import Path

import pytest

from lab.c8000v import replay_policy
from opennv_rosetta import ROOT, check_device, parse, translate
from opennv_rosetta.references import check_references

BASE = Path(__file__).resolve().parents[2]
XE = replay_policy.SOURCE.read_text(encoding="ascii")


def research(profile):
    return {
        case["id"]: case["native"]
        for case in json.loads((BASE / f"fixtures/research/{profile}.json").read_text())
    }


def test_policy_inputs_are_the_reviewed_native_cases():
    assert XE == research("iosxe")["iosxe-policy-metric-dual-stack"]
    vyos = research("vyos")
    variants = (
        "zero",
        "scalar",
        "maximum",
        "increase",
        "decrease",
        "rtt",
        "increase-rtt",
        "decrease-rtt",
    )
    assert (
        "".join(vyos["vyos-policy-metric-" + name] for name in variants)
        == (BASE / "lab/vyos/metric/candidate.set").read_text()
    )
    plan = json.loads((BASE / "lab/eos/campaign/route-metric-v2.json").read_text())
    examples = research("eos")
    for index, variant in (
        (0, "increase"),
        (1, "decrease"),
        (3, "minimum"),
        (4, "maximum"),
        (5, "zero"),
    ):
        assert (
            "\n".join(plan["cases"][index]["expected"]) + "\n"
            == examples["eos-policy-metric-" + variant]
        )


def test_catalyst_policy_has_ordered_filters_and_distinct_permit_actions():
    model = parse("iosxe", XE)
    assert not check_references(model)
    assert parse("iosxe", translate("iosxe", model)) == model
    policy = model[ROOT]["routing-policy"]
    assert len(policy["prefix-list"]) == 2
    ipv4, ipv6 = policy["prefix-list"]
    for prefix, family, network, lower, upper, high in (
        (ipv4, "ipv4", "198.51.100.0/24", 26, 30, 32),
        (ipv6, "ipv6", "2001:db8:1200::/48", 56, 64, 128),
    ):
        assert prefix["family"] == family
        assert prefix["rule"] == [
            {"sequence": 10, "action": "permit", "prefix": network, "ge": lower, "le": upper},
            {"sequence": 20, "action": "deny", "prefix": network, "le": high},
        ]
    assert {
        (item["kind"], item["name"]): [
            (row["position"], row["action"], row["member"]) for row in item["filter-rule"]
        ]
        for item in policy["bgp-filter"]
    } == {
        ("as-path", "20"): [(1, "deny", ["_64514_"]), (2, "permit", [".*"])],
        ("community", "20"): [(1, "permit", ["425984001"]), (2, "deny", ["internet"])],
    }
    ipv4_map, ipv6_map = policy["route-map"]
    assert ipv4_map["name"] == "LAB-IN" and ipv6_map["name"] == "LAB-V6-IN"
    assert ipv4_map["statement"] == [
        {
            "sequence": 10,
            "action": "permit",
            "match-ipv4-prefix-list": "LAB-V4",
            "match-as-path": "20",
            "match-community": "20",
            "local-preference": 180,
        },
        {"sequence": 100, "action": "deny"},
    ]
    assert ipv6_map["statement"] == [
        {
            "sequence": 20,
            "action": "permit",
            "match-ipv6-prefix-list": "LAB-V6",
            "set-metric": {"profile": "iosxe", "operation": "replace", "value": 75},
        },
        {"sequence": 100, "action": "deny"},
    ]


@pytest.mark.parametrize(
    "before,after",
    [
        ("ge 26", "ge 25"),
        ("le 64", "le 65"),
        ("le 128", "le 127"),
        ("_64514_", "_64515_"),
        ("425984001", "425984002"),
        ("preference 180", "preference 181"),
        ("metric 75", "metric +75"),
        ("LAB-V6-IN deny 100", "LAB-V6-IN permit 100"),
    ],
)
def test_catalyst_policy_canary_changes_cannot_be_equivalent(before, after):
    assert check_device("iosxe", XE, readback=XE.replace(before, after)).comparison == "different"


def test_reorder_independent_tables_but_keep_acl_first_match_order():
    source = XE.splitlines()

    def comparison(order):
        readback = "\n".join([source[i] for i in order] + source[8:]) + "\n"
        return check_device("iosxe", XE, readback=readback.replace("db8", "DB8")).comparison

    assert comparison([6, 7, 4, 5, 0, 1, 2, 3]) == "equivalent-model"
    assert comparison([7, 6, 4, 5, 0, 1, 2, 3]) == "different"
    assert comparison([6, 7, 5, 4, 0, 1, 2, 3]) == "different"


def test_older_ios_redistribution_research_case_keeps_its_metric_and_references():
    model = parse("ios", research("ios")["ios-route-redistribution"])
    assert not check_references(model)
    assert parse("ios", translate("ios", model)) == model
    row = model[ROOT]["routing-policy"]["route-map"][0]["statement"][0]
    assert row["set-metric"] == {"profile": "ios", "operation": "replace", "value": 20}
    assert row["match-ipv4-prefix-list"] == "LAB-STATIC"
