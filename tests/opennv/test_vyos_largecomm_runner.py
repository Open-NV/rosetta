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
    assert "rule 10 regex '4200000001:100:[0-9]+'" in candidate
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
    phases = [
        line.split(")", 1)[0].strip().split("|")
        for line in container.splitlines()
        if "|largecomm|" in line
    ]
    assert len(phases) == 1 and {"aflimits", "largecomm", "webproxy", "staticpaths"} <= set(
        phases[0]
    )
    assert '"largecomm"' in runner
    assert '"largecomm/candidate.set"' in runner
    registrations = [
        line.split(" in {", 1)[1].split("}", 1)[0].split()
        for line in guest.splitlines()
        if "$phase in {" in line
    ]
    assert (
        sum({"bgpedge", "aflimits", "largecomm", "access"} <= set(row) for row in registrations)
        == 2
    )
    assert '"largecomm": {' in sanitizer


def test_rejected_candidate_is_preserved_and_now_fails_preflight():
    import hashlib

    from opennv_rosetta import ConfigError, parse

    failed = ROOT / "fixtures/captures/vyos/largecomm/trial-1"
    attempt = json.loads((failed / "attempt.json").read_bytes())
    original = (failed / "candidate.set").read_bytes()
    assert hashlib.sha256(original).hexdigest() == attempt["candidate_sha256"]
    assert attempt["runner_revision"] == "53369a1973562448af6ed4234347535842c9d7da"
    assert attempt["status"] == "value-validation-failed"
    assert attempt["diagnostic"] == "malformed-large-community-list"
    assert attempt["exit_code"] == 1 and attempt["failed_statement"] == 6
    assert attempt["commit_confirmed"] is attempt["readback_confirmed"] is False
    assert attempt["candidate_statement_count"] == len(original.splitlines()) == 16
    assert not (failed / "running-readback.set").exists()
    # Immutable digests from this trial revision, also checked by tools/runner_history.py.
    archived = {
        "lab/vyos/sanitize-config-capture.py": "ce436358834ddb8f0129abea69ff267e304472c818ecdd19c2283e238a3d1218",
        "lab/vyos/run.sh": "c1eb6b92fc69251c6d0c770505046c4e4bc9690fb5f0508b184af4e553d7ee01",
        "lab/vyos/run-container.sh": "3616c700b3f48bf1713b1ec7d04828d032a06ac0a8327bbf3d4e1844cb988c9d",
        "lab/vyos/run-container.py": "ed46703ccc711a1960a19f86ecfca141f044c2b870e85e6d4f20cfb4ed668fdf",
        "lab/vyos/largecomm/candidate.set": attempt["candidate_sha256"],
        "lab/vyos/run-vyos-config.exp": "afb151fd6b4a096e87254813463223ebaa9d6a5d7e29dae795ce3691a2782f24",
    }
    assert len(attempt["runner_sha256"]) == 8
    for path, digest in attempt["runner_sha256"].items():
        assert digest == archived.get(path, hashlib.sha256((ROOT / path).read_bytes()).hexdigest())
    old = "4200000001:100:[0-9]{1,2}"
    assert old in original.decode().splitlines()[5]
    assert (
        original.decode().replace(old, "4200000001:100:[0-9]+")
        == (FIXTURE / "candidate.set").read_text()
    )
    for invalid in (old, "^4200000001:.*$"):
        with pytest.raises(ConfigError, match="two separators"):
            parse("vyos", original.decode().replace(old, invalid))


@pytest.mark.parametrize("retry", [False, True])
def test_largecomm_preflight_stops_failed_candidate_before_boot(retry):
    import os

    directory = FIXTURE if retry else ROOT / "fixtures/captures/vyos/largecomm/trial-1"
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "lab/vyos/validate-extra.py"),
            str(directory / "candidate.set"),
        ],
        cwd=ROOT,
        env={**os.environ, "PYTHONPATH": str(ROOT)},
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == (0 if retry else 1)
    if retry:
        assert "16 path checks and typed round-trip" in result.stdout
    else:
        assert "failed path/profile preflight" in result.stderr
    assert "LC-LAB" not in result.stdout + result.stderr
