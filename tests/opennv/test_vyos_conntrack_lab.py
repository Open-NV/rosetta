from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab/vyos"
CANDIDATE = ROOT / "fixtures/captures/vyos/conntrack/candidate.set"
VALIDATE = LAB / "conntrack/validate.py"
SANITIZE = LAB / "sanitize-config-capture.py"


def _candidate() -> list[str]:
    return CANDIDATE.read_text(encoding="ascii").splitlines()


def _raw(final: list[str], initial: list[str] | None = None) -> str:
    return "\n".join(
        [
            "Version: VyOS 2026.12.24-0014-rolling",
            "ROSETTA_CONNTRACK_INITIAL_START",
            "show configuration commands",
            *(initial or ["set system host-name vyos"]),
            "ROSETTA_CONNTRACK_INITIAL_END",
            "ROSETTA_CONNTRACK_READBACK_START",
            "show configuration commands",
            *final,
            "set system host-name vyos",
            "ROSETTA_CONNTRACK_READBACK_END",
            "",
        ]
    )


def _sanitize(tmp_path: Path, final: list[str] | None = None, initial=None):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir(parents=True)
    (scratch / "conntrack.set").write_bytes(CANDIDATE.read_bytes())
    (scratch / "conntrack.raw.txt").write_text(
        _raw(_candidate() if final is None else final, initial), encoding="utf-8"
    )
    result = subprocess.run(
        [sys.executable, str(SANITIZE), str(scratch), str(capture), "conntrack"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    return result, scratch, capture


def test_candidate_is_sealed_valid_and_typed_round_trips():
    result = subprocess.run(
        [sys.executable, str(VALIDATE), str(CANDIDATE)],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert len(_candidate()) == 3


def test_readback_quote_normalization_and_scoped_export(tmp_path: Path):
    quoted = [
        line.replace(" 196608", " '196608'")
        .replace(" 49152", " '49152'")
        .replace(" 3072", " '3072'")
        for line in _candidate()
    ]
    result, scratch, capture = _sanitize(tmp_path, quoted)
    assert result.returncode == 0, result.stderr
    assert not (scratch / "conntrack.raw.txt").exists()
    assert (capture / "running-readback.set").read_text().splitlines() == quoted
    provenance = json.loads((capture / "provenance.json").read_text())
    assert provenance["readback_statement_count"] == 3
    assert (
        provenance["readback_scope"]
        == "exact three system conntrack sizing statements; unrelated configuration discarded"
    )
    assert provenance["connection_tracking_behavior_asserted"] is False


def test_initial_conntrack_configuration_is_rejected(tmp_path: Path):
    result, _, capture = _sanitize(
        tmp_path, initial=["set system conntrack expect-table-size 2048"]
    )
    assert result.returncode != 0
    assert not capture.exists()


def test_extra_scoped_final_command_is_rejected(tmp_path: Path):
    result, _, capture = _sanitize(
        tmp_path, final=_candidate() + ["set system conntrack modules ftp"]
    )
    assert result.returncode != 0
    assert not capture.exists()


def test_missing_or_duplicate_sizing_command_is_rejected(tmp_path: Path):
    for index, final in enumerate((_candidate()[:-1], _candidate() + [_candidate()[0]])):
        result, _, capture = _sanitize(tmp_path / f"case-{index}", final)
        assert result.returncode != 0
        assert not capture.exists()


def test_launcher_and_wrapper_dispatch_only_config_readback():
    run = (LAB / "run.sh").read_text()
    container = (LAB / "run-container.sh").read_text()
    runner = (LAB / "run-container.py").read_text()
    wrapper = (LAB / "run-vyos-config.exp").read_text()
    sanitizer = SANITIZE.read_text()
    assert "conntrack)" in run
    assert "|monitoring|conntrack)" in container
    assert '"conntrack",' in runner
    assert "bgppolicy monitoring conntrack" in wrapper
    assert '"conntrack": {' in sanitizer
    assert "ROSETTA_[string toupper $phase]_INITIAL_START" in wrapper
    assert "show configuration commands" in wrapper


def test_fresh_conntrack_readback_matches_the_verified_sizing_fixture():
    from hashlib import sha256

    from opennv_rosetta import parse, translate

    base = CANDIDATE.parent
    provenance = json.loads((base / "provenance.json").read_text())
    trial = json.loads((base / "trial-1.json").read_text())
    assert provenance["capture_time_utc"] == trial["capture_time_utc"]
    assert provenance["phase"] == "conntrack"
    assert provenance["minisign_verified"] and provenance["commit_readback_confirmed"]
    assert provenance["readback_statement_count"] == 3
    assert provenance["container_limits"] == {"memory_gib": 3, "cpus": 1, "network": "none"}
    assert (
        provenance["iso_sha256"]
        == "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
    )
    for key in (
        "test_traffic_generated",
        "connection_tracking_behavior_asserted",
        "forwarding_or_capacity_asserted",
    ):
        assert provenance[key] is False
    assert set(trial["output_sha256"]) == {"provenance.json", "running-readback.set"}
    for name, dig in trial["output_sha256"].items():
        assert sha256((base / name).read_bytes()).hexdigest() == dig
    assert (
        sha256(CANDIDATE.read_bytes()).hexdigest()
        == trial["input_sha256"][CANDIDATE.relative_to(ROOT).as_posix()]
    )
    examples = json.loads((ROOT / "fixtures/research/vyos.json").read_text())
    expected = next(c["native"] for c in examples if c["id"] == "vyos-conntrack-sizing-limits")
    assert expected == CANDIDATE.read_text().strip()
    readback = parse("vyos", (base / "running-readback.set").read_text())
    assert parse("vyos", expected) == readback == parse("vyos", translate("vyos", readback))
    assert readback["opennv-rosetta:device"]["resource-controls"] == {
        "profile": "vyos",
        "table-size": 196608,
        "hash-size": 49152,
        "expect-table-size": 3072,
    }
