"""Fixed-plan and allowlist checks for the isolated VyOS metric campaign."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab/vyos/metric"
PLAN = LAB / "candidate.set"
EXPECTED = tuple(PLAN.read_text(encoding="ascii").splitlines())


def test_fixed_metric_plan_passes_pinned_path_preflight():
    result = subprocess.run(
        [sys.executable, str(LAB / "validate.py"), str(PLAN)],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert "16 statements" in result.stdout


@pytest.mark.parametrize(
    "mutation",
    [
        lambda lines: lines[:-1],
        lambda lines: lines + [lines[0]],
        lambda lines: [*lines[:1], lines[1].replace("permit", "deny"), *lines[2:]],
        lambda lines: [*lines[:4], lines[4].replace("4294967295", "4294967296"), *lines[5:]],
        lambda lines: [
            *lines[:1],
            lines[1].replace("LAB-METRIC-ABS-0", "ATTACHED-MAP"),
            *lines[2:],
        ],
        lambda lines: [*lines, "set protocols bgp 65000"],
    ],
)
def test_preflight_rejects_candidate_drift(tmp_path, mutation):
    changed = tmp_path / "changed.set"
    changed.write_text("\n".join(mutation(list(EXPECTED))) + "\n", encoding="ascii")
    result = subprocess.run(
        [sys.executable, str(LAB / "validate.py"), str(changed)],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode != 0
    assert "metric candidate failed" in result.stderr


def _write_scratch(tmp_path, observed, *, precreate_output=False, outcome_override=None):
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    (scratch / "metric.set").write_bytes(PLAN.read_bytes())
    observed_set = set(observed)
    markers = []
    for index in range(8):
        metric, action = EXPECTED[index * 2 : index * 2 + 2]
        name = metric.split()[3]
        status = "ACCEPTED" if metric in observed_set or action in observed_set else "REJECTED"
        if outcome_override and index in outcome_override:
            status = outcome_override[index]
        markers.append(f"ROSETTA_METRIC_VARIANT_{status}:{index + 1}:{name}")
    rendered = [
        " ".join("'" + token.replace("'", "'\\''") + "'" for token in line.split())
        for line in observed
    ]
    (scratch / "metric.raw.txt").write_text(
        "console text PRIVATE-HOST\r\n"
        "ROSETTA_METRIC_INITIAL_START\r\nshow configuration commands\r\nROSETTA_METRIC_INITIAL_END\r\n"
        + "\r\n".join(markers)
        + "\r\nROSETTA_METRIC_READBACK_START\r\n"
        + "show configuration commands\r\n\x1b[32m"
        + "\r\n".join(rendered)
        + "\x1b[0m\r\nROSETTA_METRIC_READBACK_END\r\n"
    )
    if precreate_output:
        (tmp_path / "capture").mkdir()
    return scratch


def test_readback_exports_only_complete_allowlisted_variants(tmp_path):
    observed = list(reversed(EXPECTED[2:6]))
    scratch = _write_scratch(tmp_path, observed, precreate_output=True)
    output = tmp_path / "capture"
    result = subprocess.run(
        [sys.executable, str(LAB / "sanitize.py"), str(scratch), str(output)],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert (output / "running-readback.set").read_text() == "\n".join(observed) + "\n"
    evidence = json.loads((output / "provenance.json").read_text())
    assert evidence["readback_statement_count"] == 4
    assert evidence["accepted_variant_count"] == 2
    assert evidence["rejected_variant_count"] == 6
    assert evidence["metric_behavior_asserted"] is False
    assert not (scratch / "metric.raw.txt").exists()
    assert all("PRIVATE-HOST" not in path.read_text() for path in output.iterdir())


@pytest.mark.parametrize(
    "observed",
    [
        [EXPECTED[0]],
        [EXPECTED[0], EXPECTED[1], EXPECTED[0]],
        [EXPECTED[0], EXPECTED[1], EXPECTED[0].replace("metric 0", "metric 10")],
        [EXPECTED[0], EXPECTED[1], "set policy route-map LAB-METRIC-OTHER rule 10 action permit"],
    ],
)
def test_readback_refuses_partial_duplicate_changed_or_unordered_rows(tmp_path, observed):
    scratch = _write_scratch(tmp_path, observed)
    output = tmp_path / "capture"
    result = subprocess.run(
        [sys.executable, str(LAB / "sanitize.py"), str(scratch), str(output)],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode != 0
    assert not output.exists()


def test_readback_rejects_nonempty_capture_directory(tmp_path):
    scratch = _write_scratch(tmp_path, list(EXPECTED[:2]))
    output = tmp_path / "capture"
    output.mkdir()
    sentinel = output / "keep.txt"
    sentinel.write_text("existing capture data")
    result = subprocess.run(
        [sys.executable, str(LAB / "sanitize.py"), str(scratch), str(output)],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode != 0
    assert sentinel.read_text() == "existing capture data"


def test_readback_rejects_outcome_marker_mismatch(tmp_path):
    scratch = _write_scratch(
        tmp_path,
        list(EXPECTED[:2]),
        outcome_override={0: "REJECTED"},
    )
    output = tmp_path / "capture"
    result = subprocess.run(
        [sys.executable, str(LAB / "sanitize.py"), str(scratch), str(output)],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode != 0
    assert not output.exists()


def test_readback_rejects_zero_confirmed_variants(tmp_path):
    scratch = _write_scratch(tmp_path, [])
    result = subprocess.run(
        [sys.executable, str(LAB / "sanitize.py"), str(scratch), str(tmp_path / "capture")],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode != 0
    assert not (tmp_path / "capture" / "running-readback.set").exists()


METRIC_CONSOLE = r"""#!/usr/bin/env python3
import os

