"""Keep boot attempts separate and verify the exact released relay evidence."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from lab.vyos.relayedge import preflight
from lab.vyos.relayprobe import report
from opennv_rosetta import parse, translate
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]
ARCHIVE = ROOT / "fixtures/captures/vyos/relayprobe"
TRIALS = {
    # Revision, complete archived record digest, final marker and reason.
    1: (
        "4ac74507b52f2c93042badca1046c674cd51703c",
        "50c14f1a27de04b749a219422ff577f1576d8bd6d178034adab62a76c08502cb",
        "verified",
        "incomplete",
    ),
    2: (
        "6a82100fe02c07d45a8ff155ae97b5a0b2fcfb61",
        "12829282fb8db4f6fba8f2e44724b8d175cfcbdf171b45ee87c6c06fc286e70a",
        "complete",
        None,
    ),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def test_no_unreviewed_relay_probe_trials():
    assert {p.name for p in ARCHIVE.iterdir()} == {f"trial-{n}" for n in TRIALS}


@pytest.mark.parametrize("trial", TRIALS)
def test_relay_trial_provenance_and_release_boundary(trial):
    folder = ARCHIVE / f"trial-{trial}"
    revision, expected_digest, step, reason = TRIALS[trial]
    raw = (folder / "trial.json").read_bytes()
    assert digest(raw) == expected_digest
    evidence = json.loads(raw)
    assert evidence.pop("runner_revision") == revision
    files = evidence.pop("runner_sha256")
    assert len(files) == 9
    assert files["lab/vyos/relayprobe/probe.py"] == evidence["probe_sha256"]
    assert files["lab/vyos/relayprobe/candidate.set"] == evidence["candidate_sha256"]
    assert evidence["candidate_sha256"] == report.CANDIDATE_SHA256
    assert digest((folder / "candidate.set").read_bytes()) == report.CANDIDATE_SHA256
    assert evidence["iso"] == {
        "name": report.ISO_NAME,
        "sha256": report.ISO_SHA256,
        "signature_verified": True,
    }
    assert evidence["container"] == {"network": "none", "cpus": 1, "memory_gib": 3}
    assert evidence["guest"] == {
        "vcpus": 1,
        "memory_mib": 2048,
        "emulation": "qemu-system-x86_64 TCG",
    }
    assert evidence["last_step"] == step
    assert evidence["reason"] == reason
    success = step == "complete"
    assert evidence.pop("runner_exit") == int(not success)
    assert evidence["status"] == ("pass" if success else "fail")
    assert evidence["metrics"] == (dict.fromkeys(report.CHECKS, 1) if success else {})
    assert evidence["four_message_exchange_confirmed"] is success
    assert evidence["relay_address_and_client_identity_confirmed"] is success
    for key in (
        "lease_renewal_tested",
        "host_network_or_uplink_used",
        "physical_forwarding_asserted",
        "option_82_discard_tested",
    ):
        assert evidence[key] is False
    start = evidence.pop("started_utc")
    end = evidence.pop("ended_utc")
    observed = datetime.fromisoformat(evidence["observed_utc"])
    assert start <= observed.strftime("%Y-%m-%dT%H:%M:%SZ") <= end
    if trial > 1:
        previous = json.loads((ARCHIVE / f"trial-{trial - 1}/trial.json").read_text())
        assert previous["ended_utc"] < start
    original = evidence.pop("original_report_sha256")
    assert digest((json.dumps(evidence, indent=2, sort_keys=True) + "\n").encode()) == original
    allowed = {"candidate.set", "trial.json"}
    if step in ("readback", "complete"):
        allowed.add("running-readback.set")
        native = (folder / "running-readback.set").read_text()
        assert digest(native.encode("ascii")) == evidence["readback_sha256"]
        assert require_valid(native).valid
        assert parse("vyos", native) == preflight.EXPECTED_MODEL
        assert (
            parse("vyos", translate("vyos", preflight.EXPECTED_MODEL)) == preflight.EXPECTED_MODEL
        )
    else:
        assert evidence["readback_sha256"] is None
    assert {p.name for p in folder.iterdir()} == allowed
