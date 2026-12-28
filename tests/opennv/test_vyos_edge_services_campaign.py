"""Offline preflight and strict readback tests for VyOS edge-services phase."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from opennv_rosetta import parse, translate
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]
LAB = ROOT / "lab/vyos"
FIXTURE = LAB / "edge-services/candidate.set"
SANITIZER = LAB / "sanitize-config-capture.py"
RUNNER = LAB / "run-vyos-config.exp"


def candidate() -> str:
    return FIXTURE.read_text(encoding="ascii")


def raw_readback(lines: list[str], *, missing: bool = False, extra: str | None = None) -> str:
    final = lines[:-1] if missing else lines
    return "\n".join(
        [
            "ROSETTA_EDGE-SERVICES_INITIAL_START",
            "show configuration commands",
            "set interfaces ethernet eth0",
            "set interfaces ethernet eth0 hw-id '02:00:00:00:00:01'",
            "ROSETTA_EDGE-SERVICES_INITIAL_END",
            "Version: VyOS 2026.12.24-0014-rolling",
            "ROSETTA_EDGE-SERVICES_READBACK_START",
            "show configuration commands",
            "set interfaces ethernet eth0 hw-id '02:00:00:00:00:01'",
            *final,
            *([extra] if extra else []),
            "ROSETTA_EDGE-SERVICES_READBACK_END",
            "",
        ]
    )


def sanitize(scratch: Path, capture: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SANITIZER), str(scratch), str(capture), "edge-services"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )


def test_candidate_is_pinned_typed_and_round_trips():
    source = candidate()
    assert len(require_valid(source).commands) == 9
    model = parse("vyos", source)
    device = model["opennv-rosetta:device"]
    assert device["dns"]["forwarding"] == {
        "listen-address": ["192.0.2.2"],
        "allow-from": ["192.0.2.0/24"],
        "name-server": ["198.51.100.53"],
    }
    ospf = device["routing"]["ospfv2-process"][0]
    iface = ospf["vyos-ospf-interface"][0]
    assert (iface["cost"], iface["hello-interval"], iface["dead-interval"]) == (30, 10, 40)
    assert parse("vyos", translate("vyos", model)) == model


def test_sanitizer_accepts_exact_complete_readback(tmp_path: Path):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    source = candidate()
    (scratch / "edge-services.set").write_text(source, encoding="ascii")
    (scratch / "edge-services.raw.txt").write_text(
        raw_readback(source.splitlines()), encoding="ascii"
    )
    result = sanitize(scratch, capture)
    assert result.returncode == 0, result.stderr
    assert (capture / "candidate.set").read_text(encoding="ascii") == source
    assert (capture / "running-readback.set").read_text(encoding="ascii") == source
    provenance = json.loads((capture / "provenance.json").read_text(encoding="ascii"))
    assert provenance["phase"] == "edge-services"
    assert provenance["readback_statement_count"] == 9
    assert "ospf_adjacency_asserted" not in provenance
    assert "dns_resolution_asserted" not in provenance
    assert not (scratch / "edge-services.raw.txt").exists()


@pytest.mark.parametrize(
    "kwargs", [{"missing": True}, {"extra": "set service dns forwarding listen-address 192.0.2.3"}]
)
def test_sanitizer_rejects_missing_or_unexpected_scoped_rows(tmp_path: Path, kwargs: dict):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    source = candidate()
    (scratch / "edge-services.set").write_text(source, encoding="ascii")
    (scratch / "edge-services.raw.txt").write_text(
        raw_readback(source.splitlines(), **kwargs), encoding="ascii"
    )
    result = sanitize(scratch, capture)
    assert result.returncode != 0
    assert not capture.exists()


def test_config_runner_dispatches_exact_phase_without_weakening_defaults():
    shell = (LAB / "run-container.sh").read_text(encoding="utf-8")
    exp = RUNNER.read_text(encoding="utf-8")
    python_runner = (LAB / "run-container.py").read_text(encoding="utf-8")
    assert (
        "fabric|edge-services|mgmt|nat64|cgnat|filter|ipsec|bgppolicy|monitoring|conntrack)"
        in shell
    )
    assert "edge-services" in exp and "ROSETTA_[string toupper $phase]_READBACK_START" in exp
    assert '"edge-services"' in python_runner
    assert "edge-services/candidate.set" in python_runner


FAKE_CONSOLE = r"""#!/usr/bin/env python3
import os
import sys

