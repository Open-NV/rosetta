"""Offline checks for the isolated routed-VRF and VPNv4 campaign."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from lab.eos.campaign.run import (
    filter_readback,
    get_case_set,
    initial_config_conflict,
    prompt_matches,
)
from lab.eos.campaign.validate_report import InvalidReport, validate_report
from opennv_rosetta import ROOT as DEVICE
from opennv_rosetta import parse, translate

ROOT = Path(__file__).parents[2]
PLAN = ROOT / "lab/eos/campaign/routed-vrf-v1.json"
CAPTURE = ROOT / "fixtures/captures/eos/routed-vrf/trial-1.json"


def test_fixed_case_set_loads_and_uses_only_the_existing_ethernet_port():
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    case_set_id, cases, markers = get_case_set("eos-routed-vrf-v1")
    assert case_set_id == plan["case_set_id"]
    assert cases == plan["cases"]
    assert markers == tuple(plan["collision_markers"])
    assert {case["id"] for case in cases} == {
        "vrf-routed-ethernet-handoff",
        "bgp-mpls-vpn-ipv4-vrf-policy",
    }
    assert all(step["command"] != "interface Ethernet3" for case in cases for step in case["steps"])
    assert "l3vpn-vrf" in {step["mode"] for case in cases for step in case["steps"]}


def test_expected_fragments_parse_and_render_without_losing_vrf_or_family():
    _, cases, _ = get_case_set("eos-routed-vrf-v1")
    for case in cases:
        commands = [
            step["command"]
            for step in case["steps"]
            if step["command"] not in {"configure", "exit"}
        ]
        assert commands == [line.strip() for line in case["expected"]]
        source = "\n".join(case["expected"]) + "\n"
        model = parse("eos", source)
        rendered = translate("eos", model)
        assert parse("eos", rendered) == model

    handoff = parse("eos", "\n".join(cases[0]["expected"]) + "\n")
    interface = handoff[DEVICE]["interfaces"]["interface"][0]
    assert interface["name"] == "Ethernet1"
    assert interface["config"]["vrf"] == "ROSETTA-L3VPN-LAB"
    assert interface["config"]["address"] == ["192.0.2.33/31", "2001:db8:33::1/127"]


def test_readback_filter_rejects_wrong_interface_parent_and_vrf_name():
    _, cases, _ = get_case_set("eos-routed-vrf-v1")
    case = cases[0]
    valid = "\n".join(case["expected"]) + "\n"
    assert filter_readback(valid, case["expected"]) == (case["expected"], [])

    wrong_parent = valid.replace("interface Ethernet1", "interface Ethernet2")
    matched, missing = filter_readback(wrong_parent, case["expected"])
    assert matched == [
        "ip routing",
        "vrf instance ROSETTA-L3VPN-LAB",
        "ip routing vrf ROSETTA-L3VPN-LAB",
    ]
    assert missing == case["expected"][3:]

    wrong_vrf = valid.replace("vrf ROSETTA-L3VPN-LAB", "vrf OTHER")
    matched, missing = filter_readback(wrong_vrf, case["expected"])
    assert matched == [*case["expected"][:2], *case["expected"][3:5], *case["expected"][6:]]
    assert missing == [case["expected"][2], case["expected"][5]]


def test_collision_markers_allow_the_base_ethernet1_header():
    _, _, markers = get_case_set("eos-routed-vrf-v1")
    assert "interface Ethernet1" not in markers
    assert initial_config_conflict("interface Ethernet1\n", markers) is None
    assert initial_config_conflict("vrf instance ROSETTA-L3VPN-LAB\n", markers)


def test_bgp_vrf_mode_requires_the_campaign_vrf_prompt():
    good = "LAB(config-router-bgp-vrf-ROSETTA-L3VPN)#"
    assert prompt_matches("LAB", good, "l3vpn-vrf")
    assert not prompt_matches("LAB", good.replace("ROSETTA-L3VPN", "OTHER"), "l3vpn-vrf")
    assert not prompt_matches("LAB", "LAB(config-router-bgp)#", "l3vpn-vrf")


def test_shell_exposes_campaign_selection_and_fixed_plan():
    runner = (ROOT / "lab/eos/run.sh").read_text(encoding="utf-8")
    assert "campaign-routed-vrf) start_container campaign-routed-vrf ;;" in runner
    assert "plan='eos-routed-vrf-v1'" in runner


def test_public_trial_matches_the_fixed_plan_and_exact_readback():
    report = json.loads(CAPTURE.read_text(encoding="utf-8"))
    plan = json.loads(PLAN.read_text(encoding="utf-8"))

    assert report["case_set_id"] == plan["case_set_id"]
    assert report["network_mode"] == "none"
    assert report["raw_cli_output_retained"] is False
    assert report["overall_status"] == "passed"
    assert [case["status"] for case in report["cases"]] == ["passed", "passed"]
    assert validate_report(CAPTURE) == [
        (case["id"], "passed", [], [], "roundtrip") for case in plan["cases"]
    ]

    for observed, planned in zip(report["cases"], plan["cases"], strict=True):
        assert observed["id"] == planned["id"]
        assert observed["expected_readback"] == planned["expected"]
        assert observed["cli_status"] == "accepted"
        assert sorted(observed["readback"]) == sorted(planned["expected"])
        assert observed["missing"] == []
        assert all(command["status"] == "accepted" for command in observed["commands"])
        assert all(command["attempts"] == 1 for command in observed["commands"])


@pytest.mark.parametrize(
    "mutation",
    [
        lambda report: report["cases"][0]["readback"].remove("   ipv6 address 2001:db8:33::1/127"),
        lambda report: report["cases"][1]["readback"].__setitem__(6, "      rd 192.0.2.33:34"),
        lambda report: report["cases"][1]["commands"][8].__setitem__("status", "cli_rejected"),
        lambda report: report["cases"][1].__setitem__("status", "readback_mismatch"),
    ],
    ids=["missing-ipv6", "changed-rd", "rejected-command", "wrong-case-status"],
)
def test_public_trial_rejects_readback_and_status_mutations(tmp_path, mutation):
    report = json.loads(CAPTURE.read_text(encoding="utf-8"))
    mutated = deepcopy(report)
    mutation(mutated)
    path = tmp_path / "mutated-trial.json"
    path.write_text(json.dumps(mutated), encoding="utf-8")

    with pytest.raises(InvalidReport):
        validate_report(path)
