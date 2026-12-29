"""Replay the isolated interface/SNMP and unbound standard ACL trials."""

import json
from pathlib import Path

import pytest

from lab.eos.campaign.run import filter_readback, get_case_set, prompt_matches
from lab.eos.campaign.validate_report import validate_report
from opennv_rosetta import check_device, parse, translate

ROOT = Path(__file__).parents[2]
TRIALS = {
    "access-edge": {
        "nd-timer-ethernet1": "identical",
        "gre-tunnel-no-underlay": "equivalent-model",
        "snmp-metadata-only": "equivalent-model",
    },
    "standard-acl": {"unbound-standard-ipv4-acl": "identical"},
}


@pytest.mark.parametrize("name", TRIALS)
def test_archived_scope_and_typed_comparison(name):
    path = ROOT / "fixtures/captures/eos" / name / "trial-1.json"
    report = json.loads(path.read_bytes())
    assert report["network_mode"] == "none"
    assert report["raw_cli_output_retained"] is False
    assert report["case_set_id"] == f"eos-{name}-v1"
    assert {key: status for key, status, *_ in validate_report(path)} == {
        case_id: "passed" for case_id in TRIALS[name]
    }
    _, plans, _ = get_case_set(report["case_set_id"])
    for plan, actual in zip(plans, report["cases"], strict=True):
        assert plan["id"] == actual["id"]
        assert plan["expected"] == actual["expected_readback"]
        candidate = "\n".join(plan["expected"]) + "\n"
        readback = "\n".join(actual["readback"]) + "\n"
        assert filter_readback(readback, plan["expected"]) == (actual["readback"], [])
        assert (
            check_device("eos", candidate, readback=readback).comparison
            == TRIALS[name][actual["id"]]
        )
        expected = parse("eos", candidate)
        assert parse("eos", readback) == parse("eos", translate("eos", expected)) == expected


def test_standard_acl_requires_its_own_mode_and_no_binding():
    assert prompt_matches("lab", "lab(config-std-acl-EOS-PLAN-STD-ACL)#", "std-acl-plan")
    for wrong in ("acl-EOS-PLAN-STD-ACL", "std-acl-OTHER", "router-bgp"):
        assert not prompt_matches("lab", f"lab(config-{wrong})#", "std-acl-plan")
    _, (plan,), _ = get_case_set("eos-standard-acl-v1")
    assert [step["command"] for step in plan["steps"]] == [
        "configure",
        "ip access-list standard EOS-PLAN-STD-ACL",
        "10 permit 198.51.100.0/24",
        "20 deny any",
    ]
    wrong_scope = "ip access-list standard OTHER\n 10 permit 198.51.100.0/24\n 20 deny any\n"
    assert filter_readback(wrong_scope, plan["expected"])[1] == plan["expected"]


def test_interface_and_metadata_plan_has_no_agent_or_underlay():
    _, (nd, gre, snmp), _ = get_case_set("eos-access-edge-v1")
    assert nd["expected"] == ["interface Ethernet1", " ipv6 nd reachable-time 25000"]
    assert set(gre["expected"]) == {
        "interface Loopback10",
        " ip address 192.0.2.1/32",
        "interface Tunnel10",
        " tunnel mode gre",
        " tunnel source interface Loopback10",
        " tunnel destination 198.51.100.20",
        " ip address 203.0.113.1/30",
    }
    assert {s["command"] for s in snmp["steps"]} == {
        "configure",
        "snmp-server contact rosetta-lab@example.invalid",
        "snmp-server location EOS-EDGE-READBACK",
    }
    for case in (nd, gre):
        assert [s["command"] for s in case["steps"]] == [
            "configure",
            *(line.strip() for line in case["expected"]),
        ]