def prompt(label):
    print(label, end="", flush=True)
    return input()

case = os.environ["VYOS_EDGE_SERVICES_CASE"]
assert "hubport,id=net0,hubid=0" in sys.argv
assert "hubport,id=net1,hubid=1" not in sys.argv
assert prompt("VYOS login: ") == "vyos"
assert prompt("Password: ") == "DO_NOT_EXPORT"
op, cfg = "vyos@unit:~$ ", "vyos@unit# "
assert prompt(op) == "set terminal length 0"
assert prompt(op) == "show configuration commands"
print("set interfaces ethernet eth0")
print("set interfaces ethernet eth0 hw-id '02:00:00:00:00:01'")
assert prompt(op) == "configure"
lines = [line for line in open(os.environ["VYOS_CANDIDATE"], encoding="ascii").read().splitlines() if line]
for line in lines:
    got = prompt(cfg)
    assert got == line, (got, line)
    if case == "reject" and "hello-interval" in line:
        print("Invalid command", flush=True)
        raise SystemExit(8)
if case == "reject-commit":
    prompt(cfg)
    print("Commit failed", flush=True)
    raise SystemExit(8)
assert prompt(cfg) == "commit"
assert prompt(cfg) == "run show version"
print("Version: VyOS 2026.12.24-0014-rolling")
assert prompt(cfg) == "exit"
assert prompt(op) == "show configuration commands"
print("set interfaces ethernet eth0")
print("set interfaces ethernet eth0 hw-id '02:00:00:00:00:01'")
for line in (lines[:-1] if case == "missing" else lines):
    print(line)
if case == "unexpected":
    print("set protocols ospf interface eth0 passive")
assert prompt(op) == "sudo poweroff"
"""


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
@pytest.mark.parametrize("case", ["success", "reject", "reject-commit", "missing", "unexpected"])
def test_expect_runner_with_synthetic_console(tmp_path: Path, case: str):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(FAKE_CONSOLE, encoding="utf-8")
    fake.chmod(0o700)
    (tmp_path / "vyos-password").write_text("DO_NOT_EXPORT", encoding="ascii")
    source = candidate()
    candidate_path = tmp_path / "edge-services.set"
    candidate_path.write_text(source, encoding="ascii")
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "unused.iso", str(tmp_path), "edge-services"],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "VYOS_EDGE_SERVICES_CASE": case,
            "VYOS_CANDIDATE": str(candidate_path),
        },
        capture_output=True,
        text=True,
        timeout=8,
    )
    assert "DO_NOT_EXPORT" not in result.stdout + result.stderr
    assert result.returncode == int(case in {"reject", "reject-commit"}), result.stderr
    if case in {"reject", "reject-commit"}:
        assert (tmp_path / "edge-services.raw.txt").exists()
        return
    capture = tmp_path / "capture"
    sanitized = sanitize(tmp_path, capture)
    if case == "success":
        assert sanitized.returncode == 0, sanitized.stderr
        assert not (tmp_path / "edge-services.raw.txt").exists()
    else:
        assert sanitized.returncode != 0
        assert not capture.exists()


def test_committed_rolling_guest_subset_is_equivalent_and_exposure_is_still_reviewed():
    from opennv_rosetta import check_device, parse, translate
    from opennv_rosetta.vyos_paths import require_valid

    directory = ROOT / "fixtures/captures/vyos/edge-services"
    source = (directory / "candidate.set").read_text()
    observed = (directory / "running-readback.set").read_text()
    meta = json.loads((directory / "provenance.json").read_text())
    previous = json.loads((directory.parent / "fabric/provenance.json").read_text())
    for key in ("iso_url", "iso_filename", "iso_sha256", "guest_version", "minisign_verified"):
        assert meta[key] == previous[key]
    assert meta["phase"] == "edge-services"
    assert meta["minisign_verified"] and meta["commit_readback_confirmed"]
    assert meta["readback_statement_count"] == len(observed.splitlines()) == 9
    assert source == FIXTURE.read_text() and source != observed
    require_valid(source)
    require_valid(observed)
    model = parse("vyos", observed)
    assert model == parse("vyos", source) == parse("vyos", translate("vyos", model))
    check = check_device("vyos", source, readback=observed)
    assert check.comparison == "equivalent-model"
    assert check.readback.issues == ("dns-listener-and-client-scope-review-required",)
    assert not check.readback.unresolved
    assert not check.passed_offline_checks
