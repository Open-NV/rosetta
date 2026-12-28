"""Replay a real VyOS QinQ handoff and exercise failure and privacy boundaries."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.vyos.qinq import bundle, probe, report
from opennv_rosetta import check_device, parse, translate
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).resolve().parents[2]
CAPTURE = ROOT / "fixtures/captures/vyos/qinq"
CANDIDATE = (CAPTURE / "candidate.set").read_text()
READBACK = (CAPTURE / "running-readback.set").read_text()
DIGEST = "4030730363fe2b760149426aca2e953719a9736c40fa17a057900aee0610954e"
HEADER = f"start {DIGEST}\nlogin\nshell\nverified\nstarted\n"
BOUNDARY = "readback " + probe.encode_readback(READBACK.splitlines()) + "\n"
FLOWS = """flow v4_before 301 110 3 3
flow v6_before 301 110 3 3
flow v4_customer 301 111 3 0
flow v6_customer 301 111 3 0
flow v4_service 302 110 3 0
flow v6_service 302 110 3 0
flow v4_after 301 110 3 3
flow v6_after 301 110 3 3
"""
PROGRESS = HEADER + BOUNDARY + FLOWS + "pass\n"


def test_probe_image_and_frozen_trial():
    assert hashlib.sha256(bundle.archive()).hexdigest() == DIGEST
    assert CANDIDATE == probe.CANDIDATE
    trial = json.loads((CAPTURE / "trial-1.json").read_text())
    assert trial.pop("capture_time_utc").startswith("2026-12-28T")
    replay, readback = report.decode(PROGRESS, DIGEST, 0)
    assert readback == READBACK
    assert replay == trial
    assert replay["matched_statements"] == 6 and replay["status"] == "pass"
    assert sum(f["sent"] for f in replay["flows"]) == 24
    assert sum(f["delivered"] for f in replay["flows"]) == 12
    assert sum(f["replies"] for f in replay["flows"]) == 12


@pytest.mark.parametrize("native", [CANDIDATE, READBACK])
def test_qinq_readback_and_rendering(native):
    require_valid(native)
    expected = json.loads((CAPTURE / "expected.json").read_text())
    assert parse("vyos", native) == expected
    text = translate("vyos", expected)
    require_valid(text)
    assert parse("vyos", text) == expected
    candidate = check_device("vyos", native).candidate
    assert candidate.round_trip
    assert "vyos-qinq-tag-mtu-and-vrf-forwarding-review-required" in candidate.issues


@pytest.mark.parametrize(
    "before,after",
    [
        (DIGEST, "a" * 64),
        ("shell\n", ""),
        ("verified\n", "verified\nverified\n"),
        (BOUNDARY, "readback 0\n"),
        (BOUNDARY, BOUNDARY * 2),
        ("301 110 3 3", "301 110 3 2"),
        ("302 110 3 0", "302 110 3 1"),
        ("301 111", "301 110"),
        ("v4_customer", "v6_customer"),
        ("flow v4_before 301 110 3 3\n", ""),
        ("pass\n", ""),
        ("pass\n", "pass\nunknown\n"),
    ],
)
def test_invalid_progress_cannot_pass(before, after):
    with pytest.raises(ValueError):
        report.decode(PROGRESS.replace(before, after, 1), DIGEST, 0)


@pytest.mark.parametrize(
    "change",
    [
        "set interfaces ethernet eth0 vif-s 302 vif-c 110 address 192.0.2.1/24",
        "set interfaces ethernet eth1 vif 99 disable",
        "set interfaces ethernet eth0 disable",
        "set interfaces ethernet eth0 vrf RED",
        "set interfaces ethernet eth1 address 'unterminated",
        CANDIDATE.splitlines()[0],
    ],
)
def test_unexpected_or_duplicate_interface_state(change):
    with pytest.raises(probe.Failed):
        probe.encode_readback(READBACK.splitlines() + [change])


def test_partial_result_stays_incomplete():
    partial = HEADER + BOUNDARY + FLOWS.splitlines(keepends=True)[0]
    trial, readback = report.decode(partial, DIGEST, 124)
    assert trial["reason"] == "timeout" and trial["status"] == "fail"
    assert readback == READBACK and len(trial["flows"]) == 1
    with pytest.raises(ValueError):
        report.decode(partial + "fail preflight\n", DIGEST, 1)
    with pytest.raises(ValueError):
        report.decode(PROGRESS, DIGEST, 1)
