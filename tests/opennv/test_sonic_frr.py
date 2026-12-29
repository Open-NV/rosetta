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
IGMP_PLAN = json.loads((BASE / "lab/sonic/campaign-igmp-12.json").read_text())
CASES = {
    r["id"]: r
    for r in json.loads((BASE / "fixtures/research/sonic.json").read_text())
    if r["id"].startswith("sonic-frr-") or r["id"] in IGMP_PLAN["source_fixture_ids"]
}


def test_campaign_covers_pinned_tables_and_only_reviewed_templates():
    assert len(PLAN["source_fixture_ids"]) == 26
    assert len(IGMP_PLAN["source_fixture_ids"]) == 12
    assert IGMP_PLAN["source_revision"] == PLAN["source_revision"]
    assert list(CASES) == PLAN["source_fixture_ids"] + IGMP_PLAN["source_fixture_ids"]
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
    # The original rows have inconsistent VRF scope. They can be preserved,
    # but a changed overlay needs independent review.
    with pytest.raises(ConfigError, match="OSPF template"):
        merge(patch, typed)
    raw["OSPFV2_INTERFACE"]["Ethernet8|0.0.0.0"]["vrf_name"] = "default"
    raw["OSPFV2_ROUTER"] = {"default": {"router-id": "192.0.2.8"}}
    typed = parse("sonic", json.dumps(raw))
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


@pytest.mark.parametrize("case", SPEC["cases"])
def test_template_risk_gate_distinguishes_observed_and_unresolved_cases(case):
    from opennv_rosetta.sonic_frr import check_ospf_template

    report = check_ospf_template(CASES[case]["native"])
    assert report["template_revision"] == SPEC["revision"]
    issue = {
        "sonic-frr-vrf-isolation": "child-repeated-across-vrfs",
        "sonic-frr-passive-false": "false-passive-rendered-enabled",
        "sonic-frr-throttle": "spf-argument-order-needs-review",
    }.get(case)
    assert report["issues"] == ([issue] if issue else [])
    assert report["passed_known_checks"] is (not issue)


def test_cli_check_reports_no_private_values(tmp_path, capsys, monkeypatch):
    import sys

    from opennv_rosetta.cli import main

    config = tmp_path / "input.json"
    for key, rc in [("sonic-frr-router", 0), ("sonic-frr-vrf-isolation", 1)]:
        data = json.loads(CASES[key]["native"])
        data["OTHER"] = {"private-name": {"value": "private-value"}}
        config.write_text(json.dumps(data))
        monkeypatch.setattr(sys, "argv", ["rosetta", "check-sonic-ospf", str(config)])
        if rc:
            with pytest.raises(SystemExit) as error:
                main()
            assert error.value.code == rc
        else:
            main()
        output = capsys.readouterr().out
        assert "Vrf" not in output and "private" not in output and "192.0.2." not in output
        report = json.loads(output)
        assert report["unchecked_other_tables"] == 1
        assert report["passed_known_checks"] == (not rc)


@pytest.mark.parametrize(
    "data",
    [{}, {"OTHER": {}}, {"OSPFV3_ROUTER": {}}, {"OSPFV2_ROUTER": {"default": {"wrong": "value"}}}],
)
def test_template_risk_gate_rejects_out_of_scope_inputs(data):
    from opennv_rosetta.sonic_frr import check_ospf_template

    with pytest.raises(ConfigError):
        check_ospf_template(json.dumps(data))


def test_observed_static_template_preserves_both_negative_cases():
    report = json.loads((BASE / "fixtures/captures/sonic/templates/ospf-render.json").read_text())
    assert report["revision"] == PLAN["source_revision"] == SPEC["revision"]
    assert report["command"] == "sonic-cfggen -d -T /tmp/ospfd -t /tmp/ospfd/ospfd.conf.j2"
    outputs = report["cases"]
    assert outputs.keys() == SPEC["cases"].keys()
    for case, result in outputs.items():
        assert result == check_render(case, "\n".join(result["lines"]))
    assert {k for k, r in outputs.items() if r["status"] != "match"} == {
        "sonic-frr-vrf-isolation",
        "sonic-frr-passive-false",
    }
    assert outputs["sonic-frr-passive-false"]["lines"] == [
        "router ospf vrf default",
        "ospf router-id 192.0.2.17",
        "passive-interface default",
    ]
    commands = outputs["sonic-frr-vrf-isolation"]["lines"]
    assert len(commands) == 8
    assert {commands[0], commands[4]} == {"router ospf vrf VrfRed", "router ospf vrf VrfBlue"}
    for index in (2, 6):
        assert set(commands[index : index + 2]) == {
            "network 198.51.100.0/24 area 0.0.0.1",
            "network 203.0.113.0/24 area 0.0.0.2",
        }
