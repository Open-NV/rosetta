"""Recheck the private-bridge forwarding trial without starting a switch."""

import hashlib
import json
from pathlib import Path

import pytest

from lab import batch
from lab.eos.campaign.run import CampaignError
from lab.eos.stp_live import peer, probe
from opennv_rosetta import check_device, parse, translate

BASE = Path(__file__).resolve().parents[2] / "fixtures"
SAVED = BASE / "captures/eos/stp-live"
DEVICES = BASE / "devices/stp"


def read():
    return json.loads((SAVED / "observations.json").read_bytes())


def test_trial_verifies_translation_private_peer_and_config_hashes(tmp_path):
    raw = (SAVED / "observations.json").read_bytes()
    capture = json.loads((SAVED / "provenance.json").read_bytes())
    assert hashlib.sha256(raw).hexdigest() == capture["capture_sha256"]
    assert capture["network"] == "none" and capture["removed"] is True
    assert capture["plan_sha256"] == probe.signature(probe.PHASES)
    assert capture["peer_sha256"] == hashlib.sha256(probe.WORKER.read_bytes()).hexdigest()
    assert capture["receivers"] == ["Ethernet2", "Ethernet4", "Ethernet6"]
    assert capture["sender"] == "Ethernet3"
    assert probe.translated() == probe.PROTECTED
    assert probe.PROTECTED in probe.PHASES["translated"]
    assert probe.counts(read()) == (8, 8)
    jobs, _ = batch.arguments(["--eos", "stp-live", "--plan"])
    folder = tmp_path / "captures/stp_live"
    folder.mkdir(parents=True)
    (folder / "observations.json").write_bytes(raw)
    assert batch.case_counts(jobs[0], tmp_path) == {"passed": 8, "failed": 0}


def test_guards_stop_delivery_only_to_the_affected_port_and_clear_on_manual_reset():
    phases = read()["phases"]
    for name, row in phases.items():
        assert row["bpdu_sent"] == (2 if name in {"explicit", "override", "inherited"} else 0)
        assert row["received"][1:] == [4, 0]
        assert row["before"] == row["after"]
    for stop, recovery in [("explicit", "recovered"), ("inherited", "restored")]:
        assert phases[stop]["received"][0] == 0 and phases[stop]["status"] == "errdisabled"
        assert phases[recovery]["received"][0] == 4 and phases[recovery]["status"] == "connected"
        assert phases[stop]["before"] == phases[recovery]["before"]
        assert probe.PHASES[recovery] == (
            (probe.PORT, "shutdown"),
            (probe.PORT, "no shutdown"),
        )
    assert phases["override"]["received"] == [4, 4, 0]
    assert phases["override"]["status"] == "connected"
    assert probe.GLOBAL in phases["override"]["after"]
    assert probe.GLOBAL in phases["inherited"]["after"]


def test_selected_running_config_detects_loss_of_the_local_exception():
    phases = read()["phases"]
    files = {}
    for name in ("inherited", "override"):
        text = (DEVICES / ("eos-" + name + ".cfg")).read_text()
        files[name] = text
        assert probe.settings(text + "end\n") == phases[name]["before"]
        model = parse("eos", text)
        assert parse("eos", translate("eos", model)) == model
    report = check_device("eos", files["override"], readback=files["inherited"])
    assert not report.passed_offline_checks
    assert report.comparison == "different"
    assert report.changed_fields == ("interfaces/interface/config/eos-bpdu-guard",)
    assert "stp-port-overrides-edge-default-review-required" in report.candidate.issues
    assert "stp-port-overrides-edge-default-review-required" not in report.readback.issues


@pytest.mark.parametrize(
    "stage,key,value",
    [
        ("explicit", "received", [0, 0, 0]),
        ("inherited", "received", [4, 4, 0]),
        ("override", "received", [4, 4, 1]),
        ("override", "bpdu_sent", 0),
        ("explicit", "detached", False),
        ("recovered", "status", "errdisabled"),
        ("restored", "after", []),
        ("translated", "before", []),
        ("global-filter", "bpdu_sent", 1),
    ],
)
def test_changed_delivery_or_missing_evidence_does_not_pass(stage, key, value):
    report = read()
    report["phases"][stage][key] = value
    assert probe.counts(report) == (7, 8)


def test_guest_work_is_scoped_to_the_owned_private_links(monkeypatch, tmp_path):
    monkeypatch.delenv("ROSETTA_EOS_SWITCH", raising=False)
    with pytest.raises(RuntimeError, match="isolated"):
        peer.private_ports()
    with pytest.raises(ValueError):
        probe.run("os-by-name", tmp_path / "none")
    with pytest.raises(CampaignError):
        probe.settings("interface Ethernet2\n   spanning-tree guard loop\nend\n")
    with pytest.raises(CampaignError):
        probe.settings("banner login\ninterface Ethernet2\nend\n")
    with pytest.raises(CampaignError):
        probe.settings("interface Ethernet2\nend\ninterface Ethernet3\n")
    for line in ("Et22 connected 53 full", "Et2 connected 54 full", "Et2\nconnected 53"):
        with pytest.raises(CampaignError):
            probe.port_status(line)
    assert probe.port_status("Et2     errdisabled  53   full") == "errdisabled"
    assert probe.port_status("Ethernet2 connected 53") == "connected"
    for key in ("peer", "plan"):
        report = read()
        report[key] = "0" * 64
        with pytest.raises(ValueError):
            probe.counts(report)
    report = read()
    report["phases"]["explicit"]["bpdu_sent"] = True
    with pytest.raises(ValueError):
        probe.counts(report)
