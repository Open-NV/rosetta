"""Recheck saved Ethernet traffic and database reports without booting either guest."""

import hashlib
import json
from copy import deepcopy
from pathlib import Path

import pytest

from lab import batch
from lab.eos.learning import probe
from lab.sonic.export_campaign import canonical_input
from opennv_rosetta import ROOT, check_device, parse, translate

BASE = Path(__file__).resolve().parents[2]
FIXTURES = BASE / "fixtures"
EOS = FIXTURES / "captures/eos/learning"
SONIC = FIXTURES / "captures/sonic/campaigns/sonic-learning-7"


def read(path):
    return json.loads(path.read_bytes())


def test_batch_has_matching_independent_results_and_private_peers(tmp_path):
    jobs, _ = batch.arguments(["--eos", "learning", "--sonic", "campaign-learning-7.json"])
    assert len(batch.waves(jobs, 6, 2)) == 1
    result = read(FIXTURES / "captures/batch/mac-learning.json")
    assert ["eos", "sonic"] in result["observed_overlaps"]
    assert all(row["exit_code"] == row["failed"] == 0 for row in result["results"].values())
    report = (EOS / "observations.json").read_bytes()
    source = read(EOS / "provenance.json")
    assert hashlib.sha256(report).hexdigest() == source["artifact_sha256"]["observations.json"]
    assert source["removed"] and source["container"]["network"] == "none"
    assert source["plan_sha256"] == probe.signature(probe.PHASES)
    private = tmp_path / "captures/learning"
    private.mkdir(parents=True)
    (private / "observations.json").write_bytes(report)
    job = next(job for job in jobs if job.profile == "eos")
    assert batch.case_counts(job, tmp_path) == {"passed": 8, "failed": 0}
    assert result["results"]["eos"]["passed"] == 8
    assert result["results"]["sonic"]["passed"] == 7


def test_stored_switch_text_table_and_forwarding_agree_and_recover():
    report = read(EOS / "observations.json")
    research = {r["id"]: r["native"] for r in read(FIXTURES / "research/eos.json")}
    phases = report["phases"]
    assert probe.counts(report) == (8, 8)
    assert phases["baseline"]["config"] == phases["reset"]["config"] == phases["restored"]["config"]
    disabled = {"port": {2}, "other-port": {3}, "vlan": {2, 3}, "both": {2, 3}}
    for name, row in phases.items():
        text = "\n".join(row["config"]) + "\n"
        assert probe.select(text) == row["config"]
        model = parse("eos", text)
        assert parse("eos", translate("eos", model)) == model
        if name in {*disabled, "bundle"}:
            assert research["eos-mac-learning-lab-" + name] == text
            settings = model[ROOT]["mac-learning"]
            assert [r["vlan-id"] for r in settings.get("vlan", [])] == (
                [314] if name in {"both", "vlan"} else []
            )
            assert [r["name"] for r in settings.get("interface", [])] == {
                "port": ["Ethernet2"],
                "both": ["Ethernet2"],
                "other-port": ["Ethernet3"],
                "vlan": [],
                "bundle": ["Port-Channel21"],
            }[name]
        else:
            assert "mac-learning" not in model[ROOT]
        assert row["frames"]["training"] == [4, 4]
        for index, source in enumerate((2, 3)):
            suppressed = source in disabled.get(name, set())
            assert row["learned"][index] is (not suppressed)
            expected_ports = {2, 3, 5} if suppressed else {source}
            assert row["frames"]["replies"][index] == [
                4 if port in expected_ports else 0 for port in (2, 3, 5, 6)
            ]


def test_misplaced_controls_unexpected_frames_and_loss_of_evidence_fail():
    report = read(EOS / "observations.json")
    for field in ("complete", "worker_sha256", "plan_sha256"):
        with pytest.raises(ValueError):
            probe.counts({**report, field: False})
    for key, wrong in (
        ("learned", [True, True]),
        ("repeat", False),
        ("accepted", [False]),
        ("config", []),
    ):
        damaged = deepcopy(report)
        damaged["phases"]["vlan"][key] = wrong
        assert probe.counts(damaged) == (7, 8)
    report["phases"]["port"]["frames"]["replies"][0][-1] = 4
    assert probe.counts(report) == (7, 8)
    good = " 314  0200.aa00.0102  DYNAMIC  Ethernet2"
    assert probe.observe(good, 1) == [True, False]
    for bad in (good.replace("314", "315"), good.replace("Ethernet2", "Et3"), good + "\n" + good):
        with pytest.raises(probe.CampaignError):
            probe.observe(bad, 1)
    with pytest.raises(probe.CampaignError):
        probe.select("interface Ethernet7\n   no switchport mac address learning\n")


def test_every_sonic_port_value_matches_a_saved_database_read():
    manifest = read(SONIC / "manifest.json")
    plan = read(BASE / "lab/sonic/campaign-learning-7.json")
    rows = {r["id"]: r for r in read(FIXTURES / "research/sonic.json")}
    assert [case["case_id"] for case in manifest["cases"]] == plan["source_fixture_ids"]
    assert manifest["passed"] == 7 and manifest["failed"] == 0
    for case in manifest["cases"]:
        key = case["case_id"]
        record = read(SONIC / (key + ".json"))
        raw = rows[key]["native"]
        expected = json.loads(raw)
        assert record["issues"] == []
        assert record["status"] == case["status"] == "passed"
        assert (
            record["input_sha256"]
            == case["input_sha256"]
            == hashlib.sha256(canonical_input(expected)).hexdigest()
        )
        assert record["provenance"]["database"] == "CONFIG_DB"
        assert record["artifact"]["sha256"] == plan["artifact_sha256"]
        assert record["sanitized_readback_config"] == record["expected_config"] == expected
        assert json.loads(translate("sonic", parse("sonic", raw))) == expected
        review = check_device("sonic", raw).candidate
        assert review.round_trip and not review.passed
        assert "sonic-port-learning-schema-and-forwarding-review-required" in review.issues
