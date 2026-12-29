"""Bounded evidence for a VyOS live-ISO DHCP relay commit."""

import hashlib
import json
import shlex
from datetime import datetime
from pathlib import Path

from lab.vyos.relayedge import preflight, sanitize
from opennv_rosetta import parse, translate
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]
EVIDENCE = ROOT / "fixtures/captures/vyos"
LAB = ROOT / "lab/vyos"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_capture(phase, oracle, count):
    folder = EVIDENCE / phase
    assert {p.name for p in folder.iterdir()} == {
        "candidate.set",
        "running-readback.set",
        "provenance.json",
        "vyos-iso.sha256",
        "vyos-iso-verification.txt",
    }
    report = json.loads((folder / "provenance.json").read_text())
    assert report["phase"] == phase
    assert report["guest_version"] == sanitize.VERSION
    assert report["iso_sha256"] == sanitize.ISO_SHA256
    assert (folder / "vyos-iso.sha256").read_text() == (
        f"{sanitize.ISO_SHA256}  /inputs/vyos-2026.12.24-0014-rolling-generic-amd64.iso\n"
    )
    assert (folder / "vyos-iso-verification.txt").read_text() == (
        "Minisign signature verification succeeded with the official VyOS rolling key.\n"
    )
    assert report["guest_resources"] == {"vcpus": 1, "memory_mib": 2048}
    assert report["container_limits"] == {"cpus": 1, "network": "none", "memory_gib": 3}
    assert report["qemu_network"] == "two isolated internal hubs; no host uplink"
    assert report["guest_type"] == "VyOS rolling live ISO under QEMU TCG"
    started, captured, finished = [
        datetime.fromisoformat(report[key].replace("Z", "+00:00"))
        for key in ("started_utc", "capture_time_utc", "finished_utc")
    ]
    assert started < captured < finished
    assert report["candidate_statement_count"] == report["readback_statement_count"] == count
    for field in (
        "commit_readback_confirmed",
        "raw_transcript_removed_after_sanitization",
        "minisign_verified",
    ):
        assert report[field] is True
    for field in (
        "hardware_identity_exported",
        "configuration_installed",
        "traffic_generated",
        "forwarding_asserted",
    ):
        assert report[field] is False
    candidate, readback = folder / "candidate.set", folder / "running-readback.set"
    assert digest(candidate) == report["candidate_sha256"] == oracle.CANDIDATE_SHA256
    assert digest(readback) == report["readback_sha256"]
    assert (LAB / phase / "candidate.set").read_bytes() == candidate.read_bytes()
    rows = oracle.validate(candidate)
    observed = readback.read_text(encoding="ascii")
    assert len(rows) == len(observed.splitlines()) == count
    assert sorted(map(shlex.split, rows)) == sorted(map(shlex.split, observed.splitlines()))
    assert require_valid(observed).valid
    assert parse("vyos", observed) == oracle.EXPECTED_MODEL
    assert parse("vyos", translate("vyos", oracle.EXPECTED_MODEL)) == oracle.EXPECTED_MODEL
    return report


def test_relayedge_guest_and_offline_replay_are_distinct():
    report = check_capture("relayedge", preflight, 6)
    assert report["original_launcher_exit"] == 1
    assert report["runner_revision"] == "c6fc05fbe466611ae6974053ea5a9d20d775a919"
    assert "same transcript offline" in report["verification_note"]
    assert (
        digest(EVIDENCE / "relayedge/provenance.json")
        == "a31c06b22ee28097f454414494d4abd130869f18ffea786cefa184e2824aad77"
    )
    assert (
        report["replay_sanitizer_sha256"]
        != report["runner_sha256"]["lab/vyos/relayedge/sanitize.py"]
    )


def test_relaydual_commit_and_reordered_device_output():
    from lab.vyos.relaydual import preflight as dual

    report = check_capture("relaydual", dual, 14)
    assert report["original_launcher_exit"] == 0
    assert report["runner_revision"] == "ebd27a9b920fbe967921eeac3f9f42308a00ee8e"
    assert (
        digest(EVIDENCE / "relaydual/provenance.json")
        == "cc03ef02efb2f0bc25ec39bbcc7649927ec0aae0b0b88a8ddcd5ff571c18127e"
    )
    assert len(report["runner_sha256"]) == 11
    # Verify immutable launcher digests from ebd27a9, before relay packet trials.
    historical = {
        # The later metric phase also changed the shared Expect runner.
        "lab/vyos/run-vyos-config.exp": "c89c6b8d57fa123c7256902e7d44dec51a63c2609274f821f31271989bb0b51e",
        "lab/vyos/run.sh": "f949d4020948417881184a4fefa065e0b1174026d705e56ad00f86cec1292d00",
        "lab/vyos/run-container.py": "f5d502dacf9d02a4034b4f97029648f8892e3edb89e2b3eb69c15b610337f906",
        "lab/vyos/run-container.sh": "62e421d9af9dd65b3375a5a61ffd434a37fc8d386e3da5b182a42b97a29f058f",
    }
    for name, expected in report["runner_sha256"].items():
        assert (historical.get(name) or digest(ROOT / name)) == expected
    rows = (EVIDENCE / "relaydual/running-readback.set").read_text().splitlines()
    assert [row for row in rows if "dhcpv6-relay listen-interface" in row] == [
        "set service dhcpv6-relay listen-interface eth1 address '2001:db8:200::1'"
    ]
