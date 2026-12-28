from __future__ import annotations

import json
from pathlib import Path

from lab.eos.campaign import run as campaign
from lab.eos.campaign import validate_report

CASE_SET = "eos-link-v1"


def plans():
    return campaign.get_case_set(CASE_SET)[1]


def config_for(expected):
    return "\n".join(
        ("   " if parent else "") + line for parent, line in campaign.expected_scopes(expected)
    )


def test_link_case_set_has_separate_source_backed_allowlists():
    set_id, cases, markers = campaign.get_case_set(CASE_SET)
    assert set_id == CASE_SET
    assert {case["id"] for case in cases} == {
        "link-physical-speed",
        "link-flow-control",
        "link-urpf-loose",
        "link-mpls-global",
        "link-ldp-targeted-peer",
        "link-object-tracking",
    }
    assert len(markers) >= len(cases)
    campaign.validate_cases(cases)
    for case in cases:
        assert case["source"].startswith("https://www.arista.com/en/um-eos/")
        assert case["assumption"]
        assert case["steps"][0] == {"command": "configure", "mode": "global"}
        assert case["expected"]
        assert all("$" not in step["command"] for step in case["steps"])
        assert campaign.filter_readback(config_for(case["expected"]), case["expected"]) == (
            case["expected"],
            [],
        )
    assert not any(
        "fec" in step["command"].lower() or "error-correction" in step["command"].lower()
        for case in cases
        for step in case["steps"]
    )


def test_plan_contains_documented_settings_and_synthetic_limited_peer():
    by_id = {case["id"]: case for case in plans()}
    assert "speed 1000full" in [step["command"] for step in by_id["link-physical-speed"]["steps"]]
    assert {"flowcontrol receive on", "flowcontrol send on"} <= {
        step["command"] for step in by_id["link-flow-control"]["steps"]
    }
    assert "ip verify unicast source reachable-via any" in by_id["link-urpf-loose"]["expected"]
    targeted = by_id["link-ldp-targeted-peer"]
    assert "neighbor 192.0.2.2 targeted" in [step["command"] for step in targeted["steps"]]
    assert "192.0.2.2" in targeted["assumption"] or "documentation-only" in targeted["assumption"]
    assert by_id["link-object-tracking"]["expected"] == [
        "track LINK-LAB interface ethernet 3 line-protocol"
    ]
    ldp = by_id["link-ldp-targeted-peer"]["expected"]
    assert campaign.expected_scopes(ldp) == [
        (None, "ip routing"),
        (None, "mpls ip"),
        (None, "mpls ldp"),
        ("mpls ldp", "neighbor 192.0.2.2 targeted"),
    ]


def test_readback_is_scoped_to_exact_parent_and_no_extra_physical_settings():
    speed = next(case for case in plans() if case["id"] == "link-physical-speed")
    expected = speed["expected"]
    wrong_parent = "interface Ethernet2\n   speed 1000full\n"
    assert campaign.filter_readback(wrong_parent, expected) == ([], expected)
    extra = config_for(expected) + "\ninterface Ethernet1\n   speed auto\n"
    actual, missing = campaign.filter_readback(extra, expected)
    assert actual == expected
    assert missing == []


def test_targeted_ldp_readback_requires_the_neighbor_under_mpls_ldp_parent():
    case = next(case for case in plans() if case["id"] == "link-ldp-targeted-peer")
    expected = case["expected"]
    correct = """ip routing
mpls ip
mpls ldp
   neighbor 192.0.2.2 targeted
"""
    assert campaign.filter_readback(correct, expected) == (expected, [])
    misplaced = """ip routing
mpls ip
neighbor 192.0.2.2 targeted
mpls ldp
"""
    actual, missing = campaign.filter_readback(misplaced, expected)
    assert "neighbor 192.0.2.2 targeted" not in actual
    assert "neighbor 192.0.2.2 targeted" in missing
    duplicate_wrong_parent = """ip routing
mpls ip
neighbor 192.0.2.2 targeted
mpls ldp
   neighbor 192.0.2.2 targeted
"""
    assert campaign.filter_readback(duplicate_wrong_parent, expected) == (expected, [])


