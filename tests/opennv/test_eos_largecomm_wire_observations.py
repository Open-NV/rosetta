"""Validate sanitized EOS large-community peer captures against their provenance."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).parents[2]
CAPTURES = BASE / "fixtures/captures/eos/largecomm/peer"
RESEARCH = BASE / "fixtures/research/eos.json"
ARCHIVED_RUNNER_SHA256 = {
    "lab/eos/policy/invoke.py": "6610c07a327be54b09333e8e9af941dad87ca53fe003659f161517968f24117e",
    "lab/eos/policy/session.py": "46d2c33c80680d1f1e84be3c78049992281d46eabeb5263138ccba499ab527d9",
    "lab/eos/peer/peer_worker.py": "d24d261d970cd6b81bb7ad309e5aa25130b238271c449c4eb3dfac870ae50cc9",
    "lab/eos/run.sh": "735d0b50cccded881f9a2ac015fafd507e18613686ffb368eedc162ba7eb332a",
}
ARCHIVE_SHA512 = "175c78f91ee59a659bd8d23edbd99fc5d804e5bed195d2f5aecb3c73ee205f997e458687874fed6ac8e9fc8bda4d6402ab0cbe13cb4d13fb0340d689dff94d47"
SEED = [64512, 120, 99]
VALUES = [[64512, 120, 1], [4200000001, 4294967295, 4294967294]]
RUNNER_PATHS = {
    "lab/eos/run.sh",
    "lab/eos/cli_session.py",
    "lab/eos/peer/prepare.py",
    "lab/eos/peer/invoke.py",
    "lab/eos/peer/peer_worker.py",
    "lab/eos/policy/session.py",
    "lab/eos/policy/invoke.py",
    "lab/eos/policy/peer_worker.py",
    "lab/eos/policy/med_wire.py",
    "lab/eos/policy/large_community_session.py",
    "lab/eos/policy/large_community_invoke.py",
    "lab/eos/policy/large_community_peer_worker.py",
    "lab/eos/policy/large_community_wire.py",
}


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    assert parsed.tzinfo is not None
    assert parsed.utcoffset() == timezone.utc.utcoffset(parsed)
    return parsed


def test_three_peer_captures_match_their_exact_wire_and_provenance():
    research_rows = {row["id"]: row for row in read_json(RESEARCH)}
    expected = {
        "replace": {
            "mode": "policy-large",
            "selector": "large",
            "community_mode": "replace",
            "communities": VALUES,
            "seed_exported": False,
            "research_id": "eos-largecomm-peer-large",
        },
        "additive": {
            "mode": "policy-large-additive",
            "selector": "large",
            "community_mode": "additive",
            "communities": [SEED, *VALUES],
            "seed_exported": True,
            "research_id": "eos-largecomm-peer-large-additive",
        },
        "disabled": {
            "mode": "policy-large-disabled",
            "selector": "standard",
            "community_mode": "replace",
            "communities": [],
            "seed_exported": False,
            "research_id": "eos-largecomm-peer-large-disabled",
        },
    }
    intervals = []
    for variant, case in expected.items():
        root = CAPTURES / variant
        provenance = read_json(root / "provenance.json")
        wire = read_json(root / "wire.json")
        candidate = (root / "candidate.txt").read_text(encoding="utf-8").splitlines()
        verified = (root / "verified-lines.txt").read_text(encoding="utf-8").splitlines()
        candidate_set = set(candidate)
        verified_set = set(verified)

        assert provenance["platform"] == "eos"
        assert provenance["release"] == "4.35.8M"
        assert provenance["image"] == "cEOSarm-lab-4.35.8M.tar.xz"
        assert provenance["archive_sha512"] == ARCHIVE_SHA512
        assert provenance["mode"] == case["mode"]
        assert provenance["peer_tested"] is True
        assert provenance["forwarding_tested"] is False
        assert provenance["persistence_tested"] is False
        assert provenance["exit_code"] == 0

        started = timestamp(provenance["started_utc"])
        finished = timestamp(provenance["finished_utc"])
        captured = timestamp(wire["captured_utc"])
        # Provenance stores second precision, while wire timestamps keep microseconds.
        assert started <= captured < finished + timedelta(seconds=1)
        intervals.append((started, finished))

        runner_hashes = provenance["runner_sha256"]
        assert set(runner_hashes) == RUNNER_PATHS
        for name, expected_hash in runner_hashes.items():
            if name in ARCHIVED_RUNNER_SHA256:
                assert ARCHIVED_RUNNER_SHA256[name] == expected_hash
            else:
                assert sha256(BASE / name) == expected_hash
        artifact_hashes = provenance["artifact_sha256"]
        assert set(artifact_hashes) == {"candidate.txt", "verified-lines.txt", "wire.json"}
        for name, expected_hash in artifact_hashes.items():
            assert sha256(root / name) == expected_hash

        assert wire["container_network_mode"] == "none"
        assert wire["peer_namespace"] == "rosetta-peer"
        assert wire["synthetic_policy"] == {
            "accepted_inbound": "203.0.113.0/25",
            "denied_inbound": "203.0.113.128/25",
            "accepted_outbound": "198.51.100.0/25",
            "denied_outbound": "198.51.100.128/25",
        }
        assert wire["raw_cli_output_retained"] is False
        assert wire["raw_update_payload_retained"] is False
        checks = wire["checks"]
        assert checks["large_community_selector"] == case["selector"]
        assert checks["large_community_mode"] == case["community_mode"]
        assert checks["seed_large_community"] == SEED
        assert checks["seed_community_exported"] is case["seed_exported"]
        assert checks["exported_large_communities"] == case["communities"]
        assert checks["other_community_attributes"] is False
        assert checks["outbound_exact_set"] == ["198.51.100.0/25"]
        for key in (
            "inbound_allowed_selected_via_peer",
            "inbound_denied_absent",
            "both_export_candidates_selected_locally",
            "accepted_inbound_absent_after_withdrawal",
            "local_allowed_export_still_present",
            "local_denied_export_still_present",
        ):
            assert checks[key] is True

        research = research_rows[case["research_id"]]
        assert research["feature"] == "bgp-large-communities"
        assert (
            research["source"] == "https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp"
        )
        research_lines = {line.strip() for line in research["native"].splitlines() if line.strip()}
        assert research_lines <= candidate_set
        assert research_lines <= verified_set
        assert f"neighbor 192.0.2.102 send-community {case['selector']}" in verified_set
        assert "route-map LAB-EOS-SEED permit 10" in verified_set
        assert "set large-community 64512:120:99" in verified_set
        assert "network 198.51.100.0/25 route-map LAB-EOS-SEED" in verified_set

    assert intervals[0][1] <= intervals[1][0] <= intervals[1][1] <= intervals[2][0]
