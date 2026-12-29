from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pytest

from lab.eos.campaign import run as campaign
from lab.eos.campaign import validate_report

CASE_SET = "eos-mac-aging-v1"


def plans():
    return campaign.get_case_set(CASE_SET)[1]


def _passing_report() -> dict:
    case_set_id, cases, _ = campaign.get_case_set(CASE_SET)
    records = []
    for plan in cases:
        record = campaign.new_case_report(plan)
        for command in record["commands"]:
            command.update(status="accepted", attempts=1)
        record["commands"].append(
            {
                "index": len(record["commands"]),
                "command": "end",
                "mode": "exec",
                "status": "accepted",
                "attempts": 1,
            }
        )
        record.update(
            cli_status="accepted",
            readback=list(plan["expected"]),
            missing=[],
            status="passed",
        )
        records.append(record)
    return {
        "container_name": campaign.LAB_NAME,
        "network_mode": "none",
        "case_set_id": case_set_id,
        "campaign_deadline_seconds": campaign.RUN_DEADLINE_SECONDS,
        "cases": records,
        "raw_cli_output_retained": False,
        "overall_status": "passed",
        "captured_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
    }


def test_mac_aging_case_set_has_only_fixed_values_and_documented_drop_entry():
    case_set_id, cases, markers = campaign.get_case_set(CASE_SET)
    assert case_set_id == CASE_SET
    assert [case["id"] for case in cases] == [
        "aging-120-seconds",
        "aging-disabled-zero",
        "aging-minimum-10-seconds",
        "aging-maximum-1000000-seconds",
        "static-unicast-drop",
    ]
    expected_aging = [120, 0, 10, 1000000]
    for case, value in zip(cases[:4], expected_aging, strict=True):
        command = f"mac address-table aging-time {value}"
        assert case["steps"] == [
            {"command": "configure", "mode": "global"},
            {"command": command, "mode": "global"},
        ]
        assert case["expected"] == [command]
        assert (
            len(
                [
                    line
                    for line in case["expected"]
                    if line.startswith("mac address-table aging-time ")
                ]
            )
            == 1
        )
    drop = cases[4]
    assert drop["steps"][-1] == {
        "command": "mac address-table static 0200.0000.0240 vlan 240 drop",
        "mode": "global",
    }
    assert drop["expected"] == [
        "mac address-table aging-time 1000000",
        "vlan 240",
        "name LAB_MAC_AGING_240",
        drop["steps"][-1]["command"],
    ]
    assert [
        line for line in drop["expected"] if line.startswith("mac address-table aging-time ")
    ] == ["mac address-table aging-time 1000000"]
    assert markers == (
        "mac address-table aging-time ",
        "LAB_MAC_AGING_240",
        "0200.0000.0240",
        "vlan 240",
    )
    campaign.validate_cases(cases)
    for case in cases:
        assert case["source"].startswith("https://www.arista.com/")
        assert case["assumption"]


def test_case_set_selection_rejects_unknown_names():
    with pytest.raises(ValueError, match="unknown fixed"):
        campaign.get_case_set("eos-mac-aging-v2")


@pytest.mark.parametrize(
    "config",
    [
        "mac address-table aging-time 300\n",
        "vlan 240\n name LAB_MAC_AGING_240\n",
        "mac address-table static 0200.0000.0240 vlan 240 drop\n",
    ],
)
def test_preflight_rejects_existing_mac_aging_campaign_objects(config):
    _, _, markers = campaign.get_case_set(CASE_SET)
    assert (
        campaign.initial_config_conflict(config, markers) == "pre-existing routing campaign object"
    )


@pytest.mark.parametrize(
    "expected,config,matched",
    [
        (["mac address-table aging-time 120"], "mac address-table aging-time 120\n", True),
        (["mac address-table aging-time 120"], "mac address-table aging-time 1200\n", False),
        (["mac address-table aging-time 10"], "mac address-table aging-time 1000000\n", False),
        (
            ["mac address-table aging-time 120"],
            "interface Ethernet1\n mac address-table aging-time 120\n",
            False,
        ),
        (
            ["mac address-table static 0200.0000.0240 vlan 240 drop"],
            "mac address-table static 0200.0000.0240 vlan 240 drop\n",
            True,
        ),
        (
            ["mac address-table static 0200.0000.0240 vlan 240 drop"],
            "mac address-table static 0200.0000.0240 vlan 240 interface Ethernet1\n",
            False,
        ),
    ],
)
def test_readback_requires_exact_global_command(expected, config, matched):
    actual, missing = campaign.filter_readback(config, expected)
    assert (actual == expected) is matched
    assert missing == ([] if matched else expected)


