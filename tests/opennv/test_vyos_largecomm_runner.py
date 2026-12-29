"""Offline coverage for the fixed VyOS large-community policy phase."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]
FIXTURE = ROOT / "lab/vyos/largecomm"
SANITIZER = ROOT / "lab/vyos/sanitize-config-capture.py"


def test_largecomm_candidate_covers_independent_policy_operations():
    candidate = (FIXTURE / "candidate.set").read_text(encoding="ascii")
    assert len(require_valid(candidate).commands) == 16
    assert "rule 10 regex '4200000001:100:7'" in candidate
    assert "rule 10 regex '4200000001:100:[0-9]{1,2}'" in candidate
    assert "match large-community large-community-list LC-LAB-NUMERIC" in candidate
    assert "set large-community add '4200000001:100:7'" in candidate
    for value in ("4200000001:100:8", "4200000001:100:9"):
        assert f"set large-community replace '{value}'" in candidate
    assert "set large-community delete LC-LAB-RANGE" in candidate
    assert "set large-community none" in candidate


@pytest.mark.parametrize(
    "scenario",
    [
        "success",
        "missing",
        "duplicate",
        "extra",
        "changed",
        "stale",
        "version",
        "preexisting",
        "no-initial",
    ],
)
def test_largecomm_sanitizer_requires_complete_exact_readback(tmp_path, scenario):
    candidate = (FIXTURE / "candidate.set").read_text(encoding="ascii")
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    (scratch / "largecomm.set").write_text(candidate, encoding="ascii")
    statements = candidate.splitlines()
    if scenario == "missing":
        statements.pop()
    elif scenario == "duplicate":
        statements.append(statements[-1])
    elif scenario == "extra":
        statements.append("set policy route-map OUTSIDE rule 10 action permit")
    elif scenario == "changed":
        statements[-1] = statements[-1].replace("none", "add '4200000001:100:10'")
    raw = [
        "Version: VyOS 2026.12.24-0014-rolling" if scenario != "version" else "Version: VyOS 1.4.3",
        "ROSETTA_LARGECOMM_INITIAL_START",
        "show configuration commands",
        "ROSETTA_LARGECOMM_INITIAL_END",
        "ROSETTA_LARGECOMM_READBACK_START",
        "show configuration commands",
        *statements,
        "ROSETTA_LARGECOMM_READBACK_END",
        "",
    ]
    if scenario == "stale":
        raw[4] = ""
    if scenario == "preexisting":
        raw.insert(3, "set policy route-map UNRELATED rule 10 action deny")
    if scenario == "no-initial":
        del raw[1:4]
    (scratch / "largecomm.raw.txt").write_text("\n".join(raw), encoding="ascii")
    result = subprocess.run(
        [sys.executable, str(SANITIZER), str(scratch), str(capture), "largecomm"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    if scenario != "success":
        assert result.returncode != 0
        assert not (capture / "provenance.json").exists()
        assert not (capture / "running-readback.set").exists()
        return
    assert result.returncode == 0, result.stderr
    assert (capture / "candidate.set").read_text(encoding="ascii") == candidate
    assert (capture / "running-readback.set").read_text(encoding="ascii") == candidate
    provenance = json.loads((capture / "provenance.json").read_text(encoding="ascii"))
    assert provenance["phase"] == "largecomm"
    assert provenance["readback_statement_count"] == 16
    assert not (scratch / "largecomm.raw.txt").exists()


def test_largecomm_mode_is_wired_to_isolated_config_runner():
    run = (ROOT / "lab/vyos/run.sh").read_text(encoding="utf-8")
    container = (ROOT / "lab/vyos/run-container.sh").read_text(encoding="utf-8")
    runner = (ROOT / "lab/vyos/run-container.py").read_text(encoding="utf-8")
    guest = (ROOT / "lab/vyos/run-vyos-config.exp").read_text(encoding="utf-8")
    sanitizer = (ROOT / "lab/vyos/sanitize-config-capture.py").read_text(encoding="utf-8")
    assert "lab/vyos/largecomm/candidate.set" in run
    assert "vyos-largecomm" in run
    assert "aflimits|largecomm|webproxy" in container
    assert '"largecomm"' in runner
    assert '"largecomm/candidate.set"' in runner
    assert "aflimits largecomm access" in guest
    assert '"largecomm": {' in sanitizer
