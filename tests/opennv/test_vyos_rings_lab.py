"""Offline controls for the single-port live ISO ring experiment."""

import hashlib
import json
import runpy
import subprocess
import sys
from pathlib import Path

import pytest

from opennv_rosetta import parse, translate
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab/vyos"
CANDIDATE = LAB / "rings/candidate.set"
SCRIPT = LAB / "sanitize-config-capture.py"
ring_state = runpy.run_path(str(SCRIPT))["ring_state"]


def reading(name, current=128):
    return f"""{name}BEGIN
Ring parameters for eth0:
Pre-set maximums:
RX: 256
RX Mini: 0
TX: 256
Current hardware settings:
RX: {current}
RX Jumbo: 0
TX: {current}
{name}END"""


@pytest.mark.parametrize(
    "broken",
    [
        lambda t: t + t,
        lambda t: t.replace("RING0END", ""),
        lambda t: t.replace("eth0", "eth1"),
        lambda t: t.replace("RX: 128", "RX: 4096"),
        lambda t: t.replace("RX: 128", "RX: 0"),
        lambda t: t.replace("TX: 128", "TX: 128\nTX: 128"),
        lambda t: t.replace("Current hardware settings:", "Missing"),
        lambda t: t.replace("TX: 128", "TX: unknown"),
    ],
)
def test_ambiguous_or_unusable_driver_readings_are_unknown(broken):
    assert ring_state(broken(reading("RING0")), "RING0") is None


@pytest.mark.parametrize("size,outcome", [(256, False), (128, True), (None, None)])
def test_record_driver_reading_separately_from_commit(tmp_path, size, outcome):
    scratch = tmp_path / "input"
    scratch.mkdir()
    dest = tmp_path / "output"
    source = CANDIDATE.read_text()
    (scratch / "rings.set").write_text(source)
    raw = scratch / "rings.raw.txt"
    boot = (
        "set system host-name 'lab-default'\nset interfaces ethernet eth0 hw-id '02:00:00:00:00:19'"
    )
    raw.write_text(
        "\n".join(
            [
                "ROSETTA_RINGS_INITIAL_START",
                "show configuration commands",
                boot,
                "ROSETTA_RINGS_INITIAL_END",
                reading("RING0", 256),
                "Version: VyOS 2026.12.24-0014-rolling",
                "ROSETTA_RINGS_READBACK_START",
                "show configuration commands",
                boot,
                source,
                "ROSETTA_RINGS_READBACK_END",
                reading("RING1", size) if size else "",
                "",
            ]
        )
    )
    subprocess.run(
        [sys.executable, str(SCRIPT), str(scratch), str(dest), "rings"],
        check=True,
        capture_output=True,
        timeout=7,
    )
    assert not raw.exists()
    assert all("lab-default" not in f.read_text() for f in dest.iterdir())
    assert (dest / "running-readback.set").read_text() == source
    report = json.loads((dest / "provenance.json").read_text())
    assert report["requested_sizes_observed"] is outcome
    assert report["commit_readback_confirmed"]
    assert report["ring_observation_before"]["current"] == {"rx": 256, "tx": 256}
    assert report["candidate_sha256"] == hashlib.sha256(CANDIDATE.read_bytes()).hexdigest()
    assert not report["traffic_generated"] and not report["physical_nic_tested"]
    assert all("02:00:00:00:00:19" not in f.read_text() for f in dest.iterdir())


def test_bounded_candidate_pinned_to_the_sourced_vyos_variant():
    candidate = CANDIDATE.read_text()
    assert len(require_valid(candidate).commands) == 3
    digest = hashlib.sha256(CANDIDATE.read_bytes()).hexdigest()
    assert digest in (LAB / "run-container.py").read_text()
    case = next(
        r
        for r in json.loads((ROOT / "fixtures/research/vyos.json").read_text())
        if r["id"] == "vyos-rings-virtio-128"
    )
    assert case["native"].strip() == candidate.strip()
    expected = parse("vyos", candidate)
    assert parse("vyos", translate("vyos", expected)) == expected


@pytest.mark.parametrize(
    "changed",
    [
        "",
        "set system host-name 'replacement'",
        "set system host-name 'default'\nset system host-name 'default'",
    ],
)
def test_hostname_outside_ring_candidate_must_be_unchanged(tmp_path, changed):
    root = tmp_path / "state"
    source = CANDIDATE.read_text()
    (tmp_path / "rings.set").write_text(source)
    (tmp_path / "rings.raw.txt").write_text(
        "\n".join(
            [
                "ROSETTA_RINGS_INITIAL_START",
                "show configuration commands",
                "set system host-name 'default'",
                "ROSETTA_RINGS_INITIAL_END",
                "Version: VyOS 2026.12.24-0014-rolling",
                "ROSETTA_RINGS_READBACK_START",
                "show configuration commands",
                changed,
                source,
                "ROSETTA_RINGS_READBACK_END",
                "",
            ]
        )
    )
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(tmp_path), str(root), "rings"],
        capture_output=True,
        timeout=8,
    )
    assert result.returncode != 0
    assert not root.exists()


def test_two_isolated_guests_reported_the_requested_ring_sizes_after_commit():
    root = ROOT / "fixtures/captures/vyos/rings"
    expected = json.loads((root / "expected.json").read_text())
    assert (root / "candidate.set").read_bytes() == CANDIDATE.read_bytes()
    for config in ("candidate.set", "running-readback.set"):
        assert parse("vyos", (root / config).read_text()) == expected
    assert parse("vyos", translate("vyos", expected)) == expected
    captures = []
    for trial in (1, 2):
        record = json.loads((root / f"trial-{trial}.json").read_text())
        assert record["candidate_sha256"] == hashlib.sha256(CANDIDATE.read_bytes()).hexdigest()
        assert record["guest_version"] == "VyOS 2026.12.24-0014-rolling"
        assert (
            record["iso_sha256"]
            == "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
        )
        assert record["minisign_verified"] and record["commit_readback_confirmed"]
        assert record["container_limits"]["network"] == "none"
        assert record["requested_sizes_observed"] is True
        assert record["readback_statement_count"] == 3
        assert record["ring_observation_before"]["current"] == {"rx": 256, "tx": 256}
        assert record["ring_observation_after"]["current"] == {"rx": 128, "tx": 128}
        assert not record["physical_nic_tested"] and not record["traffic_generated"]
        captures.append(record["capture_time_utc"])
    assert captures[0] < captures[1]
