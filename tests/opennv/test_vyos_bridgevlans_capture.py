"""Public bridge VLAN config readback and bounded guest provenance."""

from __future__ import annotations

import json
import shlex
from datetime import datetime
from hashlib import sha256
from pathlib import Path

from lab.vyos.bridgevlans import preflight
from opennv_rosetta import parse, translate
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]
LAB = ROOT / "lab/vyos/bridgevlans"
CAPTURE = ROOT / "fixtures/captures/vyos/bridgevlans"
ISO_SHA256 = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
SOURCE = "https://docs.vyos.io/en/1.5/configuration/interfaces/bridge.html"


def token_lines(text: str) -> list[tuple[str, ...]]:
    return sorted(tuple(shlex.split(line)) for line in text.splitlines() if line.strip())


def test_bridgevlans_capture_is_exact_and_has_bounded_provenance():
    required_files = {
        "candidate.set",
        "running-readback.set",
        "provenance.json",
        "vyos-iso.sha256",
        "vyos-iso-verification.txt",
    }
    assert required_files == {path.name for path in CAPTURE.iterdir()}
    assert not list(CAPTURE.glob("*.raw.txt"))

    report = json.loads((CAPTURE / "provenance.json").read_bytes())
    assert report["phase"] == "bridgevlans"
    assert report["guest_version"] == "VyOS 2026.12.24-0014-rolling"
    assert report["minisign_verified"] is True
    assert report["iso_sha256"] == ISO_SHA256
    assert report["source"] == SOURCE
    assert report["candidate_statement_count"] == report["readback_statement_count"] == 10
    assert report["commit_readback_confirmed"] is True
    assert report["raw_transcript_removed_after_sanitization"] is True
    assert report["hardware_identity_exported"] is False
    assert not any(
        report[key]
        for key in ("forwarding_asserted", "traffic_generated", "configuration_installed")
    )
    assert report["container_limits"] == {"memory_gib": 3, "cpus": 1, "network": "none"}
    assert report["qemu_network"] == "two isolated internal hubs; no host uplink"
    assert datetime.fromisoformat(report["started_utc"]) < datetime.fromisoformat(
        report["capture_time_utc"]
    )
    assert datetime.fromisoformat(report["capture_time_utc"]).replace(
        microsecond=0
    ) <= datetime.fromisoformat(report["finished_utc"])

    runner_hashes = report["runner_sha256"]
    required_runner_paths = {
        "lab/vyos/Dockerfile",
        "lab/vyos/run.sh",
        "lab/vyos/run-container.py",
        "lab/vyos/run-container.sh",
        "lab/vyos/run-vyos-config.exp",
        "lab/vyos/bridgevlans/preflight.py",
        "lab/vyos/bridgevlans/sanitize.py",
        "lab/vyos/bridgevlans/candidate.set",
    }
    # Shared dispatchers as executed at 1bb15fd2aed4a7ac31d61aa61797f94c7dfec151.
    historical = {
        "lab/vyos/run.sh": "c15ac6d81b11391956d2ce6f844f14602d74c24ce129a97b01c1e697f48fb130",
        "lab/vyos/run-container.py": "5dcd812e15eaecb09492ca9fda91ca104255e4411509e3248366074938bdf254",
        "lab/vyos/run-container.sh": "2ecfb6d896b978b9815f413f3089d4172dc1dea6da40bb617811d2fe2c6015db",
        "lab/vyos/run-vyos-config.exp": "69a0c758093c9e10ef7643fb8d11fdc9ab8b654fe7122f3faedb38e2df92edae",
    }
    assert runner_hashes == {
        path: historical.get(path) or sha256((ROOT / path).read_bytes()).hexdigest()
        for path in required_runner_paths
    }

    iso_record = (CAPTURE / "vyos-iso.sha256").read_text(encoding="ascii")
    assert iso_record == f"{ISO_SHA256}  /inputs/vyos-2026.12.24-0014-rolling-generic-amd64.iso\n"
    assert (CAPTURE / "vyos-iso-verification.txt").read_text(
        encoding="ascii"
    ) == "Minisign signature verification succeeded with the official VyOS rolling key.\n"

    candidate_text = (CAPTURE / "candidate.set").read_text(encoding="ascii")
    readback_text = (CAPTURE / "running-readback.set").read_text(encoding="ascii")
    assert candidate_text == (LAB / "candidate.set").read_text(encoding="ascii")
    assert sha256(candidate_text.encode("ascii")).hexdigest() == report["candidate_sha256"]
    assert sha256(readback_text.encode("ascii")).hexdigest() == report["readback_sha256"]
    assert token_lines(candidate_text) == token_lines(readback_text)
    assert len(token_lines(readback_text)) == 10 and readback_text.endswith("\n")
    assert "hw-id" not in readback_text and "02:00:00:00:10:" not in readback_text

    assert preflight.validate(CAPTURE / "candidate.set") == tuple(candidate_text.splitlines())
    assert require_valid(candidate_text).valid and require_valid(readback_text).valid
    expected_model = parse("vyos", candidate_text)
    assert parse("vyos", readback_text) == expected_model
    assert parse("vyos", translate("vyos", expected_model)) == expected_model
