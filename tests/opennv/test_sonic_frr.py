"""FRR extension tests on SONiC native JSON, including unmodeled upstream names."""

import json
from pathlib import Path

import pytest

from lab.sonic.export_campaign import safe_fixture
from lab.sonic.ospf_templates import SPEC, check_render
from opennv_rosetta import ConfigError, merge, parse, translate
from opennv_rosetta.model import KEYS, ROOT
from opennv_rosetta.sonic_frr import TABLES
from opennv_rosetta.sonic_paths import validate as paths

BASE = Path(__file__).parents[2]
PLAN = json.loads((BASE / "lab/sonic/campaign-frr-26.json").read_text())
CASES = {
    r["id"]: r
    for r in json.loads((BASE / "fixtures/research/sonic.json").read_text())
    if r["id"].startswith("sonic-frr-")
}


def test_campaign_covers_pinned_tables_and_only_reviewed_templates():
    assert len(CASES) == 26
    assert list(CASES) == PLAN["source_fixture_ids"]
    assert PLAN["source_revision"] == SPEC["revision"]
    assert len(SPEC["cases"]) == 20
    assert {k for case in CASES.values() for k in safe_fixture(case)} == TABLES.keys()
    assert {c for c, case in CASES.items() if "OSPFV2_ROUTER" in safe_fixture(case)} == SPEC[
        "cases"
    ].keys()
    assert all(KEYS[t.collection] == t.keys for t in TABLES.values())


@pytest.mark.parametrize("case", CASES)
def test_exact_config_db_canonical_roundtrip_and_upstream_gap(case):
    row = CASES[case]
    source = safe_fixture(row)
    assert SPEC["revision"] in row["source"]
    assert paths(row["native"]).unverified_tables == len(source)
    typed = parse("sonic", row["native"])
    assert json.loads(translate("sonic", typed)) == source
    with pytest.raises(ConfigError):
        translate("iosxr", typed)


def test_composite_keys_and_types_are_independent_of_input_order():
    raw = {
        "OSPFV2_INTERFACE": {
            "Ethernet8|0.0.0.0": {
                "area-id": "0.0.0.1",
                "vrf_name": "VrfEdge",
                "metric": "12",
                "priority": "0",
                "bfd-enable": "false",
            },
            "Ethernet8|192.0.2.2": {"metric": "42"},
        },
        "OSPFV2_ROUTER": {"VrfEdge": {"router-id": "192.0.2.8"}},
        "DEVICE_METADATA": {"localhost": {"hostname": "edge-08"}},
    }
    typed = parse("sonic", json.dumps(raw))
    routing = typed[ROOT]["routing"]["sonic-frr"]
    assert routing["sonic-ospf-link"] == [
        {
            "interface": "Ethernet8",
            "address": "0.0.0.0",
            "config": {
                "area-id": "0.0.0.1",
                "vrf-name": "VrfEdge",
                "metric": 12,
                "priority": 0,
                "bfd-enable": False,
            },
        },
        {"interface": "Ethernet8", "address": "192.0.2.2", "config": {"metric": 42}},
    ]
    assert json.loads(translate("sonic", typed)) == raw
    patch = parse(
        "sonic", json.dumps({"OSPFV2_INTERFACE": {"Ethernet8|192.0.2.2": {"metric": "43"}}})
    )
    raw["OSPFV2_INTERFACE"]["Ethernet8|192.0.2.2"]["metric"] = "43"
    assert json.loads(translate("sonic", merge(patch, typed))) == raw


