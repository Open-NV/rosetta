"""Offline checks for the fixed EOS large-community cEOS campaign."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from lab.eos.campaign import run as campaign
from lab.eos.campaign.validate_report import validate_report

ROOT = Path(__file__).resolve().parents[2]
CASE_SET_ID = "eos-largecomm-v1"


def test_large_community_plan_is_static_sourced_and_scoped():
    case_set_id, cases, markers = campaign.get_case_set(CASE_SET_ID)
    assert case_set_id == CASE_SET_ID
    assert len(cases) == 9
    assert len({case["id"] for case in cases}) == len(cases)
    assert len(markers) == 8
    assert all(case["source"].startswith("https://www.arista.com/") for case in cases)
    by_id = {case["id"]: case for case in cases}
    assert "10.10:20:30 40.40:50:60 1000:80:90" in " ".join(
        step["command"] for step in by_id["literal-replace-multiple"]["steps"]
    )
    assert "additive" in " ".join(
        step["command"] for step in by_id["literal-additive-multiple"]["steps"]
    )
    assert "large-community-list EOS-LC-LIST-REPLACE-A EOS-LC-LIST-REPLACE-B" in " ".join(
        step["command"] for step in by_id["list-replace-multiple-references"]["steps"]
    )
    assert "delete" in " ".join(step["command"] for step in by_id["list-delete"]["steps"])
    assert "match large-community EOS-LC-LIST-MATCH-A EOS-LC-LIST-MATCH-B exact_match" in " ".join(
        step["command"] for step in by_id["list-match-exact-multiple"]["steps"]
    )
    assert "send-community large" in " ".join(
        step["command"] for step in by_id["neighbor-send-large"]["steps"]
    )
    overflow = by_id["literal-uint32-overflow-control"]
    assert overflow["steps"][-1]["command"] == "set large-community 4294967296:1:1"
    assert overflow["expected"] == [
        "route-map EOS-LC-OVERFLOW permit 10",
        "   set large-community 4294967296:1:1",
    ]
    assert all("none" not in step["command"] for case in cases for step in case["steps"])


@pytest.mark.parametrize(
    "case_id", ["list-delete", "list-match-exact-multiple", "regexp-list-match"]
)
def test_filter_keeps_large_community_commands_in_their_route_map(case_id):
    _, cases, _ = campaign.get_case_set(CASE_SET_ID)
    case = next(item for item in cases if item["id"] == case_id)
    other = "route-map EOS-LC-DECOY permit 10\n   set local-pref 999\n"
    config = "\n".join(
        line.lstrip() if not line.startswith("   ") else line for line in case["expected"]
    )
    actual, missing = campaign.filter_readback(config + "\n" + other, case["expected"])
    assert actual == case["expected"]
    assert missing == []
    if case_id == "list-match-exact-multiple":
        swapped = config.replace(
            "route-map EOS-LC-LIST-MATCH permit 10", "route-map EOS-LC-DECOY permit 10"
        )
        actual, missing = campaign.filter_readback(swapped, case["expected"])
        assert actual != case["expected"]
        assert missing


def test_report_retains_overflow_as_a_valid_partial_case(tmp_path):
    _, cases, _ = campaign.get_case_set(CASE_SET_ID)
    records = []
    for case in cases:
        row = campaign.new_case_report(case)
        for command in row["commands"]:
            command["status"] = "accepted"
            command["attempts"] = 1
        row["commands"].append(
            {
                "index": len(case["steps"]),
                "command": "end",
                "mode": "exec",
                "status": "accepted",
                "attempts": 1,
            }
        )
        row["cli_status"] = "accepted"
        row["readback"] = list(case["expected"])
        row["missing"] = []
        row["status"] = "passed"
        records.append(row)
    overflow_case = cases[-1]
    overflow = records[-1]
    failed_index = len(overflow_case["steps"]) - 1
    overflow["commands"][failed_index].update(
        status="cli_rejected", attempts=1, cli_reason="invalid_input"
    )
    overflow["commands"][-1]["index"] = len(overflow_case["steps"])
    overflow["cli_status"] = "cli_rejected"
    overflow["failed_command_index"] = failed_index
    overflow["failed_command"] = overflow_case["steps"][failed_index]["command"]
    overflow["failure_category"] = "cli_rejected"
    overflow["status"] = "cli_rejected"
    overflow["readback"] = ["route-map EOS-LC-OVERFLOW permit 10"]
    overflow["missing"] = overflow_case["expected"][1:]
    report = {
        "container_name": campaign.LAB_NAME,
        "network_mode": "none",
        "case_set_id": CASE_SET_ID,
        "campaign_deadline_seconds": campaign.RUN_DEADLINE_SECONDS,
        "cases": records,
        "raw_cli_output_retained": False,
        "overall_status": "mismatches",
        "captured_utc": datetime.now(timezone.utc).isoformat(),
    }
    path = tmp_path / "partial.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    summary = validate_report(path)
    assert summary[-1][0] == "literal-uint32-overflow-control"
    assert summary[-1][1] == "cli_rejected"
    assert summary[-1][2] == overflow_case["expected"][1:]


def test_run_command_is_wired_without_invoking_a_guest():
    run = (ROOT / "lab/eos/run.sh").read_text(encoding="utf-8")
    plan = (ROOT / "lab/eos/campaign/largecomm-v1.json").read_text(encoding="utf-8")
    result = subprocess.run(["bash", "-n", str(ROOT / "lab/eos/run.sh")], check=False)
    assert result.returncode == 0
    assert "campaign-largecomm" in run
    assert "eos-largecomm-v1" in run
    assert '"case_set_id": "eos-largecomm-v1"' in plan
