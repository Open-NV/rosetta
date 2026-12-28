from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab/vyos"
CANDIDATE = LAB / "ntpptp/candidate.set"
VALIDATE = LAB / "ntpptp/validate.py"
SANITIZE = LAB / "sanitize-config-capture.py"


def _candidate() -> list[str]:
    return CANDIDATE.read_text(encoding="ascii").splitlines()


def _raw(final: list[str], initial: list[str] | None = None) -> str:
    return "\n".join(
        [
            "Version: VyOS 2026.12.24-0014-rolling",
            "ROSETTA_NTPPTP_INITIAL_START",
            "show configuration commands",
            *(initial or ["set system host-name vyos"]),
            "ROSETTA_NTPPTP_INITIAL_END",
            "ROSETTA_NTPPTP_READBACK_START",
            "show configuration commands",
            *final,
            "set system host-name vyos",
            "ROSETTA_NTPPTP_READBACK_END",
            "",
        ]
    )


def _sanitize(tmp_path: Path, final: list[str] | None = None, initial=None):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir(parents=True)
    (scratch / "ntpptp.set").write_bytes(CANDIDATE.read_bytes())
    (scratch / "ntpptp.raw.txt").write_text(_raw(_candidate() if final is None else final, initial))
    result = subprocess.run(
        [sys.executable, str(SANITIZE), str(scratch), str(capture), "ntpptp"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    return result, scratch, capture


def test_transport_readback_keeps_only_the_plan(tmp_path):
    old = "set service ntp server unrelated.example.net"
    result, scratch, capture = _sanitize(tmp_path, [old, *reversed(_candidate())], initial=[old])
    assert result.returncode == 0
    assert not (scratch / "ntpptp.raw.txt").exists()
    assert (capture / "running-readback.set").read_bytes() == CANDIDATE.read_bytes()
    data = json.loads((capture / "provenance.json").read_text())
    assert data["readback_statement_count"] == 4
    assert not any(
        data[key]
        for key in (
            "native_ptp_asserted",
            "clock_synchronization_asserted",
            "timestamp_accuracy_asserted",
            "peer_reachability_asserted",
            "packet_encapsulation_asserted",
        )
    )
    for f in capture.iterdir():
        assert "unrelated.example.net" not in f.read_text()


def test_transport_requires_unambiguous_complete_delta(tmp_path):
    plan = _candidate()
    old = "set service ntp server unrelated.example.net"
    for i, (before, after) in enumerate(
        [
            (plan[:1], plan),
            (["set service ntp server 192.0.2.123"], plan),
            ([old], plan),
            ([old, old], plan + [old]),
            ([old + " ptp"], plan + [old + " ptp"]),
            ([], plan + [old]),
            ([], plan[:-1]),
            ([], plan + plan[:1]),
        ]
    ):
        result, _, capture = _sanitize(tmp_path / str(i), after, before)
        assert result.returncode != 0 and not capture.exists()


def test_preflight_is_sealed(tmp_path):
    cmd = [sys.executable, str(VALIDATE)]
    assert subprocess.run(cmd + [str(CANDIDATE)], timeout=15).returncode == 0
    other = tmp_path / "test.set"
    other.write_text(CANDIDATE.read_text().replace("prefer", "noselect"))
    assert subprocess.run(cmd + [str(other)], timeout=15).returncode != 0


def test_signed_configuration_and_scoped_readback():
    from hashlib import sha256

    from opennv_rosetta import parse, translate

    archive = ROOT / "fixtures/captures/vyos/ntpptp"
    proof = json.loads((archive / "provenance.json").read_text())
    trial = json.loads((archive / "trial-1.json").read_text())
    assert proof["capture_time_utc"] == trial["capture_time_utc"]
    assert proof["guest_version"] == "VyOS 2026.12.24-0014-rolling"
    assert proof["minisign_verified"] and proof["commit_readback_confirmed"]
    assert (
        proof["raw_transcript_removed_after_sanitization"]
        and proof["readback_statement_count"] == 4
    )
    assert proof["container_limits"] == {"memory_gib": 3, "cpus": 1, "network": "none"}
    assert len(trial["input_sha256"]) == 8
    assert (
        sha256(CANDIDATE.read_bytes()).hexdigest()
        == trial["input_sha256"]["lab/vyos/ntpptp/candidate.set"]
    )
    assert set(trial["output_sha256"]) == {"provenance.json", "running-readback.set"}
    for name, digest in trial["output_sha256"].items():
        assert sha256((archive / name).read_bytes()).hexdigest() == digest
    actual = parse("vyos", (archive / "running-readback.set").read_text())
    assert (
        actual == parse("vyos", CANDIDATE.read_text()) == parse("vyos", translate("vyos", actual))
    )
    assert not any(
        proof[k]
        for k in (
            "native_ptp_asserted",
            "clock_synchronization_asserted",
            "timestamp_accuracy_asserted",
            "peer_reachability_asserted",
            "packet_encapsulation_asserted",
        )
    )