@pytest.mark.parametrize(
    "table,key,fields",
    [
        ("OSPFV2_ROUTER", "default", {"router-id": "2001:db8::1"}),
        ("OSPFV2_ROUTER", "vrfblue", {"router-id": "192.0.2.3"}),
        ("OSPFV2_ROUTER", "default", {"passive-interface-default": True}),
        ("OSPFV2_ROUTER", "default", {"spf-maximum-delay": "20"}),
        ("OSPFV2_ROUTER", "default", {"auto-cost-reference-bandwidth": "0"}),
        ("OSPFV2_ROUTER", "default", {"distance-all": "256"}),
        ("OSPFV2_ROUTER", "default", {"unknown-field": "canary"}),
        ("OSPFV2_ROUTER_AREA", "default|0.0.0.1", {"stub": "true", "stub-no-summary": "false"}),
        ("OSPFV2_ROUTER_AREA_NETWORK", "default|0.0.0.0|192.0.2.3/24", {}),
        ("OSPFV2_ROUTER_AREA_NETWORK", "default|1|192.0.2.0/24", {}),
        ("OSPFV2_ROUTER_AREA_NETWORK", "default|0.0.0.0|2001:db8::/64", {}),
        ("OSPFV2_ROUTER_AREA_NETWORK", "default|0.0.0.0|192.0.2.0/24", {"enable": "true"}),
        (
            "OSPFV2_ROUTER_AREA_POLICY_ADDRESS_RANGE",
            "default|0.0.0.0|192.0.2.0/24",
            {"advertise": "false", "metric": "2"},
        ),
        ("OSPFV2_ROUTER_PASSIVE_INTERFACE", "default|Ethernet8", {}),
        ("OSPFV2_INTERFACE", "Ethernet0|::", {"metric": "3"}),
        ("OSPFV2_INTERFACE", "Ethernet0|0.0.0.0", {"metric": "-1"}),
        ("OSPFV2_INTERFACE", "Ethernet0|0.0.0.0", {"metric": "002"}),
        ("OSPFV2_INTERFACE", "Ethernet0|0.0.0.0", {"metric": 2}),
        ("OSPFV2_INTERFACE", "Ethernet0|0.0.0.0", {"metric": "0"}),
        ("OSPFV2_INTERFACE", "Ethernet0|0.0.0.0", {"network-type": "ptp"}),
        ("OSPFV2_INTERFACE", "Ethernet0|0.0.0.0", {"dead-interval": "7", "hello-interval": "9"}),
        ("OSPFV2_INTERFACE", "Ethernet0|0.0.0.0", {"authentication-key": "canary"}),
        ("OSPFV2_INTERFACE", "Ethernet0|0.0.0.0", {"vrf-name": "VrfBlue"}),
        ("OSPFV2_INTERFACE", "Ethernet0||0.0.0.0", {"metric": "8"}),
        (
            "PIM_GLOBALS",
            "default|ipv4",
            {"ecmp-enabled": "false", "ecmp-rebalance-enabled": "true"},
        ),
        ("PIM_INTERFACE", "default|ipv4|Vlan0", {"mode": "sm"}),
        ("PIM_INTERFACE", "default|ipv6|Vlan10", {"mode": "sm"}),
        ("PIM_INTERFACE", "default|ipv4|Vlan10", {"dr-priority": "10"}),
        ("PIM_INTERFACE", "default|ipv4|Vlan10", {"mode": "dense"}),
        ("IGMP_INTERFACE_QUERY", "PortChannel50", {"version": "1"}),
        ("IGMP_INTERFACE_QUERY", "Ethernet4", {"enabled": "yes"}),
        ("IGMP_INTERFACE_QUERY", "Ethernet4", {}),
    ],
)
def test_ambiguous_or_lossy_frr_inputs_refused(table, key, fields):
    with pytest.raises(ConfigError) as error:
        parse("sonic", json.dumps({table: {key: fields}}))
    assert "canary" not in str(error.value)


def test_template_checker_retains_context_and_never_copies_unknown_values():
    case = "sonic-frr-vrf-isolation"
    lines = SPEC["cases"][case]["expected"]
    assert check_render(case, "\n".join(lines[3:] + lines[:3]))["status"] == "match"
    crossed = lines[:2] + lines[5:] + lines[3:5] + lines[2:3]
    assert check_render(case, "\n".join(crossed))["status"] == "mismatch"
    result = check_render(case, "\n".join(lines + ["unknown canary"]))
    assert result == {"status": "unrecognized", "line_count": 7}
