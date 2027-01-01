"""Check the SONiC runner's transport and failure reports without a Docker daemon."""

import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CASE = "sonic-dialout-periodic"
FAKE = """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
folder = Path(os.environ['ROSETTA_CACHE_DIR'])
with (folder / 'calls').open('a') as calls:
    calls.write(json.dumps(sys.argv[1:]) + '\\n')
if sys.argv[1] == 'inspect':
    assert sys.argv[-1] == 'a' * 64
    print(os.environ['IDENTITY'])
elif sys.argv[1] == 'exec':
    assert sys.argv[2:6] == ['-i', 'a' * 64, 'bash', '-c']
    assert len(sys.argv) == 7
    data = json.load(sys.stdin)
    assert list(data) == ['TELEMETRY_CLIENT']
    assert data['TELEMETRY_CLIENT']['Global']['src_ip'] == '192.0.2.12'
    print(json.dumps(data))
    sys.exit(int(os.environ['RESULT']))
else:
    sys.exit(1)
"""


def apply(tmp_path, identity="lab-sonic|/opennv-rosetta-lab|trial|running", result=0):
    docker = tmp_path / "docker"
    docker.write_text(FAKE)
    docker.chmod(0o700)
    (tmp_path / "sonic-container.id").write_text("a" * 64 + "\n")
    env = {
        **os.environ,
        "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
        "ROSETTA_CACHE_DIR": str(tmp_path),
        "ROSETTA_BATCH_PROFILE": "",
        "IDENTITY": identity,
        "RESULT": str(result),
    }
    run = subprocess.run(
        ["bash", "lab/sonic/run.sh", "apply", CASE],
        env=env,
        cwd=ROOT,
        capture_output=True,
        timeout=15,
    )
    return run.returncode, [
        json.loads(line) for line in (tmp_path / "calls").read_text().splitlines()
    ]


def test_single_snapshot_and_one_session_per_case(tmp_path):
    code, calls = apply(tmp_path)
    assert code == 0
    assert [row[0] for row in calls] == ["inspect", "exec"]
    command = calls[1][-1]
    assert "192.0.2.12" not in command
    assert (
        command.index("FLUSHDB")
        < command.index("SET CONFIG_DB_INITIALIZED")
        < command.index("--write-to-db")
        < command.index("--print-data")
    )
    assert json.loads((tmp_path / f"{CASE}.readback.json").read_bytes()) == json.loads(
        (tmp_path / f"{CASE}.json").read_bytes()
    )
    assert json.loads((tmp_path / f"{CASE}.result.json").read_text())["status"] == "passed"


@pytest.mark.parametrize(
    "identity",
    [
        "other|/opennv-rosetta-lab|trial|running",
        "lab-sonic|/another-lab|trial|running",
        "lab-sonic|/opennv-rosetta-lab|trial|exited",
        "lab-sonic|/opennv-rosetta-lab|trial|paused",
    ],
)
def test_no_write_to_other_or_stopped_container(tmp_path, identity):
    code, calls = apply(tmp_path, identity)
    assert code != 0 and [call[0] for call in calls] == ["inspect"]


@pytest.mark.parametrize(
    ("code", "stage"),
    [
        (41, "fixture-stage-failed"),
        (42, "database-reset-failed"),
        (43, "database-init-marker-failed"),
        (44, "configgen-write-failed"),
        (45, "configgen-readback-failed"),
        (124, "guest-command-failed"),
    ],
)
def test_failed_session_never_credits_partial_output(tmp_path, code, stage):
    status, _ = apply(tmp_path, result=code)
    assert status != 0
    report = json.loads((tmp_path / f"{CASE}.result.json").read_text())
    assert report["status"] == "failed" and report["issues"] == [stage]
