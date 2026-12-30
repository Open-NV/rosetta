"""Offline checks for the isolated VyOS commit review candidate."""

from __future__ import annotations

import json
import re
from pathlib import Path

from lab.vyos.commit_review.preflight import CANDIDATE, CASE_IDS, validate

ROOT = Path(__file__).parents[2]


def test_candidate_matches_sourced_examples_and_round_trips():
    commands = validate()
    assert len(commands) == 10
    assert commands[0] == "set system config-management commit-revisions 20"
    assert commands[-1].startswith("set protocols static route6 ")
    sources = json.loads((ROOT / "fixtures/research/vyos.json").read_text())
    assert {row["id"] for row in sources if row.get("id") in CASE_IDS} == set(CASE_IDS)


def test_candidate_has_no_secrets_or_snmp_access_credentials():
    candidate = CANDIDATE.read_text()
    assert " service snmp contact " in candidate
    assert " service snmp location " in candidate
    assert not re.search(r"\b(community|user|authentication|privacy|password|secret)\b", candidate)


def test_preflight_does_not_accept_a_modified_candidate(tmp_path, monkeypatch):
    from lab.vyos.commit_review import preflight

    modified = tmp_path / "candidate.set"
    modified.write_text(CANDIDATE.read_text() + "set system host-name private\n")
    monkeypatch.setattr(preflight, "CANDIDATE", modified)
    try:
        preflight.validate()
    except ValueError as exc:
        assert "differs" in str(exc)
    else:
        raise AssertionError("modified candidate was accepted")
