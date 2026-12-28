"""No lab, namespace, interactive input or network is used here."""

import hashlib
import io
import json
import os
import shlex
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from lab.vyos.rip import bundle as untagged_bundle
from lab.vyos.rip import probe as untagged_probe
from lab.vyos.rip import report as untagged_report
from lab.vyos.rip_tagged import bundle, probe, report
from opennv_rosetta import check_device, parse

LAB = Path(__file__).resolve().parents[2] / "lab/vyos"
TAG = LAB / "rip_tagged"


def test_reproducible_guest_and_isolated_startup(tmp_path):
    packed = bundle.archive()
    assert packed == bundle.archive() and packed != untagged_bundle.archive()
    with zipfile.ZipFile(io.BytesIO(packed)) as archive:
        assert archive.namelist() == [name for name, _ in bundle.MEMBERS]
        assert all(archive.read(key) == path.read_bytes() for key, path in bundle.MEMBERS)
    path = tmp_path / "probe.py"
    subprocess.run([sys.executable, str(TAG / "bundle.py"), str(path)], check=True)
    assert path.read_bytes() == packed
    result = subprocess.run([sys.executable, "-I", str(path)], capture_output=True, timeout=8)
    assert result.returncode != 0 and result.stderr == b""
    assert result.stdout == b"\nROSETTA_STARTED\nROSETTA_RIP FAIL preflight\n"
    assert (LAB / "rip/candidate.set").read_text() == untagged_probe.CANDIDATE


def _evidence(tmp, *, status="pass"):
    packed = bundle.archive()
    path = tmp / "probe.py"
    path.write_bytes(packed)
    digest = hashlib.sha256(packed).hexdigest()
    masks = ",".join(["0"] * len(probe.EXPECTED))
    (tmp / "progress").write_text(
        f"start {digest}\nlogin\nshell\nverified\nstarted\nreadback {masks}\n{status}\n"
    )


def test_vlan_evidence_binds_distinct_guest_and_all_commands(tmp_path):
    config = (TAG / "candidate.set").read_text()
    assert config == probe.CANDIDATE
    assert probe.EXPECTED == [tuple(shlex.split(line)) for line in config.splitlines()]
    assert "vif 217 address" in config
    assert "interface eth0.217" in config
    assert "interface eth0 " not in config
    _evidence(tmp_path)
    result, running = report.evidence(tmp_path, 0)
    assert result["planned_vlan"] == 217 and result["physical_wire_capture"] is False
    assert result["observations"] == dict.fromkeys(untagged_report.CLAIMS, True)
    assert result["candidate_sha256"] == hashlib.sha256(config.encode()).hexdigest()
    assert parse("vyos", config) == parse("vyos", running)
    assert check_device("vyos", config, readback=running).passed_offline_checks
    with pytest.raises(ValueError):
        untagged_report.evidence(tmp_path, 0)
    (tmp_path / "probe.py").write_bytes(untagged_bundle.archive())
    with pytest.raises(ValueError):
        report.evidence(tmp_path, 0)


def test_failure_after_readback_never_credits_route_exchange(tmp_path):
    folder = tmp_path / "result"
    _evidence(tmp_path, status="fail import_timeout")
    cmd = [sys.executable, str(TAG / "report.py"), str(tmp_path), str(folder), "1"]
    result = subprocess.run(
        cmd, env={**os.environ, "PYTHONPATH": str(LAB.parents[1])}, capture_output=True, timeout=8
    )
    assert result.returncode == 1 and not result.stderr
    trial = json.loads((folder / "trial.json").read_text())
    assert trial["status"] == "fail" and trial["reason"] == "import_timeout"
    assert trial["observations"] == {} and trial["last_step"] == "readback"
    assert "vif 217 address" in (folder / "running-readback.set").read_text()
    assert (
        subprocess.run(
            cmd,
            env={**os.environ, "PYTHONPATH": str(LAB.parents[1])},
            capture_output=True,
            timeout=8,
        ).returncode
        == 2
    )


def test_signed_iso_vlan_trial_matches_its_exact_candidate_archive_and_observations():
    trial = LAB.parents[1] / "fixtures/captures/vyos/rip-tagged/trial-1"
    result = json.loads((trial / "trial.json").read_text())
    assert result["schema"] == "opennv-vyos-ripv2-vlan/v1"
    assert result["iso"] == {
        "name": untagged_report.ISO,
        "sha256": untagged_report.ISO_SHA,
        "signature_verified": True,
    }
    assert result["archive_sha256"] == hashlib.sha256(bundle.archive()).hexdigest()
    assert result["planned_vlan"] == 217 and result["physical_wire_capture"] is False
    assert (
        result["status"] == "pass"
        and result["reason"] is None
        and result["last_step"] == "complete"
    )
    assert result["observations"] == dict.fromkeys(untagged_report.CLAIMS, True)
    for field in ("authentication", "packet_forwarding", "independent_router_interoperability"):
        assert result[field + "_tested"] is False
    candidate = (trial / "candidate.set").read_text()
    running = (trial / "running-readback.set").read_text()
    assert candidate == probe.CANDIDATE == (TAG / "candidate.set").read_text()
    assert result["candidate_sha256"] == hashlib.sha256(candidate.encode("ascii")).hexdigest()
    assert result["readback_statements"] == len(running.splitlines()) == 25
    assert "eth0 vif 217 address" in running
    assert "rip distribute-list interface eth0.217 prefix-list in" in running
    assert "rip distribute-list interface eth0.217 prefix-list out" in running
    assert parse("vyos", running) == parse("vyos", candidate)
    assert check_device("vyos", candidate, readback=running).passed_offline_checks
