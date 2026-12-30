"""Offline source, scope, and typed-model checks for VyOS access review."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lab.vyos.access_review import preflight
from opennv_rosetta import parse, translate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]
CANDIDATE = preflight.CANDIDATE


def test_candidate_is_four_ordered_groups_from_research_and_wireguard_docs():
    groups = preflight.validate()
    assert tuple(map(len, groups)) == (1, 1, 8, 2)
    assert groups[0] == ("set system config-management commit-revisions 30",)
    assert groups[1] == ("set system login operator-group LAB-OPS command-policy allow show",)
    assert groups[2][-2:] == (
        "set interfaces openvpn 'vtun20' tls certificate 'lab-server-cert'",
        "set interfaces openvpn 'vtun20' tls ca-certificate 'lab-ca'",
    )
    assert groups[3] == (
        "set interfaces wireguard wg23 address '198.51.100.23/32'",
        "set interfaces wireguard wg23 disable",
    )
    rows = json.loads((ROOT / "fixtures/research/vyos.json").read_text(encoding="utf-8"))
    selected = {row["id"] for row in rows if row.get("id") in preflight.CASE_IDS}
    assert selected == set(preflight.CASE_IDS)


def test_research_groups_typed_round_trip_and_candidate_paths():
    groups = preflight.validate()
    source_text = "\n".join(line for group in groups[:3] for line in group)
    typed = parse("vyos", source_text)
    assert parse("vyos", translate("vyos", typed)) == typed
    assert len(require_valid(CANDIDATE.read_text(encoding="ascii")).commands) == 12


def test_wireguard_has_only_disabled_reserved_interface_and_no_key_or_peer():
    candidate = CANDIDATE.read_text(encoding="ascii").lower()
    assert "198.51.100.23/32" in candidate
    assert "set interfaces wireguard wg23 disable" in candidate
    for forbidden in ("private-key", "public-key", "peer ", "preshared-key", "secret"):
        assert forbidden not in candidate


def test_openvpn_references_certificates_but_contains_no_key_material():
    candidate = CANDIDATE.read_text(encoding="ascii").lower()
    assert "tls certificate 'lab-server-cert'" in candidate
    assert "tls ca-certificate 'lab-ca'" in candidate
    for forbidden in ("auth-key", "crypt-key", "shared-secret-key", "password", "private-key"):
        assert forbidden not in candidate


def test_candidate_preflight_rejects_any_unexpected_command(tmp_path, monkeypatch):
    modified = tmp_path / "candidate.set"
    modified.write_text(CANDIDATE.read_text(encoding="ascii") + "set system host-name lab\n")
    monkeypatch.setattr(preflight, "CANDIDATE", modified)
    with pytest.raises(ValueError, match="four fixed source groups"):
        preflight.validate()


def test_wireguard_typed_model_boundary_is_explicit():
    source = "set interfaces wireguard wg23 address '198.51.100.23/32'\nset interfaces wireguard wg23 disable\n"
    with pytest.raises(ConfigError, match="WireGuard template"):
        parse("vyos", source)
