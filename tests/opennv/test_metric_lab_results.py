"""Tie BGP policy checks to the exact inputs, selected rows and peer outcomes."""

import json
from datetime import datetime
from hashlib import sha256
from pathlib import Path

import pytest

from lab.eos.campaign.validate_report import validate_report
from lab.eos.policy import continue_policy, session
from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate

BASE = Path(__file__).resolve().parents[2]
ARCHIVE = BASE / "fixtures/captures"


def test_eos_med_exchange_and_final_permit_are_bound():
    root = ARCHIVE / "eos/policy-med"
    raw = (root / "trial-1.json").read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "81ffe19a3a86b923ca0681047309776625d8bad503b63bf93acc51a20c80ba0b"
    )
    trial = json.loads(raw)
    assert trial["runner_revision"] == "0da12a978dde6d9fa99ca702ee44dce054f7fc53"
    assert trial["release"] == "4.35.8M"
    assert trial["forwarding_tested"] is trial["persistence_tested"] is False
    assert trial["artifacts"] == {
        name: sha256((root / name).read_bytes()).hexdigest()
        for name in ("med.cfg", "candidate.txt", "exchange.json")
    }
    steps = continue_policy.steps(session.STEPS, med=True)
    assert (root / "candidate.txt").read_text().splitlines() == [cmd for cmd, _ in steps]
    observed = (root / "med.cfg").read_text()
    assert observed == continue_policy.selected_config(observed, med=True)
    model = parse("eos", observed)
    assert parse("eos", translate("eos", model)) == model
    maps = model[ROOT]["routing-policy"]["route-map"]
    row = next(m["statement"] for m in maps if m["name"] == "LAB-EOS-OUT")
    assert [(s["sequence"], s["action"]) for s in row] == [
        (10, "permit"),
        (20, "deny"),
        (30, "permit"),
    ]
    assert row[0]["on-match"] == {"profile": "eos", "next": True}
    assert row[2]["set-metric"] == {"profile": "eos", "operation": "replace", "value": 75}
    outcome = json.loads((root / "exchange.json").read_text())
    assert (
        datetime.fromisoformat(trial["started_utc"])
        < datetime.fromisoformat(outcome["captured_utc"])
        < datetime.fromisoformat(trial["finished_utc"])
    )
    assert outcome["container_network_mode"] == "none"
    assert outcome["raw_cli_output_retained"] is False
    assert outcome["synthetic_policy"] == {
        "accepted_inbound": "203.0.113.0/25",
        "denied_inbound": "203.0.113.128/25",
        "accepted_outbound": "198.51.100.0/25",
        "denied_outbound": "198.51.100.128/25",
    }
    assert outcome["checks"] == {
        "inbound_rechecked_after_export": True,
        "exported_med": 75,
        "inbound_allowed_selected_via_peer": True,
        "inbound_denied_absent": True,
        "both_export_candidates_selected_locally": True,
        "outbound_exact_set": ["198.51.100.0/25"],
        "outbound_denied_absent": True,
        "accepted_inbound_absent_after_withdrawal": True,
        "local_allowed_export_still_present": True,
        "local_denied_export_still_present": True,
    }


