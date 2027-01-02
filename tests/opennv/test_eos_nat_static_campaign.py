"""Every static EOS command gets a separate attempt on the isolated router."""

import hashlib
import json
from pathlib import Path

from lab.eos.campaign import run as campaign
from lab.eos.campaign.validate_report import validate_report
from opennv_rosetta import parse, translate

ROOT = Path(__file__).parents[2]
TRIAL = ROOT / "fixtures/captures/eos/nat-static/trial-1"


def test_nat_readbacks_cover_both_fixtures_even_when_one_command_is_rejected():
    case_set_id, cases, markers = campaign.get_case_set("eos-nat44-static-v1")
    assert case_set_id == "eos-nat44-static-v1"
    fixtures = {
        item["id"]: item["native"].splitlines()
        for item in json.loads((ROOT / "fixtures/research/eos.json").read_text())
    }
    assert {"198.51.100.10", "198.51.100.20", "198.51.100.30", "198.51.100.40"} <= set(markers)
    seen = {}
    for case in cases:
        (source,) = case["source_fixture_ids"]
        commands = [step["command"] for step in case["steps"]]
        expected = case["expected"]
        assert commands == ["configure"] + [line.strip() for line in expected]
        assert expected[:3] == fixtures[source][:3]
        assert len(expected) == 4 and commands[-1].startswith("ip nat ")
        seen.setdefault(source, []).append(expected[-1])
        actual, missing = campaign.filter_readback("\n".join(fixtures[source]), expected)
        assert not missing and actual == expected
        wrong = "\n".join(expected).replace("Ethernet1", "Ethernet2")
        actual, missing = campaign.filter_readback(wrong, expected)
        assert not actual and expected[-1] in missing
    assert set(seen) == {"eos-nat44-static-ethernet", "eos-nat44-static-ports"}
    for source, commands in seen.items():
        assert commands == fixtures[source][3:]


def test_saved_nat_trial_readbacks_are_ordered_sanitized_and_bound_to_provenance():
    observations_path = TRIAL / "readback.json"
    provenance_path = TRIAL / "provenance.json"
    observations_bytes = observations_path.read_bytes()
    report = json.loads(observations_bytes)
    provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
    case_set_id, plans, _ = campaign.get_case_set("eos-nat44-static-v1")

    assert report["case_set_id"] == case_set_id
    assert validate_report(observations_path) == [
        (plan["id"], "passed", [], [], "roundtrip") for plan in plans
    ]
    assert provenance["observations_sha256"] == hashlib.sha256(observations_bytes).hexdigest()
    assert provenance["result"] == "matched"
    assert provenance["removed"] is True
    assert provenance["resources"]["network"] == report["network_mode"] == "none"
    assert report["raw_cli_output_retained"] is False

    assert len(report["cases"]) == len(plans) == 4
    for plan, record in zip(plans, report["cases"], strict=True):
        assert record["expected_readback"] == plan["expected"]
        assert record["readback"] == plan["expected"]
        assert campaign.filter_readback("\n".join(record["readback"]), plan["expected"]) == (
            plan["expected"],
            [],
        )
        nat_commands = [
            command for command in record["commands"] if command["command"].startswith("ip nat ")
        ]
        assert len(nat_commands) == 1
        assert nat_commands[0]["status"] == "accepted"
        assert nat_commands[0]["attempts"] == 1

        native = "\n".join(record["readback"]) + "\n"
        model = parse("eos", native)
        assert model == parse("eos", "\n".join(plan["expected"]) + "\n")
        assert model == parse("eos", translate("eos", model))
