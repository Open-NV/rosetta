"""Public, scoped evidence for one VyOS bond. No peer state is inferred."""

import json
from datetime import datetime
from hashlib import sha256
from pathlib import Path

from opennv_rosetta import check_device, parse, translate
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]
LAB = ROOT / "lab/vyos/evpnbond"
CAPTURE = ROOT / "fixtures/captures/vyos/evpnbond"
SHARED_RUNNER_BASELINE_SHA256 = {
    # These values are the hashes of `git show 8a8c22817c5e8a593e5e4f53c5c6b32f381479bc:<path>`.
    "lab/vyos/run.sh": "d0f0bc67413718ae175c19845d8d7483db0240f12c728135c6cf405d0e65b784",
    "lab/vyos/run-container.py": "f7a20b7233e7fd4eb59baaf9b9ab377983a6baa3598598d3ffe382416aaaeacd",
    "lab/vyos/run-container.sh": "f509c304da9082a90d490f15612723e10609d2286d218fc1856860ca9af728c5",
    "lab/vyos/run-vyos-config.exp": "c7ec29ca65d55e0673aefffd33534170d8fdc1570612ceccacf30a45b4f103bd",
}


def test_evpn_bond_capture_matches_the_candidate_and_cannot_prove_election():
    assert {p.name for p in CAPTURE.iterdir()} == {
        "candidate.set",
        "running-readback.set",
        "provenance.json",
        "vyos-iso.sha256",
        "vyos-iso-verification.txt",
    }
    report = json.loads((CAPTURE / "provenance.json").read_bytes())
    assert (
        report["guest_version"] == "VyOS 2026.12.24-0014-rolling"
        and report["minisign_verified"] is True
    )
    assert report["candidate_statement_count"] == report["readback_statement_count"] == 5
    assert report["phase"] == "evpnbond" and report["commit_readback_confirmed"] is True
    assert datetime.fromisoformat(report["started_utc"]) < datetime.fromisoformat(
        report["capture_time_utc"]
    )
    assert datetime.fromisoformat(report["capture_time_utc"]).replace(
        microsecond=0
    ) <= datetime.fromisoformat(report["finished_utc"])
    assert not any(
        report[k]
        for k in (
            "active_peer_or_election_asserted",
            "forwarding_asserted",
            "traffic_generated",
            "configuration_installed",
        )
    )
    assert report["raw_transcript_removed_after_sanitization"] is True
    assert (
        report["iso_sha256"]
        == (CAPTURE / "vyos-iso.sha256").read_text().split()[0]
        == "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
    )
    assert (
        (CAPTURE / "vyos-iso-verification.txt").read_text()
        == "Minisign signature verification succeeded with the official VyOS rolling key.\n"
    )
    assert report["container_limits"] == {"memory_gib": 3, "cpus": 1, "network": "none"}
    assert set(report["runner_sha256"]) == {
        "lab/vyos/" + path
        for path in [
            "Dockerfile",
            "run.sh",
            "run-container.py",
            "run-container.sh",
            "run-vyos-config.exp",
            "evpnbond/preflight.py",
            "evpnbond/sanitize.py",
            "evpnbond/candidate.set",
        ]
    }
    for path, digest in report["runner_sha256"].items():
        if path in SHARED_RUNNER_BASELINE_SHA256:
            assert digest == SHARED_RUNNER_BASELINE_SHA256[path]
        else:
            assert sha256((ROOT / path).read_bytes()).hexdigest() == digest
    cases = json.loads((ROOT / "fixtures/typed/vyos.json").read_bytes())
    assert report["vector_id"] == "vyos-evpn-mh-bond-numeric-esi"
    case = next(c for c in cases if c["id"] == report["vector_id"])
    native = (CAPTURE / "candidate.set").read_text()
    returned = (CAPTURE / "running-readback.set").read_text()
    assert native == (LAB / "candidate.set").read_text() == case["native"].rstrip() + "\n"
    assert sha256(native.encode()).hexdigest() == report["candidate_sha256"]
    assert sha256(returned.encode()).hexdigest() == report["readback_sha256"]
    assert len(returned.splitlines()) == 5 and returned.endswith("\n")
    for expected, observed in zip(native.splitlines(), returned.splitlines(), strict=True):
        prefix, value = expected.rsplit(" ", 1)
        assert observed in {expected, f"{prefix} '{value}'"}
    assert require_valid(native).valid and require_valid(returned).valid
    assert parse("vyos", native) == case["expected"] == parse("vyos", returned)
    assert parse("vyos", translate("vyos", case["expected"])) == case["expected"]
    check = check_device("vyos", returned)
    assert not check.passed_offline_checks
    assert "vyos-evpn-segment-and-df-election-review-required" in check.candidate.issues
