"""Regression checks for the captured VyOS address-family prefix limits."""

from __future__ import annotations

import hashlib
import json
import shlex
from datetime import datetime
from pathlib import Path

from opennv_rosetta import check_device, parse, translate

ROOT = Path(__file__).parents[2]
CAPTURE = ROOT / "fixtures/captures/vyos/aflimits"
RUNNER_FILES = (
    "lab/vyos/Dockerfile",
    "lab/vyos/run.sh",
    "lab/vyos/run-container.py",
    "lab/vyos/run-container.sh",
    "lab/vyos/run-vyos-config.exp",
    "lab/vyos/sanitize-config-capture.py",
    "lab/vyos/validate-extra.py",
    "lab/vyos/aflimits/candidate.set",
)
ARCHIVED_RUNNER_SHA256 = {
    "lab/vyos/run.sh": "c956ae181f25e46d62e9f2fe04fbff58d6a01110672415941386994ccd329650",
    "lab/vyos/run-container.py": "178366612ae74f1991057891dbeb9b28ccc7e2a3c73705ac3f1017ad9e39d30d",
    "lab/vyos/run-container.sh": "98fa6bb7ba43e3fefb8a1280748a231699a2ca585133aec63e6e3aa99fffb80f",
    "lab/vyos/run-vyos-config.exp": "88a6b9ab237584c8dbe11be5b7780d62208f50008bd2d743c35c0e017a2ff6b0",
    "lab/vyos/sanitize-config-capture.py": "56b06bab1c338ae47be0221ebd39b89d51f6ba32a487b5546bd59debf65323fa",
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _normalized_commands(text: str) -> list[tuple[str, ...]]:
    return [tuple(shlex.split(line)) for line in text.splitlines() if line.strip()]


def test_aflimits_capture_provenance_and_all_recorded_hashes_match():
    provenance = json.loads((CAPTURE / "provenance.json").read_text(encoding="ascii"))
    assert provenance["phase"] == "aflimits"
    assert provenance["readback_command"] == "show configuration commands"
    assert provenance["candidate_statement_count"] == 6
    assert provenance["readback_statement_count"] == 6
    assert provenance["commit_readback_confirmed"] is True
    assert provenance["guest_version"] == "VyOS 2026.12.24-0014-rolling"
    assert provenance["guest_type"] == "VyOS rolling live ISO under qemu-system-x86_64 TCG"
    assert provenance["persistence"].startswith("Live ISO only")
    assert provenance["peer_tested"] is False
    assert provenance["forwarding_tested"] is False
    assert provenance["persistence_tested"] is False
    assert provenance["interval_precision_seconds"] == 1

    capture_time = datetime.fromisoformat(provenance["capture_time_utc"])
    assert capture_time.tzinfo is not None
    assert len(provenance["capture_time_utc"].split(".")[-1].split("+")[0]) >= 6

    assert set(provenance["runner_sha256"]) == set(RUNNER_FILES)
    for relative_path, digest in provenance["runner_sha256"].items():
        if relative_path in ARCHIVED_RUNNER_SHA256:
            assert digest == ARCHIVED_RUNNER_SHA256[relative_path]
        else:
            assert _sha256(ROOT / relative_path) == digest

    expected_artifacts = {
        "candidate.set",
        "running-readback.set",
        "vyos-iso.sha256",
        "vyos-iso-verification.txt",
    }
    assert set(provenance["artifacts"]) == expected_artifacts
    for filename, digest in provenance["artifacts"].items():
        assert _sha256(CAPTURE / filename) == digest


def test_aflimits_capture_normalizes_cli_quotes_and_matches_candidate():
    candidate = (CAPTURE / "candidate.set").read_text(encoding="ascii")
    readback = (CAPTURE / "running-readback.set").read_text(encoding="ascii")
    assert candidate == (ROOT / "lab/vyos/aflimits/candidate.set").read_text(encoding="ascii")
    assert _normalized_commands(candidate) == _normalized_commands(readback)
    assert "neighbor '192.0.2.31'" in candidate
    assert "neighbor 192.0.2.31" in readback
    assert "neighbor '192.0.2.31'" not in readback
    data = parse("vyos", candidate)
    assert data == parse("vyos", readback) == parse("vyos", translate("vyos", data))
    comparison = check_device("vyos", candidate, readback=readback)
    assert comparison.comparison == "equivalent-model"
    assert (
        "vyos-bgp-outbound-prefix-limit-and-advertisement-review-required"
        in comparison.candidate.issues
    )


def test_aflimits_are_typed_independent_per_peer_and_address_family_directions():
    model = parse("vyos", (CAPTURE / "candidate.set").read_text(encoding="ascii"))
    bgp = model["opennv-rosetta:device"]["routing"]["bgp"]
    assert bgp["config"]["local-as"] == 64512
    peers = {peer["address"]: peer for peer in bgp["neighbor"]}
    assert set(peers) == {"192.0.2.31", "2001:db8:120::32"}
    assert peers["192.0.2.31"]["config"]["remote-as"] == 64513
    assert peers["2001:db8:120::32"]["config"]["remote-as"] == 64514

    (ipv4,) = peers["192.0.2.31"]["neighbor-afi-safi"]
    assert ipv4["name"] == "ipv4-unicast"
    assert ipv4["config"]["peer-controls"] == {
        "profile": "vyos",
        "maximum-prefix": 2500,
        "maximum-prefix-out": 400,
    }

    (ipv6,) = peers["2001:db8:120::32"]["neighbor-afi-safi"]
    assert ipv6["name"] == "ipv6-unicast"
    assert ipv6["config"]["peer-controls"] == {
        "profile": "vyos",
        "maximum-prefix-out": 600,
    }
    assert "maximum-prefix" not in ipv6["config"]["peer-controls"]
