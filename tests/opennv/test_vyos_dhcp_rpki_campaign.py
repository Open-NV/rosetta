"""Offline preflight and fail-closed readback tests for the DHCP/RPKI mode."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from opennv_rosetta.dhcp_scopes import Projection as DHCPProjection
from opennv_rosetta.native import inspect
from opennv_rosetta.rpki import Projection as RPKIProjection
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]
LAB = ROOT / "lab/vyos"
MODE = LAB / "dhcp-rpki"
CANDIDATE = MODE / "candidate.set"
SANITIZER = MODE / "sanitize.py"
VALIDATOR = MODE / "validate.py"
RUNNER = LAB / "run-vyos-config.exp"


def source() -> str:
    return CANDIDATE.read_text(encoding="utf-8")


def readback(
    lines: list[str],
    *,
    initial: tuple[str, ...] = (
        "set interfaces ethernet eth0",
        "set interfaces ethernet eth0 hw-id '02:00:00:00:00:01'",
    ),
    version: str = "VyOS 2026.12.24-0014-rolling",
    start: str = "ROSETTA_DHCP_RPKI_READBACK_START",
    end: str = "ROSETTA_DHCP_RPKI_READBACK_END",
    final_bare: bool = True,
) -> str:
    final_defaults = list(initial)
    if not final_bare:
        final_defaults = [line for line in final_defaults if line != "set interfaces ethernet eth0"]
    return "\n".join(
        [
            "ROSETTA_DHCP_RPKI_INITIAL_START",
            "show configuration commands",
            *initial,
            "ROSETTA_DHCP_RPKI_INITIAL_END",
            f"Version: {version}",
            start,
            "show configuration commands",
            *final_defaults,
            *lines,
            end,
            "",
        ]
    )


def sanitize(scratch: Path, capture: Path):
    return subprocess.run(
        [sys.executable, str(SANITIZER), str(scratch), str(capture)],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )


def test_fixed_candidate_passes_pinned_paths_and_both_typed_projections():
    text = source()
    assert len(require_valid(text).commands) == 14
    assert (
        subprocess.run(
            [sys.executable, str(VALIDATOR), str(CANDIDATE)],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        ).returncode
        == 0
    )
    dhcp = DHCPProjection("vyos")
    rpki = RPKIProjection("vyos")
    for statement in inspect("vyos", text).statements:
        dhcp.consume(statement)
        rpki.consume(statement)
    dhcp_data, rpki_data = dhcp.data(), rpki.data()
    assert dhcp_data["shared-network"][0]["subnet"][0]["prefix"] == "192.0.2.0/24"
    assert dhcp_data["shared-network"][0]["subnet"][0]["option"] == [
        {"position": 1, "name": "default-router", "value": "192.0.2.1"},
        {"position": 2, "name": "name-server", "value": "192.0.2.53"},
        {"position": 3, "name": "domain-name", "value": "lab.invalid"},
    ]
    assert [row["preference"] for row in rpki_data["cache"]] == [100, 200]
    assert rpki_data["polling-period"] == 600


def test_sanitizer_accepts_exact_commit_readback_and_exports_no_boot_mac(tmp_path: Path):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir(mode=0o700)
    (scratch / "dhcp-rpki.set").write_text(source(), encoding="utf-8")
    (scratch / "dhcp-rpki.raw.txt").write_text(readback(source().splitlines()), encoding="utf-8")
    result = sanitize(scratch, capture)
    assert result.returncode == 0, result.stderr
    assert (capture / "candidate.set").read_text(encoding="utf-8") == source()
    assert (capture / "running-readback.set").read_text(encoding="utf-8") == source()
    assert all(path.stat().st_mode & 0o077 == 0 for path in capture.iterdir())
    evidence = json.loads((capture / "provenance.json").read_text(encoding="utf-8"))
    assert evidence["phase"] == "dhcp-rpki"
    assert evidence["readback_statement_count"] == 14
    assert evidence["dhcp_lease_or_client_behavior_asserted"] is False
    assert evidence["dns_service_or_reachability_asserted"] is False
    assert evidence["rpki_cache_connectivity_or_validation_asserted"] is False
    saved = "".join(
        path.read_text(encoding="utf-8") for path in capture.iterdir() if path.suffix != ".sha256"
    )
    assert "02:00:00:00:00:01" not in saved
    assert not (scratch / "dhcp-rpki.raw.txt").exists()


def test_sanitizer_accepts_bare_boot_interface_replaced_by_candidate_address(tmp_path: Path):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    (scratch / "dhcp-rpki.set").write_text(source(), encoding="utf-8")
    (scratch / "dhcp-rpki.raw.txt").write_text(
        readback(source().splitlines(), final_bare=False), encoding="utf-8"
    )
    result = sanitize(scratch, capture)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "mutation",
    [
        "missing",
        "duplicate",
        "unexpected",
        "bad-initial",
        "wrong-version",
        "bad-marker",
        "stale",
        "extra-show",
    ],
)
def test_sanitizer_rejects_incomplete_or_unscoped_readback(tmp_path: Path, mutation: str):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    candidate = source()
    lines = candidate.splitlines()
    text = readback(lines)
    if mutation == "missing":
        text = readback(lines[:-1])
    elif mutation == "duplicate":
        text = readback(lines + [lines[-1]])
    elif mutation == "unexpected":
        text = readback(lines + ["set protocols static route 203.0.113.0/24 next-hop 192.0.2.254"])
    elif mutation == "bad-initial":
        text = readback(lines, initial=("set interfaces ethernet eth0 hw-id bad",))
    elif mutation == "wrong-version":
        text = readback(lines, version="VyOS 2026.12.23-0014-rolling")
    elif mutation == "bad-marker":
        text = readback(lines, end="ROSETTA_WRONG_END")
    elif mutation == "stale":
        text = readback(lines).replace("ROSETTA_DHCP_RPKI_READBACK_START", "OLD_CAPTURE")
    elif mutation == "extra-show":
        text = readback(lines).replace(
            "ROSETTA_DHCP_RPKI_READBACK_START\nshow configuration commands",
            "ROSETTA_DHCP_RPKI_READBACK_START\nshow configuration commands\nshow configuration commands",
        )
    (scratch / "dhcp-rpki.set").write_text(candidate, encoding="utf-8")
    (scratch / "dhcp-rpki.raw.txt").write_text(text, encoding="utf-8")
    result = sanitize(scratch, capture)
    assert result.returncode != 0
    assert not capture.exists()
    assert (scratch / "dhcp-rpki.raw.txt").exists()


def test_sanitizer_refuses_changed_candidate_and_nonempty_capture(tmp_path: Path):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    (scratch / "dhcp-rpki.set").write_text(
        source().replace("192.0.2.1/24", "192.0.2.2/24"), encoding="utf-8"
    )
    (scratch / "dhcp-rpki.raw.txt").write_text(readback(source().splitlines()), encoding="utf-8")
    assert sanitize(scratch, capture).returncode != 0
    assert not capture.exists()
    (scratch / "dhcp-rpki.set").write_text(source(), encoding="utf-8")
    capture.mkdir()
    (capture / "prior.json").write_text("{}", encoding="utf-8")
    assert sanitize(scratch, capture).returncode != 0
    assert (capture / "prior.json").exists()


FAKE_CONSOLE = r"""#!/usr/bin/env python3
import os
import sys