def test_report_validator_accepts_complete_case_set_and_rejects_wrong_case_order(tmp_path):
    records = []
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
        records.append(case)
    payload = {
        "container_name": campaign.LAB_NAME,
        "network_mode": "none",
        "campaign_deadline_seconds": campaign.RUN_DEADLINE_SECONDS,
        "case_set_id": CASE_SET,
        "cases": records,
        "raw_cli_output_retained": False,
        "overall_status": "passed",
        "captured_utc": "2026-01-01T00:00:00+00:00",
    }
    path = tmp_path / "link-report.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    assert [row[0] for row in validate_report.validate_report(path)] == [
        case["id"] for case in plans()
    ]

    payload["cases"] = list(reversed(records))
    path.write_text(json.dumps(payload), encoding="utf-8")
    try:
        validate_report.validate_report(path)
    except validate_report.InvalidReport:
        pass
    else:
        raise AssertionError("report validator accepted reordered cases")


def test_failed_targeted_ldp_does_not_hide_following_link_tracking(monkeypatch, tmp_path):
    rejected = "neighbor 192.0.2.2 targeted"
    calls = []
    full_config = "\n".join(config_for(case["expected"]) for case in plans())

    class FakeCli:
        last_attempts = 1
        show_count = 0

        def __init__(self, container_id, deadline):
            self.container_id = container_id
            self.deadline = deadline

        def command(self, command, mode, **kwargs):
            calls.append(command)
            if command == rejected:
                raise campaign.StepError("cli_rejected", "invalid_input")
            if command == "show running-config":
                self.show_count += 1
                if self.show_count == 1:
                    return ""
                return full_config
            return ""

        def close(self):
            return None

    saved = {}

    def save(report):
        saved.update(report)
        return tmp_path / "campaign.json"

    monkeypatch.setattr(campaign, "verify_owned_container", lambda _: None)
    monkeypatch.setattr(campaign, "CampaignCli", FakeCli)
    monkeypatch.setattr(campaign, "save_report", save)
    status, _ = campaign.run_campaign("owned-test-id", CASE_SET)
    assert status == 1
    assert calls.count("show running-config") == 1 + len(plans())
    assert rejected in calls
    assert "track LINK-LAB interface ethernet 3 line-protocol" in calls
    assert saved["cases"][-1]["id"] == "link-object-tracking"
    assert saved["cases"][-1]["cli_status"] == "accepted"


def test_run_script_exposes_only_fixed_link_case_set():
    script = (Path(__file__).resolve().parents[2] / "lab/eos/run.sh").read_text()
    assert "campaign-link" in script
    assert '"eos-${variant}-v1"' in script


def test_clean_default_port_headers_are_not_collisions():
    _, _, markers = campaign.get_case_set(CASE_SET)
    defaults = "interface Ethernet1\n!\ninterface Ethernet2\n!\ninterface Ethernet3\n"
    assert not campaign.link_conflicts(defaults + "no mpls ip\n", markers)
    assert campaign.link_conflicts(defaults + "mpls ip\n", markers)
    for child in ("speed 1000full", "flowcontrol receive off", "flowcontrol send on"):
        assert campaign.link_conflicts(defaults + "   " + child, markers)


def test_three_real_guests_preserve_all_failures_and_matching_readbacks():
    from opennv_rosetta import parse

    base = Path(__file__).resolve().parents[2] / "fixtures/captures/eos/link"
    for trial, outcomes in enumerate(
        [
            ["cli_rejected", "passed", "cli_rejected", "passed", "passed", "cli_rejected"],
            ["passed", "readback_mismatch", "cli_rejected", "passed"],
            ["passed", "cli_rejected", "cli_rejected"],
        ],
        start=1,
    ):
        path = base / f"trial-{trial}.json"
        rows = validate_report.validate_report(path)
        assert [row[1] for row in rows] == outcomes
        assert all(row[-1] == "roundtrip" for row in rows)
        report = json.loads(path.read_text())
        assert report["network_mode"] == "none" and not report["raw_cli_output_retained"]
        assert (
            report["case_set_id"]
            == ["eos-link-v1", "eos-link-retry-v1", "eos-link-storm-v1"][trial - 1]
        )
    row = report["cases"][0]
    supplied = row["commands"][1]["command"]
    assert row["readback"] == ["track E3 interface Ethernet3 line-protocol"]
    assert supplied != row["readback"][0]
    assert parse("eos", supplied) == parse("eos", row["readback"][0])
