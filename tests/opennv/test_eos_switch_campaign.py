from __future__ import annotations

import json

from lab.eos.campaign import run as campaign
from lab.eos.campaign import validate_report

CASE_SET = "eos-l2-services-v1"


def plans():
    return campaign.get_case_set(CASE_SET)[1]


def test_switch_case_set_has_five_separate_fixed_vendor_cases():
    set_id, cases, markers = campaign.get_case_set(CASE_SET)
    assert set_id == CASE_SET
    assert {case["id"] for case in cases} == {
        "switch-dhcp-snooping",
        "switch-dai",
        "switch-dhcpv6-relay",
        "switch-static-fdb",
        "switch-source-guard",
    }
    assert len(markers) >= 4
    campaign.validate_cases(cases)
    for case in cases:
        assert case["source"].startswith("https://www.arista.com/")
        assert case["assumption"]
        assert case["steps"][0] == {"command": "configure", "mode": "global"}
        assert case["expected"]
        assert all("$" not in step["command"] for step in case["steps"])
    by_id = {case["id"]: case for case in cases}
    assert "ip dhcp snooping" in [step["command"] for step in by_id["switch-dai"]["steps"]]
    assert "ip dhcp snooping information option" in [
        step["command"] for step in by_id["switch-dai"]["steps"]
    ]
    assert "ip arp inspection vlan 211" in [
        step["command"] for step in by_id["switch-dai"]["steps"]
    ]
    assert "ip arp inspection trust" in [step["command"] for step in by_id["switch-dai"]["steps"]]


def test_switch_case_vlan_and_interface_contexts_are_exact():
    by_id = {case["id"]: case for case in plans()}
    snoop = by_id["switch-dhcp-snooping"]
    dai = by_id["switch-dai"]
    fdb = by_id["switch-static-fdb"]
    assert "ip dhcp snooping vlan 210" in snoop["expected"]
    assert "switchport access vlan 210" in snoop["expected"]
    assert "ip arp inspection vlan 211" in dai["expected"]
    assert "switchport trunk allowed vlan 211" in dai["expected"]
    assert "switchport access vlan 211" in dai["expected"]
    assert any(line.startswith("mac address-table static ") for line in fdb["expected"])
    for case in plans():
        rendered = []
        scope = None
        for line in case["expected"]:
            if campaign._parent_header(line):
                scope = line
                rendered.append(line)
            elif campaign._global_statement(line):
                scope = None
                rendered.append(line)
            elif scope is None:
                rendered.append(line)
            else:
                rendered.append(f" {line}")
        assert campaign.filter_readback("\n".join(rendered) + "\n", case["expected"]) == (
            case["expected"],
            [],
        )


def test_switch_readback_scopes_global_l2_commands_outside_prior_interface():
    expected = [
        "interface Ethernet3",
        "description client",
        "ip dhcp snooping vlan 210",
        "ip arp inspection vlan 210",
        "mac address-table static 0200.0000.0213 vlan 213 interface ethernet 6",
    ]
    config = """interface Ethernet3
 description client
ip dhcp snooping vlan 210
ip arp inspection vlan 210
mac address-table static 0200.0000.0213 vlan 213 interface ethernet 6
"""
    assert campaign.filter_readback(config, expected) == (expected, [])


def test_report_validator_accepts_only_the_new_fixed_case_set(tmp_path):
    cases = []
    for plan in plans():
        case = campaign.new_case_report(plan)
        for command in case["commands"]:
            command["status"] = "accepted"
            command["attempts"] = 1
        case["commands"].append(
            {
                "index": len(plan["steps"]),
                "command": "end",
                "mode": "exec",
                "status": "accepted",
                "attempts": 1,
            }
        )
        case["cli_status"] = "accepted"
        case["readback"] = list(plan["expected"])
        case["missing"] = []
        case["status"] = "passed"
        cases.append(case)
    report_path = tmp_path / "safe-report.json"
    report_path.write_text(
        json.dumps(
            {
                "container_name": campaign.LAB_NAME,
                "network_mode": "none",
                "campaign_deadline_seconds": campaign.RUN_DEADLINE_SECONDS,
                "case_set_id": CASE_SET,
                "cases": cases,
                "raw_cli_output_retained": False,
                "overall_status": "passed",
                "captured_utc": "2026-01-01T00:00:00+00:00",
            }
        ),
        encoding="utf-8",
    )
    summary = validate_report.validate_report(report_path)
    assert [row[0] for row in summary] == [case["id"] for case in plans()]
    assert summary[2][4] == "roundtrip"


def test_a_rejected_feature_case_does_not_hide_later_cases(monkeypatch, tmp_path):
    rejected = "ip arp inspection vlan 211"
    calls = []

    class FakeCli:
        last_attempts = 1

        def __init__(self, container_id, deadline):
            self.container_id = container_id
            self.deadline = deadline

        def command(self, command, mode, **kwargs):
            calls.append(command)
            if command == rejected:
                raise campaign.StepError("cli_rejected", "invalid_input")
            return ""

        def close(self):
            return None

    monkeypatch.setattr(campaign, "verify_owned_container", lambda _: None)
    monkeypatch.setattr(campaign, "CampaignCli", FakeCli)
    monkeypatch.setattr(campaign, "save_report", lambda report: tmp_path / "campaign.json")
    status, _ = campaign.run_campaign("test-owned-id", CASE_SET)
    assert status == 1
    assert calls.count("show running-config") == 1 + len(plans())
    assert rejected in calls
    assert "ipv6 dhcp relay destination 2001:db8::53 source-address 2001:db8:210::1" in calls
    assert "mac address-table static 0200.0000.0213 vlan 213 interface ethernet 6" in calls


def test_all_switch_commands_have_a_full_typed_projection_and_private_port():
    import re
    from pathlib import Path

    runner = (Path(__file__).parents[2] / "lab/eos/run.sh").read_text()
    assert "ROSETTA_EOS_SWITCH=1" in runner
    port_scope = re.search(r"for n in ([0-9 ]+); do", runner)
    assert port_scope
    available = set(port_scope[1].split())
    consumed = set()
    for case in plans():
        native = [
            step["command"]
            for step in case["steps"]
            if step["command"] not in {"configure", "exit"}
        ]
        assert validate_report._typed_parse_status(native) == "roundtrip"
        for command in native:
            if command.startswith("interface Ethernet"):
                port = command.removeprefix("interface Ethernet")
                assert port in available and port not in consumed
                consumed.add(port)
    assert consumed == available
