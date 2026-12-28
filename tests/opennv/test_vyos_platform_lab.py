"""Synthetic checks for the sealed VyOS platform lab transformations."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab/vyos"
VALIDATE = LAB / "validate-platform.py"
SANITIZE = LAB / "sanitize-config-capture.py"
PHASES = ("updates", "reststrict", "containerlog", "restauth", "containeridle", "containerbridge")
QUERIES = {
    "restauth": "show configuration commands | match 'api rest'",
    "containerbridge": "show configuration commands | match 'log-driver'",
    "containeridle": "show configuration commands | match 'log-driver'",
}


def _candidate(phase: str) -> list[str]:
    return (LAB / phase / "candidate.set").read_text(encoding="ascii").splitlines()


def _raw(phase: str, readback: list[str], initial: list[str]) -> str:
    marker = phase.upper()
    return "\n".join(
        [
            "Version: VyOS 2026.12.24-0014-rolling",
            f"ROSETTA_{marker}_INITIAL_START",
            "show configuration commands",
            *initial,
            f"ROSETTA_{marker}_INITIAL_END",
            f"ROSETTA_{marker}_READBACK_START",
            QUERIES.get(phase, "show configuration commands"),
            *readback,
            f"ROSETTA_{marker}_READBACK_END",
            "",
        ]
    )


def _sanitize(
    tmp_path: Path,
    phase: str,
    readback: list[str] | None = None,
    initial: list[str] | None = None,
):
    scratch, output = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir(parents=True)
    plan = LAB / phase / "candidate.set"
    (scratch / f"{phase}.set").write_bytes(plan.read_bytes())
    candidate = _candidate(phase)
    (scratch / f"{phase}.raw.txt").write_text(
        _raw(
            phase,
            candidate if readback is None else readback,
            ["set system host-name PRIVATE-HOST"] if initial is None else initial,
        )
    )
    result = subprocess.run(
        [sys.executable, str(SANITIZE), str(scratch), str(output), phase],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    return result, scratch, output


@pytest.mark.parametrize("phase", PHASES)
def test_each_platform_candidate_is_sealed_and_preflights(phase: str, tmp_path: Path):
    candidate = LAB / phase / "candidate.set"
    cmd = [sys.executable, str(VALIDATE), phase]
    assert subprocess.run([*cmd, str(candidate)], timeout=10).returncode == 0
    changed = tmp_path / f"{phase}-changed.set"
    changed.write_bytes(candidate.read_bytes() + b"set system host-name changed\n")
    assert subprocess.run([*cmd, str(changed)], timeout=10).returncode != 0


@pytest.mark.parametrize("phase", PHASES)
def test_platform_readback_exports_only_the_plan_and_keeps_safe_initial_config(
    phase: str, tmp_path: Path
):
    unrelated = "set system host-name PRIVATE-HOST"
    result, scratch, output = _sanitize(tmp_path, phase, initial=[unrelated])
    assert result.returncode == 0, result.stderr
    assert not (scratch / f"{phase}.raw.txt").exists()
    assert (output / "running-readback.set").read_bytes() == (
        LAB / phase / "candidate.set"
    ).read_bytes()
    assert unrelated not in (output / "running-readback.set").read_text()


@pytest.mark.parametrize("phase", PHASES)
@pytest.mark.parametrize("mutation", ["missing", "duplicate", "unexpected"])
def test_platform_readback_rejects_incomplete_or_unexpected_scoped_changes(
    phase: str, mutation: str, tmp_path: Path
):
    plan = _candidate(phase)
    if mutation == "missing":
        readback = plan[:-1]
    elif mutation == "duplicate":
        readback = [*plan, plan[0]]
    elif phase == "updates":
        readback = [*plan, "set system update-check auto-check-extra"]
    elif phase in {"reststrict", "restauth"}:
        readback = [*plan, "set service https api rest debug"]
    else:
        readback = [*plan, "set container name other log-driver journald"]
    result, _, output = _sanitize(tmp_path, phase, readback=readback)
    assert result.returncode != 0
    assert not output.exists()


@pytest.mark.parametrize(
    ("phase", "conflict"),
    [
        ("updates", "set system update-check auto-check"),
        ("reststrict", "set service https api rest strict"),
        ("containerlog", "set container name unrelated log-driver journald"),
        ("containerbridge", "set container name other disable"),
        ("containeridle", "set container name other disable"),
        ("restauth", "set service https api rest"),
    ],
)
def test_initial_config_may_not_overlap_the_platform_trial(
    phase: str, conflict: str, tmp_path: Path
):
    result, _, output = _sanitize(tmp_path, phase, initial=[conflict])
    assert result.returncode != 0
    assert not output.exists()


@pytest.mark.parametrize("phase", PHASES)
def test_unrelated_initial_config_is_not_exported(phase: str, tmp_path: Path):
    initial = [
        "set system host-name PRIVATE-HOST",
        "set interfaces ethernet eth0 description PRIVATE-DESCRIPTION",
    ]
    result, _, output = _sanitize(tmp_path, phase, initial=initial)
    assert result.returncode == 0, result.stderr
    exported = (output / "running-readback.set").read_text()
    assert "PRIVATE-HOST" not in exported
    assert "PRIVATE-DESCRIPTION" not in exported


@pytest.mark.parametrize("phase", ["restauth", "containeridle", "containerbridge"])
def test_preconditioned_trial_requires_its_filtered_query(phase, tmp_path, monkeypatch):
    monkeypatch.delitem(QUERIES, phase)
    result, _, output = _sanitize(tmp_path, phase)
    assert result.returncode != 0
    assert not (output / "running-readback.set").exists()


def test_rest_auth_setup_and_commit_are_outside_the_recorded_window():
    source = (LAB / "run-vyos-config.exp").read_text()
    section = source.split("close $source_file", 1)[1].split('issue "run show version"', 1)[0]
    assert (
        section.index("log_file\n")
        < section.index("set temporary")
        < section.index("api keys id")
        < section.index("unset temporary")
        < section.index('issue "commit"')
        < section.index("log_file -a")
    )
    assert "log_user 0" in source
    assert "od -An -N24 -tx1 /dev/urandom" in section
    assert QUERIES["restauth"] in source
    assert source.count("api keys id") == 1


@pytest.mark.parametrize("phase", PHASES)
def test_archived_platform_result_is_bound_to_literal_candidate(phase):
    archive = ROOT / "fixtures/captures/vyos" / phase
    trial = json.loads((archive / "trial-1.json").read_text())
    plan = LAB / phase / "candidate.set"
    assert (
        trial["input_sha256"][str(plan.relative_to(ROOT))]
        == hashlib.sha256(plan.read_bytes()).hexdigest()
    )
    if phase in {"containerlog", "containeridle", "reststrict"}:
        assert trial["outcome"] == "commit-rejected"
        assert trial["commit_readback_confirmed"] is False
        assert trial["exit_code"] == 1
        assert len(trial["transcript_sha256"]) == 64
        assert {f.name for f in archive.iterdir()} == {"trial-1.json"}
        return
    provenance = json.loads((archive / "provenance.json").read_text())
    assert provenance["phase"] == phase
    assert provenance["commit_readback_confirmed"] and provenance["minisign_verified"]
    assert provenance["container_limits"] == {"memory_gib": 3, "cpus": 1, "network": "none"}
    assert (
        provenance["iso_sha256"]
        == "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
    )
    for key in [
        "update_retrieval_tested",
        "api_request_tested",
        "workload_execution_tested",
        "startup_persistence_tested",
    ]:
        assert provenance[key] is False
    assert provenance["readback_command"] == QUERIES.get(phase, "show configuration commands")
    assert bool(provenance["prerequisites"]) == (phase in QUERIES)
    assert trial["output_sha256"] == {
        name: hashlib.sha256((archive / name).read_bytes()).hexdigest()
        for name in ["running-readback.set", "provenance.json"]
    }
    from opennv_rosetta import parse

    assert parse("vyos", plan.read_text()) == parse(
        "vyos", (archive / "running-readback.set").read_text()
    )