def test_replay_accepts_exact_fixed_report_and_rejects_prefix_substitution(tmp_path):
    path = tmp_path / "mac-aging-report.json"
    report = _passing_report()
    path.write_text(json.dumps(report), encoding="utf-8")
    summary = validate_report.validate_report(path)
    assert [row[0] for row in summary] == [case["id"] for case in plans()]
    assert all(row[1] == "passed" for row in summary)

    report["cases"][0]["readback"] = ["mac address-table aging-time 1200"]
    report["cases"][0]["missing"] = ["mac address-table aging-time 120"]
    report["cases"][0]["status"] = "readback_mismatch"
    report["overall_status"] = "mismatches"
    path.write_text(json.dumps(report), encoding="utf-8")
    with pytest.raises(validate_report.InvalidReport):
        validate_report.validate_report(path)


def test_runner_takes_a_fresh_readback_after_each_shared_prefix_command(monkeypatch, tmp_path):
    saved = {}
    calls = []

    class FakeCli:
        last_attempts = 1

        def __init__(self, container_id, deadline):
            self.lines = []

        def command(self, command, mode, **kwargs):
            calls.append(command)
            if command == "show running-config":
                return ("\n".join(self.lines) + "\n") if self.lines else "hostname LAB\n"
            if command.startswith("mac address-table aging-time "):
                self.lines = [
                    line
                    for line in self.lines
                    if not line.startswith("mac address-table aging-time ")
                ]
                self.lines.append(command)
            elif command == "vlan 240":
                self.lines.append(command)
            elif command == "name LAB_MAC_AGING_240":
                self.lines.append(" name LAB_MAC_AGING_240")
            elif command.startswith("mac address-table static "):
                self.lines.append(command)
            return ""

        def close(self):
            return None

    monkeypatch.setattr(campaign, "verify_owned_container", lambda _: None)
    monkeypatch.setattr(campaign, "CampaignCli", FakeCli)
    monkeypatch.setattr(
        campaign,
        "save_report",
        lambda report: saved.update(report=report) or tmp_path / "capture.json",
    )

    status, _ = campaign.run_campaign("test-owned-id", CASE_SET)
    assert status == 0
    assert calls.count("show running-config") == 1 + len(plans())
    assert [record["status"] for record in saved["report"]["cases"]] == ["passed"] * len(plans())
    assert [record["readback"] for record in saved["report"]["cases"]] == [
        case["expected"] for case in plans()
    ]


def test_shell_runner_exposes_only_the_fixed_mac_aging_hook():
    runner = (Path(__file__).parents[2] / "lab/eos/run.sh").read_text()
    assert "campaign-mac-aging) start_container campaign-mac-aging ;;" in runner
    assert '"$SCRIPT_DIR/campaign/run.py" "$cid" eos-mac-aging-v1' in runner


@pytest.mark.parametrize("second", [120, 0, 1000000])
def test_ambiguous_aging_values_never_pass(second):
    with pytest.raises(campaign.CampaignError, match="Ambiguous"):
        campaign.filter_readback(
            f"mac address-table aging-time 120\nmac address-table aging-time {second}\n",
            ["mac address-table aging-time 120"],
        )


def test_observed_boundaries_and_drop_replay_even_when_timer_follows_vlan():
    from opennv_rosetta import ROOT, parse, translate
    from tools.eos_campaign_audit import EOS, _native

    path = EOS / "mac-aging/trial-1.json"
    assert len(validate_report.validate_report(path)) == 5
    report = json.loads(path.read_bytes())
    assert report["case_set_id"] == CASE_SET and report["overall_status"] == "passed"
    for case, seconds in zip(report["cases"], (120, 0, 10, 1000000, 1000000), strict=True):
        actual = parse("eos", _native(case["readback"]))
        assert actual == parse("eos", _native(case["expected_readback"]))
        assert actual == parse("eos", translate("eos", actual))
        assert actual[ROOT]["mac-aging"] == {"profile": "eos", "global-seconds": seconds}
        if case["id"] == "static-unicast-drop":
            assert actual[ROOT]["static-fdb"]["entry"] == [
                {"vlan": 240, "mac-address": "0200.0000.0240", "drop": True}
            ]
        else:
            assert "static-fdb" not in actual[ROOT]
