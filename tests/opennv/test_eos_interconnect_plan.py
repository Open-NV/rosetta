"""Offline safety checks for the config-only DCI readback plan."""

import json
from pathlib import Path

from lab.eos.campaign.run import filter_readback, get_case_set, prompt_matches
from opennv_rosetta import ROOT as DEVICE
from opennv_rosetta import check_device, parse, translate
from opennv_rosetta.references import check_references

ROOT = Path(__file__).parents[2]
PLAN = ROOT / "lab/eos/campaign/interconnect-v1.json"


def test_plan_is_one_dci_only_contact_free_case():
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    assert plan["case_set_id"] == "eos-interconnect-dci-v1"
    assert len(plan["cases"]) == 1
    case = plan["cases"][0]
    commands = [step["command"] for step in case["steps"]]
    assert commands.count("router bgp 64512") == 1
    assert not any(command.startswith("router traffic-engineering") for command in commands)
    assert not any(command.startswith("mpls rsvp") for command in commands)
    assert not any(" activate" in command for command in commands)
    assert not any("remote-as" in command for command in commands)
    assert not any(
        command.startswith(("interface ", "ip routing", "no shutdown")) for command in commands
    )
    assert {"fabric-dci-vrf", "fabric-dci-vrf-af"} <= {step["mode"] for step in case["steps"]}
    assert "network mode none" in case["assumption"]
    assert commands.count("neighbor LAB_REMOTE_GW peer group") == 1
    assert commands.count("vrf instance LAB-DCI") == 1
    assert get_case_set(plan["case_set_id"])[1] == plan["cases"]


def test_plan_steps_match_exact_dci_native_projection():
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    case = plan["cases"][0]
    source = "\n".join(case["expected"]) + "\n"
    expected_commands = [
        step["command"] for step in case["steps"] if step["command"] not in {"configure", "exit"}
    ]
    assert expected_commands == [line.strip() for line in case["expected"]]

    model = parse("eos", source)
    dci = model[DEVICE]["eos-interconnect"]["evpn-dci"]
    assert set(dci) == {"bgp-as", "domain-identifier", "dci-neighbor", "dci-vrf"}
    assert dci["dci-neighbor"] == [
        {"name": "LAB_REMOTE_GW", "domain": "remote", "peer-group": True}
    ]
    assert not check_references(model)
    assert parse("eos", translate("eos", model)) == model
    assert filter_readback(source, case["expected"]) == (case["expected"], [])
    assert not check_device("eos", source).passed_offline_checks


def test_dci_modes_require_the_exact_vrf_and_family_prompt():
    for suffix, label in [("", "fabric-dci-vrf"), ("-af", "fabric-dci-vrf-af")]:
        prompt = f"LAB(config-router-bgp-vrf-LAB-DCI{suffix})#"
        assert prompt_matches("LAB", prompt, label)
        assert not prompt_matches("LAB", prompt.replace("LAB-DCI", "OTHER"), label)
        assert not prompt_matches("LAB", prompt, "fabric-bgp")
        assert not prompt_matches("LAB", prompt, "fabric-af")


def test_routing_retry_adds_only_the_single_global_control():
    _, (original,), markers = get_case_set("eos-interconnect-dci-v1")
    _, (retry,), retry_markers = get_case_set("eos-interconnect-dci-v2")
    assert markers == retry_markers
    assert retry["steps"][1] == {
        "command": "ip routing",
        "mode": "global",
        "retries": 6,
        "retry_delay": 15,
    }
    assert retry["steps"][:1] + retry["steps"][2:] == original["steps"]
    assert retry["expected"] == ["ip routing", *original["expected"]]
    source = "\n".join(retry["expected"]) + "\n"
    model = parse("eos", source)
    assert parse("eos", translate("eos", model)) == model
    assert not check_references(model)


def test_first_run_stopped_at_bgp_without_claiming_a_device_rejection():
    from lab.eos.campaign.validate_report import validate_report

    path = ROOT / "fixtures/captures/eos/interconnect/trial-1.json"
    assert validate_report(path)[0][1] == "prompt_mismatch"
    trial = json.loads(path.read_text())
    assert trial["case_set_id"] == "eos-interconnect-dci-v1"
    (case,) = trial["cases"]
    assert case["readback"] == ["vrf instance LAB-DCI"]
    assert case["failed_command"] == "router bgp 64512"
    assert case["failure_category"] == "unexpected_prompt"
    assert all(step["status"] == "not_run" for step in case["commands"][4:-1])


def test_routing_trial_keeps_missing_ipv4_targets_visible():
    from lab.eos.campaign.validate_report import validate_report

    path = ROOT / "fixtures/captures/eos/interconnect/trial-2.json"
    assert validate_report(path)[0][1] == "readback_mismatch"
    trial = json.loads(path.read_text())
    assert trial["case_set_id"] == "eos-interconnect-dci-v2"
    (case,) = trial["cases"]
    assert case["cli_status"] == "accepted"
    assert all(step["status"] == "accepted" for step in case["commands"])
    assert case["missing"] == [
        "      address-family ipv4",
        "         route-target import evpn 64512:1000",
        "         route-target export evpn 64512:1000",
        "         route-target import evpn domain remote 64513:1000",
        "         route-target export evpn domain remote 64513:1000",
    ]
    assert len(case["readback"]) == 13
    assert filter_readback("\n".join(case["readback"]), case["expected_readback"]) == (
        case["readback"],
        case["missing"],
    )


def test_distinct_trial_preserves_all_other_controls_and_scopes():
    _, (original,), markers = get_case_set("eos-interconnect-dci-v2")
    _, (distinct,), changed_markers = get_case_set("eos-interconnect-dci-v3")
    assert changed_markers == markers
    before = json.dumps([original["steps"], original["expected"]])
    after = json.dumps([distinct["steps"], distinct["expected"]])
    assert after.count("evpn 64512:2000") == 4
    assert after.replace("evpn 64512:2000", "evpn 64512:1000") == before
    config = "\n".join(distinct["expected"]) + "\n"
    model = parse("eos", config)
    assert parse("eos", translate("eos", model)) == model
    assert not check_references(model)
    assert not check_device("eos", config).passed_offline_checks


def test_distinct_target_also_failed_to_match_the_ipv4_hierarchy():
    from lab.eos.campaign.validate_report import validate_report

    path = ROOT / "fixtures/captures/eos/interconnect/trial-3.json"
    assert validate_report(path)[0][1] == "readback_mismatch"
    trial = json.loads(path.read_text())
    assert trial["case_set_id"] == "eos-interconnect-dci-v3"
    (case,) = trial["cases"]
    assert all(step["status"] == "accepted" for step in case["commands"])
    assert len(case["readback"]) == 13
    assert case["missing"] == case["expected_readback"][-5:]
    assert case["missing"][0] == "      address-family ipv4"
    assert path.with_suffix(".counts.txt").read_text().split()[-3:] == ["2", "0", "0"]