@pytest.mark.parametrize("trial", (1, 2))
def test_ambiguous_spaced_sign_is_retained_and_rejected_offline(trial):
    path = ARCHIVE / f"eos/route-metric/trial-{trial}.json"
    results = validate_report(path)
    data = json.loads(path.read_text())
    assert data["overall_status"] == "mismatches"
    rejected = [r for r in data["cases"] if r["status"] == "cli_rejected"]
    assert len(rejected) == 1
    row = rejected[0]
    assert row["failed_command"] == ("set metric + 10" if trial == 1 else "set metric - 10")
    assert row["commands"][row["failed_command_index"]]["cli_reason"] == "ambiguous_command"
    with pytest.raises(ConfigError):
        parse("eos", "route-map LAB permit 10\n " + row["failed_command"] + "\n")
    if trial == 1:
        assert len(results) == 1
        assert "   set metric 75" in row["readback"]
        skipped = [cmd["command"] for cmd in row["commands"] if cmd["status"] == "not_run"]
        assert "set metric - 10" in skipped
        return
    assert len(results) == 6
    passed = [r for r in data["cases"] if r["status"] == "passed"]
    assert [r["readback"][1].split()[-1] for r in passed] == ["+10", "-10", "1", "4294967295", "0"]
    for item in passed:
        assert item["expected_readback"] == item["readback"]
        native = "\n".join(item["readback"]) + "\n"
        model = parse("eos", native)
        assert parse("eos", translate("eos", model)) == model
        assert translate("eos", model).splitlines()[1].strip() == item["readback"][1].strip()


def test_sonic_declared_policy_recordings_replay_with_types_and_list_order():
    folder = ARCHIVE / "sonic/campaigns/sonic-route-map-actions-6"
    plan = json.loads((BASE / "lab/sonic/campaign-route-map-actions-6.json").read_text())
    manifest = json.loads((folder / "manifest.json").read_text())
    assert manifest["passed"] == 6 and manifest["failed"] == 0
    assert [row["case_id"] for row in manifest["cases"]] == plan["source_fixture_ids"]
    for key in ("artifact_sha256", "image_config_id", "source_revision", "build_label"):
        assert manifest[key] == plan[key]
    fixtures = {
        r["id"]: r["native"]
        for r in json.loads((BASE / "fixtures/research/sonic.json").read_text())
    }
    for key in plan["source_fixture_ids"]:
        doc = json.loads((folder / f"{key}.json").read_text())
        assert doc["case_id"] == key and doc["status"] == "passed" and not doc["issues"]
        actual = doc["sanitized_readback_config"]
        assert actual == doc["expected_config"] == json.loads(fixtures[key])
        assert sha256(fixtures[key].encode()).hexdigest() == doc["input_sha256"]
        typed = parse("sonic", fixtures[key])
        assert parse("sonic", json.dumps(actual)) == typed
        assert json.loads(translate("sonic", typed)) == actual


def test_vyos_metric_commit_matches_all_eight_input_pairs_in_device_order():
    root = ARCHIVE / "vyos/metric"
    raw = (root / "trial-1.json").read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "906b82f28d2b532abc4b9e5ff322863b127932e429d640a4c94f38d3c0b7f091"
    )
    record = json.loads(raw)
    assert record["runner_revision"] == "0da12a978dde6d9fa99ca702ee44dce054f7fc53"
    assert record["signature_verified"] is True
    assert record["candidate"] == "lab/vyos/metric/candidate.set"
    candidate = (BASE / record["candidate"]).read_bytes()
    observed = (root / "running-readback.set").read_bytes()
    assert sha256(candidate).hexdigest() == record["runner_sha256"][record["candidate"]]
    assert sha256(observed).hexdigest() == record["readback_sha256"]
    statements = candidate.decode("ascii").splitlines()
    returned = observed.decode("ascii").splitlines()
    assert len(returned) == record["readback_statement_count"] == 16
    assert sorted(statements) == sorted(returned)
    assert statements != returned
    outcomes = []
    for i, line in enumerate(statements[::2], 1):
        name = line.split()[3]
        assert statements[2 * i - 1] == f"set policy route-map {name} rule 10 action permit"
        outcomes.append({"index": i, "name": name, "status": "accepted"})
    assert record["variant_outcomes"] == outcomes
    assert record["accepted_variant_count"] == len(outcomes) == 8
    assert record["rejected_variant_count"] == 0
    assert (
        check_device("vyos", candidate.decode(), readback=observed.decode()).comparison
        == "equivalent-model"
    )
    for flag in (
        "traffic_generated",
        "peer_tested",
        "persistence_tested",
        "metric_behavior_asserted",
    ):
        assert record[flag] is False
