"""Replay both accepted policy values and the captured serial lab order."""

from __future__ import annotations

import hashlib
import json
import shlex
from datetime import datetime, timedelta
from pathlib import Path

from opennv_rosetta import ROOT, check_device, parse, translate

PROJECT = Path(__file__).resolve().parents[2]
RECORDS = PROJECT / "fixtures/captures"
VYOS = RECORDS / "vyos/largecomm"


def _record(folder):
    return json.loads((RECORDS / folder / "provenance.json").read_bytes())


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_large_community_serial_guest_order():
    catalyst = json.loads((RECORDS / "iosxe/c8000v-largecomm/trial-1.json").read_bytes())
    sonic = _record("sonic/largecomm")
    sequence = [
        catalyst,
        sonic["syntax"],
        sonic["configdb"],
        _record("eos/largecomm"),
        *[_record("eos/largecomm/peer/" + name) for name in ("replace", "additive", "disabled")],
        _record("eos/largecomm-decimal"),
        json.loads((VYOS / "trial-1/attempt.json").read_bytes()),
        _record("vyos/largecomm"),
    ]
    last = None
    for run in sequence:
        start = datetime.fromisoformat(run["started_utc"])
        end = datetime.fromisoformat(run["finished_utc"])
        assert start.tzinfo and end.tzinfo and start <= end
        if last is not None:
            assert last <= start
        last = end


def test_signed_iso_candidate_and_runner_identities():
    r = _record("vyos/largecomm")
    assert r["phase"] == "largecomm"
    assert r["guest_version"] == "VyOS 2026.12.24-0014-rolling"
    assert r["iso_sha256"] == "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
    assert r["minisign_verified"] is True
    assert r["raw_transcript_removed_after_sanitization"] is True
    assert r["commit_readback_confirmed"] is True
    assert r["readback_command"] == "show configuration commands"
    assert r["container_limits"] == {"cpus": 1, "memory_gib": 3, "network": "none"}
    assert r["candidate_statement_count"] == r["readback_statement_count"] == 16
    assert r["known_default_omissions"] == []
    assert r["peer_tested"] is r["forwarding_tested"] is r["persistence_tested"] is False
    start, observed, end = (
        datetime.fromisoformat(r[k]) for k in ("started_utc", "capture_time_utc", "finished_utc")
    )
    assert r["interval_precision_seconds"] == 1
    assert start <= observed < end + timedelta(seconds=1)
    assert r["runner_revision"] == "5a4931e95b5ff121554d1e28749c9844181a66c0"
    sources = (
        "Dockerfile",
        "run.sh",
        "run-container.sh",
        "run-container.py",
        "run-vyos-config.exp",
        "sanitize-config-capture.py",
        "validate-extra.py",
        "largecomm/candidate.set",
    )
    # Immutable digests from this trial revision, also checked by tools/runner_history.py.
    archived = {
        "lab/vyos/run-vyos-config.exp": "a05975cff71379343bc8e397a7c1a690bf3a30766125858f9e30b60e998a7662",
        "lab/vyos/sanitize-config-capture.py": "ce436358834ddb8f0129abea69ff267e304472c818ecdd19c2283e238a3d1218",
        "lab/vyos/run.sh": "c1eb6b92fc69251c6d0c770505046c4e4bc9690fb5f0508b184af4e553d7ee01",
        "lab/vyos/run-container.sh": "3616c700b3f48bf1713b1ec7d04828d032a06ac0a8327bbf3d4e1844cb988c9d",
        "lab/vyos/run-container.py": "ed46703ccc711a1960a19f86ecfca141f044c2b870e85e6d4f20cfb4ed668fdf",
    }
    assert r["runner_sha256"] == {
        "lab/vyos/" + f: archived.get("lab/vyos/" + f, _digest(PROJECT / "lab/vyos" / f))
        for f in sources
    }
    artifacts = (
        "candidate.set",
        "running-readback.set",
        "vyos-iso.sha256",
        "vyos-iso-verification.txt",
    )
    assert r["artifacts"] == {name: _digest(VYOS / name) for name in artifacts}
    assert r["artifacts"]["candidate.set"] == r["runner_sha256"]["lab/vyos/largecomm/candidate.set"]


def test_large_community_committed_model_and_clear_delete_difference():
    candidate = (VYOS / "candidate.set").read_text("ascii")
    observed = (VYOS / "running-readback.set").read_text("ascii")
    assert sorted(map(shlex.split, candidate.splitlines())) == sorted(
        map(shlex.split, observed.splitlines())
    )
    model = parse("vyos", observed)
    assert model == parse("vyos", candidate) == parse("vyos", translate("vyos", model))
    report = check_device("vyos", candidate, readback=observed)
    assert report.comparison == "equivalent-model"
    assert "bgp-large-community-policy-and-advertisement-review-required" in report.candidate.issues
    policy = model[ROOT]["routing-policy"]
    numeric, regex = policy["bgp-filter"]
    assert [(r["sequence"], r["action"]) for r in numeric["filter-rule"]] == [
        (10, "permit"),
        (20, "deny"),
    ]
    assert regex["filter-rule"][0]["member"] == ["4200000001:100:[0-9]+"]
    maps = {m["name"]: m["statement"][0] for m in policy["route-map"]}
    assert maps["LC-LAB-ADD"]["match-large-community"]["list-ref"] == numeric["name"]
    assert {name: r["set-large-community"] for name, r in maps.items()} == {
        "LC-LAB-ADD": {"profile": "vyos", "operation": "add", "member": ["4200000001:100:7"]},
        "LC-LAB-REPLACE": {
            "profile": "vyos",
            "operation": "replace",
            "member": ["4200000001:100:8", "4200000001:100:9"],
        },
        "LC-LAB-DELETE": {"profile": "vyos", "operation": "delete", "list-ref": regex["name"]},
        "LC-LAB-CLEAR": {"profile": "vyos", "operation": "none"},
    }
