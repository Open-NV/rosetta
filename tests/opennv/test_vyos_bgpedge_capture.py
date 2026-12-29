"""The BGP configuration trial checks neither advertisements nor route installation."""

import hashlib
import json
import shlex
from datetime import datetime
from pathlib import Path

from lab.vyos.bgpedge import preflight
from opennv_rosetta import check_device, parse, translate
from opennv_rosetta.references import check_references
from opennv_rosetta.render import normalized

ROOT = Path(__file__).parents[2]
LAB = ROOT / "lab/vyos/bgpedge"
CAPTURE = ROOT / "fixtures/captures/vyos/bgpedge"
SIGNED_ISO = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_bgp_guest_identity_and_scope():
    assert {p.name for p in CAPTURE.iterdir()} == {
        "candidate.set",
        "running-readback.set",
        "provenance.json",
        "vyos-iso.sha256",
        "vyos-iso-verification.txt",
    }
    report = json.loads((CAPTURE / "provenance.json").read_text())
    assert report["phase"] == "bgpedge"
    assert report["iso_sha256"] == SIGNED_ISO
    assert report["minisign_verified"] is True
    assert (CAPTURE / "vyos-iso.sha256").read_text() == (
        f"{SIGNED_ISO}  /inputs/vyos-2026.12.24-0014-rolling-generic-amd64.iso\n"
    )
    assert (CAPTURE / "vyos-iso-verification.txt").read_text() == (
        "Minisign signature verification succeeded with the official VyOS rolling key.\n"
    )
    assert report["guest_version"] == "VyOS 2026.12.24-0014-rolling"
    assert report["source"] == "https://docs.vyos.io/en/1.5/configuration/protocols/bgp.html"
    assert report["container_limits"] == {"memory_gib": 3, "cpus": 1, "network": "none"}
    assert report["guest_resources"] == {"vcpus": 1, "memory_mib": 2048}
    assert report["qemu_network"] == "one isolated internal hub; no host uplink"
    assert report["commit_readback_confirmed"] is True
    assert report["raw_transcript_removed_after_sanitization"] is True
    assert all(
        report[k] is False
        for k in (
            "bgp_session_asserted",
            "route_installation_asserted",
            "hardware_identity_exported",
            "test_traffic_injected",
            "forwarding_asserted",
            "configuration_installed",
        )
    )
    start, observed, end = [
        datetime.fromisoformat(report[k])
        for k in ("started_utc", "capture_time_utc", "finished_utc")
    ]
    assert start < observed <= end
    files = [
        "Dockerfile",
        "run.sh",
        "run-container.py",
        "run-container.sh",
        "run-vyos-config.exp",
        "bgpedge/preflight.py",
        "bgpedge/sanitize.py",
        "bgpedge/candidate.set",
        "bgpedge/expected.json",
    ]
    assert report["runner_sha256"] == {
        f"lab/vyos/{name}": digest(LAB.parent / name) for name in files
    }
    assert (
        report["candidate_sha256"]
        == digest(CAPTURE / "candidate.set")
        == preflight.CANDIDATE_SHA256
    )
    assert report["readback_sha256"] == digest(CAPTURE / "running-readback.set")


def test_bgp_readback_matches_policy_and_source():
    expected = preflight.validate(CAPTURE / "candidate.set")
    left, right = [
        (CAPTURE / name).read_text() for name in ("candidate.set", "running-readback.set")
    ]
    assert left == (LAB / "candidate.set").read_text()
    commands = [tuple(shlex.split(line)) for line in right.splitlines()]
    assert len(commands) == len(set(commands)) == 14
    assert set(commands) == {tuple(shlex.split(line)) for line in left.splitlines()}
    assert normalized(parse("vyos", right)) == normalized(expected)
    assert normalized(parse("vyos", translate("vyos", expected))) == normalized(expected)
    assert not check_references(expected)
    assert check_device("vyos", left, readback=right).comparison in {
        "identical",
        "equivalent-model",
    }
