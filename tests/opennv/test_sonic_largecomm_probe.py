"""Offline checks for the packaged SONiC VS FRR large-community probe."""

from __future__ import annotations

import hashlib
import json

from lab.sonic.largecomm import probe

CASES = json.loads(probe.CASES.read_text())


def test_manifest_is_pinned_and_has_documented_positive_and_negative_cases():
    assert hashlib.sha256(probe.CASES.read_bytes()).hexdigest() == probe.CASES_SHA
    assert len(CASES) == 13
    assert {case["feature"] for case in CASES} == set(probe.FEATURE_DAEMONS)
    assert sum(case["expect_syntax"] for case in CASES) == 9
    assert all(
        set(case) == {"id", "feature", "expect_syntax", "source", "native"} for case in CASES
    )
    assert all(case["native"].endswith("\n") for case in CASES)
    assert len({case["id"] for case in CASES}) == len(CASES)
    assert all(case["id"].startswith("largecomm-") for case in CASES)
    assert all(case["source"].startswith("https://") for case in CASES)


def test_manifest_covers_requested_large_community_forms():
    by_id = {case["id"]: case for case in CASES}
    assert "large-community-list standard" in by_id["largecomm-standard-list"]["native"]
    assert "large-community-list expanded" in by_id["largecomm-expanded-list"]["native"]
    assert "match large-community" in by_id["largecomm-match-exact"]["native"]
    assert "set large-community 65000:1:2 additive" in by_id["largecomm-set-additive"]["native"]
    assert "set large-community 65000:1:2 65000:3:4" in by_id["largecomm-set-replace"]["native"]
    assert "set large-community none" in by_id["largecomm-set-none-control"]["native"]
    assert "set large-comm-list delete LC-DEL" in by_id["largecomm-selective-delete"]["native"]
    assert "send-community large" in by_id["largecomm-neighbor-send-large"]["native"]
    assert "set large-community 65000:1\n" in by_id["largecomm-malformed-triple"]["native"]
    assert "send-community enormous" in by_id["largecomm-malformed-send-option"]["native"]
    assert not by_id["largecomm-set-none-control"]["expect_syntax"]


def test_probe_delegates_only_fixed_manifest_to_shared_isolated_runner(monkeypatch):
    calls = []

    def fake(**kwargs):
        calls.append(kwargs)
        return {"matched": True, "mode": kwargs["mode"]}

    monkeypatch.setattr(probe.shared, "run_profile", fake)
    result = probe.probe()
    assert result == {"matched": True, "mode": "bgp-large-community-frr-syntax-only"}
    assert calls == [
        {
            "cases_path": probe.CASES,
            "cases_sha": probe.CASES_SHA,
            "expected_count": 13,
            "feature_daemons": {"BGP large community": "bgpd"},
            "name": probe.shared.NAME,
            "owner": "opennv.rosetta.sonic.largecomm",
            "mode": "bgp-large-community-frr-syntax-only",
        }
    ]


def test_parser_result_classifier_requires_exact_sanitized_status():
    positive = {"exit": 0, "diagnostic": False, "unknown_command": False}
    negative = {"exit": 2, "diagnostic": True, "unknown_command": True}
    assert probe.shared.accepted(CASES[0], positive)
    assert not probe.shared.accepted(CASES[0], dict(positive, exit=1))
    assert probe.shared.accepted(
        next(case for case in CASES if not case["expect_syntax"]), negative
    )
    assert not probe.shared.accepted(
        next(case for case in CASES if not case["expect_syntax"]), dict(negative, diagnostic=False)
    )
