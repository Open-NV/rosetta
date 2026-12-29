"""Offline tests for the sanitized PREF64 wire-observation report."""

from __future__ import annotations

import hashlib
import importlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
WIRE = ROOT / "lab/vyos/pref64_wire"
REPORT = importlib.import_module("lab.vyos.pref64_wire.report")
BUNDLE = importlib.import_module("lab.vyos.pref64_wire.bundle")
ARCHIVE = BUNDLE.archive()
PROBE_SHA = hashlib.sha256(ARCHIVE).hexdigest()
MASKS = ",".join("0" for _ in range(8))
LIFETIMES = "65528,1200,65528,1800,65528,3600"
STARTED = f"start {PROBE_SHA}\nlogin\nshell\nverified\nstarted\n"
SUCCESS = STARTED + f"readback {MASKS}\nlifetimes {LIFETIMES}\npass\nexit 0\n"


def write_scratch(path: Path, progress: str) -> Path:
    path.mkdir()
    (path / "probe.py").write_bytes(ARCHIVE)
    (path / "progress").write_text(progress, encoding="ascii")
    return path


def test_lifetime_parser_enforces_canonical_six_value_wire_representation():
    assert REPORT.decode_lifetimes(LIFETIMES) == REPORT.EXPECTED_LIFETIMES
    assert REPORT.decode_lifetimes("0,8,16,24,32,65528") == (0, 8, 16, 24, 32, 65528)
    for invalid in (
        "65528,1200,65528,1800,65528",
        "65528,1200,65528,1800,65528,65536",
        "65528,1200,65528,1800,65528,7",
        "65528,1200,65528,1800,65528,03600",
        "65528,1200,65528,1800,65528,+3600",
        "65528,1200,65528,1800,65528,3600,8",
    ):
        with pytest.raises(ValueError):
            REPORT.decode_lifetimes(invalid)


def test_success_requires_exact_order_readback_lifetimes_and_clean_exit():
    decoded = REPORT.decode_progress(SUCCESS, PROBE_SHA, 0)
    assert decoded["status"] == "pass"
    assert decoded["readback"] == REPORT.decode_readback(MASKS)
    assert decoded["lifetimes"] == REPORT.EXPECTED_LIFETIMES
    for progress, code in (
        (SUCCESS.replace(LIFETIMES, "65528,1200,65528,1800,65528,3592"), 0),
        (SUCCESS.replace("readback ", "lifetimes " + LIFETIMES + "\nreadback ", 1), 0),
        (SUCCESS.replace("pass\nexit 0", "exit 0"), 0),
        (SUCCESS.replace("exit 0", "exit 1"), 0),
        (SUCCESS, 1),
        (SUCCESS.replace(PROBE_SHA, "f" * 64), 0),
    ):
        with pytest.raises(ValueError):
            REPORT.decode_progress(progress, PROBE_SHA, code)


def test_failure_retains_only_validated_partial_readback_and_lifetimes():
    before_readback = f"start {PROBE_SHA}\nlogin\nshell\nfail preflight\n"
    early = REPORT.decode_progress(before_readback, PROBE_SHA, 1)
    assert early["status"] == "fail"
    assert early["reason"] == "preflight"
    assert early["readback"] is None
    partial = STARTED + f"readback {MASKS}\nlifetimes {LIFETIMES}\nfail capture\n"
    later = REPORT.decode_progress(partial, PROBE_SHA, 1)
    assert later["status"] == "fail"
    assert later["reason"] == "capture"
    assert later["readback"] == REPORT.decode_readback(MASKS)
    assert later["lifetimes"] == REPORT.EXPECTED_LIFETIMES
    for invalid in (
        partial.replace("fail capture", "fail arbitrary"),
        partial.replace("lifetimes " + LIFETIMES, "lifetimes 65528,1200,65528,1800,65528,7"),
        partial.replace("readback " + MASKS, "readback 0,0"),
        partial.replace("fail capture", "pass"),
    ):
        with pytest.raises(ValueError):
            REPORT.decode_progress(invalid, PROBE_SHA, 1)


def test_build_report_binds_staged_zip_and_candidate_and_sets_scoped_claims(tmp_path):
    scratch = write_scratch(tmp_path / "scratch", SUCCESS)
    report = REPORT.build_report(scratch, 0)
    assert report["status"] == "pass"
    assert report["probe_sha256"] == PROBE_SHA
    assert report["lifetimes_seconds"] == dict(
        zip(REPORT.PREFIXES, REPORT.EXPECTED_LIFETIMES, strict=True)
    )
    assert report["ra_packet_observed"] is True
    assert report["pref64_commands_committed_and_read_back"] is True
    assert not any(
        key in report
        for key in (
            "end_client_behavior",
            "address_synthesis",
            "forwarding",
            "dns64",
            "nat64_translation",
        )
    )
    (scratch / "probe.py").write_bytes(b"not the deterministic archive")
    with pytest.raises(ValueError, match="archive identity"):
        REPORT.build_report(scratch, 0)


def test_report_cli_writes_only_exclusive_sanitized_artifacts(tmp_path):
    scratch = write_scratch(tmp_path / "scratch", SUCCESS)
    output = tmp_path / "capture"
    result = subprocess.run(
        [sys.executable, str(WIRE / "report.py"), str(scratch), str(output), "0"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert not result.stderr
    assert (output / "candidate.set").is_file()
    assert (output / "running-readback.set").read_text(encoding="ascii") == REPORT.decode_readback(
        MASKS
    )
    trial = json.loads((output / "trial.json").read_text(encoding="utf-8"))
    assert trial["status"] == "pass"
    assert trial["reason"] is None
    assert trial["lifetimes_seconds"] == dict(
        zip(REPORT.PREFIXES, REPORT.EXPECTED_LIFETIMES, strict=True)
    )
    second = subprocess.run(
        [sys.executable, str(WIRE / "report.py"), str(scratch), str(output), "0"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert second.returncode == 2


def test_failure_report_preserves_validated_packet_and_readback_progress(tmp_path):
    progress = STARTED + f"readback {MASKS}\nlifetimes {LIFETIMES}\nfail capture\n"
    scratch = write_scratch(tmp_path / "scratch", progress)
    report = REPORT.build_report(scratch, 1)
    assert report["status"] == "fail"
    assert report["reason"] == "capture"
    assert report["lifetimes_seconds"] == dict(
        zip(REPORT.PREFIXES, REPORT.EXPECTED_LIFETIMES, strict=True)
    )
    assert report["ra_packet_observed"] is True
    assert report["pref64_commands_committed_and_read_back"] is True
