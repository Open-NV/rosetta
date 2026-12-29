"""Offline checks for the fixed EOS DHCP client campaign plan."""

import json
from pathlib import Path

from lab.eos.campaign.run import get_case_set

ROOT = Path(__file__).parents[2]
PLAN = ROOT / "lab/eos/campaign/dhcp-client-v1.json"


def test_dhcp_client_campaign_is_fixed_and_loadable():
    manifest = json.loads(PLAN.read_text(encoding="utf-8"))
    case_set_id, cases, markers = get_case_set("eos-dhcp-client-v1")

    assert case_set_id == manifest["case_set_id"]
    assert markers == tuple(manifest["collision_markers"])
    assert len(cases) == 1
    case = cases[0]
    assert case["id"] == "dhcp-client-ethernet1-wan"
    assert case["steps"] == [
        {"command": "configure", "mode": "global"},
        {"command": "interface Ethernet1", "mode": "interface"},
        {"command": "no switchport", "mode": "interface"},
        {"command": "description ROSETTA-DHCP-WAN", "mode": "interface"},
        {"command": "ip address dhcp", "mode": "interface"},
    ]
    assert case["expected"] == [
        "interface Ethernet1",
        "   description ROSETTA-DHCP-WAN",
        "   no switchport",
        "   ip address dhcp",
    ]
    assert case["source"].endswith(
        "microsoft-entra-internet-access-with-arista-cv-pathfinder.pdf#page=8"
    )
    assert [
        step["command"] for step in case["steps"] if step["command"].startswith("interface ")
    ] == ["interface Ethernet1"]


def test_dhcp_client_campaign_dispatches_through_isolated_campaign_runner():
    runner = (ROOT / "lab/eos/run.sh").read_text(encoding="utf-8")
    assert "campaign-dhcp-client) start_container campaign-dhcp-client ;;" in runner
    assert "'campaign-dhcp-client'" in runner
    assert "eos-${variant}-v1" in runner


def test_isolated_dhcp_request_matches_the_device_without_a_claimed_lease():
    from lab.eos.campaign.validate_report import validate_report
    from opennv_rosetta import check_device

    path = ROOT / "fixtures/captures/eos/dhcp-client/trial-1.json"
    report = json.loads(path.read_bytes())
    assert validate_report(path) == [("dhcp-client-ethernet1-wan", "passed", [], [], "roundtrip")]
    assert report["network_mode"] == "none" and not report["raw_cli_output_retained"]
    (case,) = report["cases"]
    assert case["readback"] == case["expected_readback"]
    assert all(r["status"] == "accepted" and r["attempts"] == 1 for r in case["commands"])
    assert case["commands"][-1]["command"] == "end"
    text = "\n".join(case["readback"]) + "\n"
    result = check_device("eos", text)
    assert result.candidate.round_trip and not result.passed_offline_checks
    assert "dhcp-client-address-and-default-route-review-required" in result.candidate.issues