def prompt(label):
    print(label, end="", flush=True)
    return input()

assert prompt("VYOS login: ") == "vyos"
assert prompt("Password: ") == "DO_NOT_EXPORT"
op, cfg = "vyos@unit:~$ ", "vyos@unit# "
assert prompt(op) == "set terminal length 0"
assert prompt(op) == "show configuration commands"
print("set system login user test full-name PRIVATE-IDENTITY")
print(op, end="", flush=True)
assert prompt(op) == "configure"
accepted = []
while True:
    command = prompt(cfg)
    if command == "commit":
        if os.environ.get("METRIC_COMMIT_FAIL") == "1":
            print("Commit failed")
        break
    if " set metric " in command and (
        os.environ["METRIC_REJECT"] == "all"
        or (command.endswith("set metric +rtt") and os.environ["METRIC_REJECT"] == "1")
    ):
        print("Invalid value\nValue validation failed\nSet failed")
        continue
    accepted.append(command)
print(cfg, end="", flush=True)
assert prompt(cfg) == "run show version"
print("Version: VyOS 2026.12.24-0014-rolling")
print(cfg, end="", flush=True)
assert prompt(cfg) == "exit"
print(op, end="", flush=True)
assert prompt(op) == "show configuration commands"
print("set system login user test full-name PRIVATE-IDENTITY")
for line in accepted:
    if os.environ.get("METRIC_OMIT") and "set metric" in line:
        continue
    print(" ".join("'" + token + "'" for token in line.split()))
print(op, end="", flush=True)
assert prompt(op) == "sudo poweroff"
"""


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
@pytest.mark.parametrize(
    "reject,omit,success",
    [("0", False, True), ("1", False, True), ("0", True, False), ("all", False, False)],
)
def test_live_runner_continues_and_requires_confirmed_metric_readback(
    tmp_path, reject, omit, success
):
    fake_qemu = tmp_path / "qemu-system-x86_64"
    fake_qemu.write_text(METRIC_CONSOLE)
    fake_qemu.chmod(0o700)
    (tmp_path / "vyos-password").write_text("DO_NOT_EXPORT")
    shutil.copyfile(PLAN, tmp_path / "metric.set")
    result = subprocess.run(
        [
            "expect",
            "-f",
            str(ROOT / "lab/vyos/run-vyos-config.exp"),
            "unused.iso",
            str(tmp_path),
            "metric",
        ],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "METRIC_REJECT": reject,
            "METRIC_OMIT": "1" if omit else "",
        },
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
    raw = (tmp_path / "metric.raw.txt").read_text()
    assert "PRIVATE-IDENTITY" in raw
    assert raw.count("ROSETTA_METRIC_VARIANT_REJECTED:") == (
        8 if reject == "all" else int(reject == "1")
    )
    output = tmp_path / "capture"
    sanitize = subprocess.run(
        [sys.executable, str(LAB / "sanitize.py"), str(tmp_path), str(output)],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert (sanitize.returncode == 0) == success, sanitize.stderr
    if success:
        readback = (output / "running-readback.set").read_text()
        expected_count = 14 if reject == "1" else 16
        assert len(readback.splitlines()) == expected_count
        assert "PRIVATE-IDENTITY" not in readback
        assert not (tmp_path / "metric.raw.txt").exists()


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
def test_live_runner_commit_failure_is_not_a_successful_campaign(tmp_path):
    fake_qemu = tmp_path / "qemu-system-x86_64"
    fake_qemu.write_text(METRIC_CONSOLE)
    fake_qemu.chmod(0o700)
    (tmp_path / "vyos-password").write_text("DO_NOT_EXPORT")
    shutil.copyfile(PLAN, tmp_path / "metric.set")
    result = subprocess.run(
        [
            "expect",
            "-f",
            str(ROOT / "lab/vyos/run-vyos-config.exp"),
            "unused.iso",
            str(tmp_path),
            "metric",
        ],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "METRIC_COMMIT_FAIL": "1",
        },
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode != 0
    assert "Commit failed" not in result.stdout + result.stderr
    raw = tmp_path / "metric.raw.txt"
    assert raw.exists()
    sanitize = subprocess.run(
        [sys.executable, str(LAB / "sanitize.py"), str(tmp_path), str(tmp_path / "capture")],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert sanitize.returncode != 0
    assert not (tmp_path / "capture" / "running-readback.set").exists()


def test_config_phases_reach_the_fixed_expect_runner():
    """Phase membership matters independently of the order of shell alternatives."""
    required = set(
        "policy ospfv3 bgpcontrols segment igp multicast discovery wan links bond access "
        "pbr metric fabric edge-services mgmt nat64 cgnat filter ipsec bgppolicy monitoring conntrack".split()
    )
    shell = (LAB.parent / "run-container.sh").read_text().splitlines()
    phases = [
        phase
        for label, cmd in zip(shell, shell[1:])
        if 'run-vyos-config.exp "$iso" /scratch "$1"' in cmd
        for phase in label.strip().removesuffix(")").split("|")
    ]
    assert len(phases) == len(set(phases))
    assert required.issubset(phases)
    expect = (LAB.parent / "run-vyos-config.exp").read_text()
    group = "igp multicast discovery wan links bridgevlans relayedge relaydual bgpedge access pbr metric fabric".split()
    assert any(
        line.startswith("if {$phase in {") and all(f" {phase} " in line for phase in group)
        for line in expect.splitlines()
    )
