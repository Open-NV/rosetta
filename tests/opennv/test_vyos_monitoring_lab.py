from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab/vyos"
CANDIDATE = ROOT / "fixtures/captures/vyos/monitoring/candidate.set"
VALIDATE = LAB / "monitoring/validate.py"
SANITIZE = LAB / "sanitize-config-capture.py"


def _candidate() -> list[str]:
    return CANDIDATE.read_text(encoding="ascii").splitlines()


def _raw(final: list[str], initial: list[str] | None = None) -> str:
    return "\n".join(
        [
            "Version: VyOS 2026.12.24-0014-rolling",
            "ROSETTA_MONITORING_INITIAL_START",
            "show configuration commands",
            *(initial or ["set system host-name vyos"]),
            "ROSETTA_MONITORING_INITIAL_END",
            "ROSETTA_MONITORING_READBACK_START",
            "show configuration commands",
            *final,
            "set system host-name vyos",
            "ROSETTA_MONITORING_READBACK_END",
            "",
        ]
    )


def _sanitize(tmp_path: Path, final: list[str] | None = None, initial=None):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir(parents=True)
    (scratch / "monitoring.set").write_bytes(CANDIDATE.read_bytes())
    (scratch / "monitoring.raw.txt").write_text(
        _raw(_candidate() if final is None else final, initial)
    )
    result = subprocess.run(
        [sys.executable, str(SANITIZE), str(scratch), str(capture), "monitoring"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    return result, scratch, capture


def test_monitoring_candidate_is_sealed_and_path_valid():
    result = subprocess.run(
        [sys.executable, str(VALIDATE), str(CANDIDATE)], capture_output=True, text=True, timeout=5
    )
    assert result.returncode == 0, result.stderr
    assert len(_candidate()) == 3


def test_readback_normalizes_quotes_and_discards_unrelated_configuration(tmp_path: Path):
    candidate = _candidate()
    quoted = [candidate[0].replace("127.0.0.1", "'127.0.0.1'"), candidate[1], candidate[2]]
    result, scratch, capture = _sanitize(tmp_path, quoted)
    assert result.returncode == 0, result.stderr
    assert not (scratch / "monitoring.raw.txt").exists()
    assert (capture / "running-readback.set").read_text().splitlines() == quoted
    provenance = json.loads((capture / "provenance.json").read_text())
    assert provenance["readback_statement_count"] == 3
    assert (
        provenance["readback_scope"]
        == "exact three monitoring configuration statements; unrelated configuration discarded"
    )
    assert provenance["node_exporter_listener_behavior_asserted"] is False


def test_launcher_dispatch_is_offline_config_readback_only():
    run = (LAB / "run.sh").read_text()
    container = (LAB / "run-container.sh").read_text()
    wrapper = (LAB / "run-vyos-config.exp").read_text()
    sanitizer = SANITIZE.read_text()
    assert "monitoring)" in run
    assert "|monitoring|conntrack)" in container
    assert "bgppolicy monitoring" in wrapper
    assert '"monitoring": {' in sanitizer
    assert "show configuration commands" in wrapper


def test_scoped_readback_rejects_missing_duplicate_or_extra_monitoring_statement(tmp_path: Path):
    candidate = _candidate()
    cases = (
        candidate[:-1],
        candidate + [candidate[-1]],
        candidate + ["set service monitoring network-event event bgp"],
    )
    for index, final in enumerate(cases):
        result, _, capture = _sanitize(tmp_path / f"case-{index}", final)
        assert result.returncode != 0
        assert not capture.exists()


def test_initial_monitoring_overlap_is_rejected(tmp_path: Path):
    result, _, capture = _sanitize(tmp_path, initial=[_candidate()[0]])
    assert result.returncode != 0
    assert not capture.exists()


def test_guest_monitoring_evidence_matches_sealed_candidate():
    from hashlib import sha256

    from opennv_rosetta import parse, translate

    base = CANDIDATE.parent
    record = json.loads((base / "trial-1.json").read_text())
    provenance = json.loads((base / "provenance.json").read_text())
    assert set(record["output_sha256"]) == {"provenance.json", "running-readback.set"}
    for name, digest in record["output_sha256"].items():
        assert sha256((base / name).read_bytes()).hexdigest() == digest
    assert record["capture_time_utc"] == provenance["capture_time_utc"]
    assert (
        record["input_sha256"][CANDIDATE.relative_to(ROOT).as_posix()]
        == sha256(CANDIDATE.read_bytes()).hexdigest()
    )
    assert provenance["minisign_verified"] and provenance["commit_readback_confirmed"]
    assert (
        provenance["iso_sha256"]
        == "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
    )
    assert provenance["guest_version"] == "VyOS 2026.12.24-0014-rolling"
    assert provenance["readback_statement_count"] == 3
    assert provenance["container_limits"] == {"cpus": 1, "memory_gib": 3, "network": "none"}
    for key in (
        "node_exporter_listener_behavior_asserted",
        "network_event_delivery_asserted",
        "external_collector_contacted",
    ):
        assert provenance[key] is False
    model = parse("vyos", (base / "running-readback.set").read_text())
    assert model == parse("vyos", CANDIDATE.read_text()) == parse("vyos", translate("vyos", model))
    monitor = model["opennv-rosetta:device"]["vyos-monitoring"]
    assert monitor["node-exporter"] == {"listen-address": ["127.0.0.1"], "port": 9102}
    assert monitor["network-event"] == ["link"]