def prompt(label):
    print(label, end="", flush=True)
    return input()

case = os.environ["VYOS_DHCP_RPKI_CASE"]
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
lines = [line for line in open(os.environ["VYOS_CANDIDATE"], encoding="utf-8").read().splitlines() if line]
for line in lines:
    assert prompt(cfg) == line
    if case == "reject" and "service dhcp-server" in line:
        print("Invalid command")
        raise SystemExit(8)
assert prompt(cfg) == "commit"
if case == "reject-commit":
    print("Commit failed")
    raise SystemExit(8)
assert prompt(cfg) == "run show version"
print("Version: VyOS 2026.12.24-0014-rolling")
assert prompt(cfg) == "exit"
assert prompt(op) == "show configuration commands"
print("set interfaces ethernet eth0")
print("set interfaces ethernet eth0 hw-id '02:00:00:00:00:01'")
for line in (lines[:-1] if case == "missing" else lines):
    print(line)
if case == "unexpected":
    print("set protocols static route 203.0.113.0/24 next-hop 192.0.2.254")
assert prompt(op) == "sudo poweroff"
"""


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
@pytest.mark.parametrize("case", ["success", "reject", "reject-commit", "missing", "unexpected"])
def test_expect_runner_and_sanitizer_under_synthetic_console(tmp_path: Path, case: str):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(FAKE_CONSOLE, encoding="utf-8")
    fake.chmod(0o700)
    (tmp_path / "vyos-password").write_text("DO_NOT_EXPORT", encoding="utf-8")
    candidate_path = tmp_path / "dhcp-rpki.set"
    candidate_path.write_text(source(), encoding="utf-8")
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "unused.iso", str(tmp_path), "dhcp-rpki"],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "VYOS_DHCP_RPKI_CASE": case,
            "VYOS_CANDIDATE": str(candidate_path),
        },
        capture_output=True,
        text=True,
        timeout=8,
    )
    assert "DO_NOT_EXPORT" not in result.stdout + result.stderr
    assert result.returncode == int(case in {"reject", "reject-commit"}), result.stderr
    if case in {"reject", "reject-commit"}:
        assert (tmp_path / "dhcp-rpki.raw.txt").exists()
        return
    capture = tmp_path / "capture"
    sanitized = sanitize(tmp_path, capture)
    assert "DO_NOT_EXPORT" not in sanitized.stdout + sanitized.stderr
    if case == "success":
        assert sanitized.returncode == 0, sanitized.stderr
    else:
        assert sanitized.returncode != 0
        assert not capture.exists()


def test_runner_modes_are_opt_in_and_use_dedicated_sanitizer():
    shell = (LAB / "run.sh").read_text(encoding="utf-8")
    container = (LAB / "run-container.py").read_text(encoding="utf-8")
    wrapper = (LAB / "run-container.sh").read_text(encoding="utf-8")
    runner = RUNNER.read_text(encoding="utf-8")
    assert "dhcp-rpki)" in shell
    assert '"dhcp-rpki"' in container
    assert "dhcp-rpki/sanitize.py" in container
    assert "dhcp-rpki)" in wrapper
    assert "set protocols rpki cache" not in runner
    assert "ROSETTA_DHCP_RPKI_READBACK_START" in runner
    assert "ROSETTA_DHCP_RPKI_INITIAL_START" in runner


@pytest.mark.parametrize("mutation", ["unchanged", "drift", "bad-quote", "scope", "hw"])
def test_factory_defaults_are_compared_in_memory_and_never_exported(tmp_path, mutation):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    initial = ["set system host-name 'private-default'", "set interfaces loopback lo"]
    if mutation == "scope":
        initial.append("set service dhcp-server shared-network-name OLD authoritative")
    if mutation == "hw":
        initial.extend(f"set interfaces ethernet eth0 hw-id 02:00:00:00:00:0{i}" for i in [1, 2])
    lines = source().splitlines()
    if mutation == "bad-quote":
        lines.append("set system host-name 'unclosed")
    text = readback(lines, initial=tuple(initial))
    if mutation == "drift":
        text = text.replace("private-default", "other", 1)
    (scratch / "dhcp-rpki.set").write_text(source())
    (scratch / "dhcp-rpki.raw.txt").write_text(text)
    result = sanitize(scratch, capture)
    if mutation == "unchanged":
        assert result.returncode == 0
        assert all("private-default" not in path.read_text() for path in capture.iterdir())
    else:
        assert result.returncode != 0 and not capture.exists()


def test_guest_readback_preserves_each_command_and_iso_identity():
    import shlex

    from opennv_rosetta import check_device, parse, translate

    folder = ROOT / "fixtures/captures/vyos/dhcp-rpki"
    settings = json.loads((folder / "provenance.json").read_text())
    readback = (folder / "running-readback.set").read_text()
    assert settings["minisign_verified"] and settings["commit_readback_confirmed"]
    assert (
        settings["iso_sha256"] == "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
    )
    assert settings["guest_version"] == "VyOS 2026.12.24-0014-rolling"
    assert settings["readback_statement_count"] == len(require_valid(readback).commands) == 14
    assert (folder / "candidate.set").read_text() == source()
    assert [shlex.split(line) for line in source().splitlines()] == [
        shlex.split(line) for line in readback.splitlines()
    ]
    model = parse("vyos", readback)
    assert model == parse("vyos", source()) == parse("vyos", translate("vyos", model))
    assert not settings["dhcp_lease_or_client_behavior_asserted"]
    assert not settings["rpki_cache_connectivity_or_validation_asserted"]
    result = check_device("vyos", source(), readback=readback)
    assert result.comparison in {"equivalent-model", "identical"}
    assert not result.passed_offline_checks


def test_launcher_passes_project_interpreter_through_to_sanitizer():
    launcher = (LAB / "run.sh").read_text()
    selected = launcher.split("    dhcp-rpki)", 1)[1].split(";;", 1)[0]
    assert 'launcher_python="$rosetta_root/.venv/bin/python"' in selected
    assert '"$launcher_python" "$(dirname -- "$0")/run-container.py"' in launcher
    assert "sys.executable" in (LAB / "run-container.py").read_text()
