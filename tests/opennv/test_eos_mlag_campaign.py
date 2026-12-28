from __future__ import annotations

import json
from pathlib import Path

from lab.eos.campaign import run as campaign

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "lab/eos/campaign/mlag-v1.json"


def test_mlag_campaign_is_fixed_and_loadable() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    case_set_id, cases, markers = campaign.get_case_set("eos-mlag-v1")

    assert case_set_id == "eos-mlag-v1"
    assert [case["id"] for case in cases] == [
        "mlag-vlan-trunk-group",
        "mlag-svi-no-autostate",
        "mlag-peer-vlan-stp-exclusion",
        "mlag-port-channel-trunk-group",
        "mlag-domain-readback",
    ]
    assert markers == tuple(manifest["collision_markers"])
    campaign.validate_cases(cases)


def test_mlag_cases_keep_controls_separate_and_allowlisted() -> None:
    _, cases, _ = campaign.get_case_set("eos-mlag-v1")
    by_id = {case["id"]: case for case in cases}

    assert by_id["mlag-vlan-trunk-group"]["expected"] == [
        "vlan 4094",
        "   trunk group LAB-MLAG-PEER",
    ]
    assert by_id["mlag-svi-no-autostate"]["expected"][-1] == "   no autostate"
    assert by_id["mlag-peer-vlan-stp-exclusion"]["expected"] == ["no spanning-tree vlan-id 4094"]
    assert (
        "   switchport trunk group LAB-MLAG-PEER"
        in by_id["mlag-port-channel-trunk-group"]["expected"]
    )
    assert by_id["mlag-domain-readback"]["expected"][-1] == "   reload-delay mlag 300"

    all_commands = [step["command"] for case in cases for step in case["steps"]]
    assert not any(
        command.lower() == token or command.lower().startswith(token + " ")
        for command in all_commands
        for token in ("write", "copy", "reload", "shutdown", "bash", "shell")
    )
    assert all(case["source"].startswith("https://www.arista.com/") for case in cases)


def test_mlag_campaign_uses_isolated_network_and_run_selector() -> None:
    run_script = (ROOT / "lab/eos/run.sh").read_text(encoding="utf-8")
    runner = (ROOT / "lab/eos/campaign/run.py").read_text(encoding="utf-8")

    assert "--network none" in run_script
    assert "campaign-mlag) start_container campaign-mlag ;;" in run_script
    assert '"eos-mlag-v1"' in runner
    assert '"mlag": r"\\(config-mlag\\)#"' in runner


def test_observed_control_vlan_and_domain_roundtrip():
    from lab.eos.campaign.validate_report import validate_report
    from opennv_rosetta import ROOT as DEVICE
    from opennv_rosetta import parse, translate
    from opennv_rosetta.references import check_references

    path = ROOT / "fixtures/captures/eos/mlag/trial-1.json"
    assert len(validate_report(path)) == 5
    report = json.loads(path.read_text())
    assert report["network_mode"] == "none" and report["raw_cli_output_retained"] is False
    assert report["case_set_id"] == "eos-mlag-v1" and report["overall_status"] == "passed"
    _, cases, _ = campaign.get_case_set(report["case_set_id"])
    lines = []
    for stage, plan in zip(report["cases"], cases, strict=True):
        assert stage["id"] == plan["id"]
        assert stage["status"] == "passed" and stage["cli_status"] == "accepted"
        assert not stage["missing"]
        assert sorted(stage["readback"]) == sorted(plan["expected"])
        lines.extend(stage["readback"])
    assert len(lines) == 16
    model = parse("eos", "\n".join(lines) + "\n")
    assert not check_references(model)
    assert parse("eos", translate("eos", model)) == model
    mc = model[DEVICE]["multi-chassis"]
    assert mc["heartbeat"] == {"peer-address": "198.51.100.2"}
    assert mc["peer-link"] == "Port-Channel100" and mc["reload-delay"] == 300
    controls = model[DEVICE]["eos-vlan-controls"]
    assert controls["autostate-disabled"] == controls["stp-disabled-vlans"] == [4094]
    assert controls["vlan-trunk-groups"] == [{"vlan-id": 4094, "name": "LAB-MLAG-PEER"}]
