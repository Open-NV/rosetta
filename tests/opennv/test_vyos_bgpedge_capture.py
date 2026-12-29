"""The BGP configuration trial checks neither advertisements nor route installation."""

import hashlib
import json
import shlex
from datetime import datetime
from pathlib import Path

import pytest

from lab.vyos.bgpedge import preflight
from opennv_rosetta import check_device, parse, translate
from opennv_rosetta.references import check_references
from opennv_rosetta.render import normalized

ROOT = Path(__file__).parents[2]
LAB = ROOT / "lab/vyos/bgpedge"
FIRST = ROOT / "fixtures/captures/vyos/bgpedge"
SECOND = ROOT / "fixtures/captures/vyos/bgpedge-af"
# The first plan and sanitizer are pinned to fe1207a00a1e65a8384fbf74b059d5175ff79a3d
ORIGINAL = {
    "lab/vyos/bgpedge/candidate.set": "7fd26788e08fcdf4a1339e0866053d40e5cae8dbe211943dc7fc38fa5134d40e",
    "lab/vyos/bgpedge/sanitize.py": "9c353cfdbf9b3421e0abc502270efeecc07ea18f2910e91cc0c92b43e58973ac",
    "lab/vyos/bgpedge/preflight.py": "3a0f11baa221f811b2ef55554352c644aa82ed4d4526aaa0eb2628f76c45a572",
    "lab/vyos/bgpedge/expected.json": "2846c7e55f856ee5ba7682e5333de360072c2ee3a6a21af2e7d9085d1cd0075b",
}
SIGNED_ISO = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize("capture", [FIRST, SECOND])
def test_bgp_guest_identity_and_scope(capture):
    assert {p.name for p in capture.iterdir()} == {
        "candidate.set",
        "running-readback.set",
        "provenance.json",
        "vyos-iso.sha256",
        "vyos-iso-verification.txt",
    }
    report = json.loads((capture / "provenance.json").read_text())
    assert report["phase"] == "bgpedge"
    assert report["iso_sha256"] == SIGNED_ISO
    assert report["minisign_verified"] is True
    assert (capture / "vyos-iso.sha256").read_text() == (
        f"{SIGNED_ISO}  /inputs/vyos-2026.12.24-0014-rolling-generic-amd64.iso\n"
    )
    assert (capture / "vyos-iso-verification.txt").read_text() == (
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
    current = {f"lab/vyos/{name}": digest(LAB.parent / name) for name in files}
    # Shared launcher as used before the separate DHCP relay trial (100a40e1d28997952247904d241d0b9b08a5b196).
    current.update(
        {
            "lab/vyos/run.sh": "ff0c004b60a41a4bcecedf2f26040a3ff456096d660cd79b1b6d9f42a9f962aa",
            "lab/vyos/run-container.py": "3c67aba95b38352ae7f7f73d2b22a7f403113d877d749474b2f84146c8822ccb",
            "lab/vyos/run-container.sh": "1f2df4c340c922936cac9308986852d3e32526ba579dee5e7025bdde7f81bc3d",
            "lab/vyos/run-vyos-config.exp": "ed8169ca4c0ca978da5e504e71c99d0e945e7b323a0989a703617ffa4e741f1f",
        }
    )
    if capture == FIRST:
        current.update(ORIGINAL)
        assert report["observed_warnings"] == ["BGP neighbor 192.0.2.2 requires address-family"]
    else:
        assert report["member_address_family_warning"] is False
    assert report["runner_sha256"] == current
    assert (
        report["candidate_sha256"]
        == digest(capture / "candidate.set")
        == current["lab/vyos/bgpedge/candidate.set"]
    )
    assert report["readback_sha256"] == digest(capture / "running-readback.set")


@pytest.mark.parametrize("capture, count", [(FIRST, 14), (SECOND, 15)])
def test_bgp_readback_matches_policy_and_source(capture, count):
    expected = preflight.validate(SECOND / "candidate.set")
    current = (LAB / "candidate.set").read_text()
    extra = (
        "set protocols bgp neighbor 192.0.2.2 address-family ipv4-unicast route-map import DOC-IN\n"
    )
    if capture == FIRST:
        current = current.replace(extra, "")
        peers = expected["opennv-rosetta:device"]["vyos-bgp-policy"]["neighbor"]
        assert peers.pop(0)["address"] == "192.0.2.2"
    else:
        assert extra in current
    left, right = [
        (capture / name).read_text() for name in ("candidate.set", "running-readback.set")
    ]
    assert left == current
    commands = [tuple(shlex.split(line)) for line in right.splitlines()]
    assert len(commands) == len(set(commands)) == count
    assert set(commands) == {tuple(shlex.split(line)) for line in left.splitlines()}
    assert normalized(parse("vyos", right)) == normalized(expected)
    assert normalized(parse("vyos", translate("vyos", expected))) == normalized(expected)
    assert not check_references(expected)
    assert check_device("vyos", left, readback=right).comparison in {
        "identical",
        "equivalent-model",
    }


def test_missing_family_warning_is_not_hidden_by_successful_roundtrip():
    for folder in (FIRST, SECOND):
        for name in ("candidate.set", "running-readback.set"):
            report = check_device("vyos", (folder / name).read_text())
            assert report.candidate.round_trip
            assert not report.passed_offline_checks
            assert "vyos-bgp-redistribution-policy-review-required" in report.candidate.issues
            missing_family = "vyos-bgp-peer-group-address-family-review-required"
            assert (missing_family in report.candidate.issues) == (folder == FIRST)
