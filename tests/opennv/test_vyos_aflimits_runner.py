"""Offline coverage for the fixed VyOS AF prefix-limit phase."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from opennv_rosetta import parse, translate
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]
FIXTURE = ROOT / "lab/vyos/aflimits"
SANITIZER = ROOT / "lab/vyos/sanitize-config-capture.py"


def test_aflimits_fixed_candidate_is_dual_stack_and_round_trips():
    candidate = (FIXTURE / "candidate.set").read_text(encoding="ascii")
    assert len(require_valid(candidate).commands) == 6
    model = parse("vyos", candidate)
    assert parse("vyos", translate("vyos", model)) == model
    assert candidate.count("maximum-prefix '") == 1
    assert candidate.count("maximum-prefix-out '") == 2
    assert "192.0.2.31' address-family ipv4-unicast maximum-prefix '2500'" in candidate
    assert "192.0.2.31' address-family ipv4-unicast maximum-prefix-out '400'" in candidate
    assert "2001:db8:120::32' address-family ipv6-unicast maximum-prefix-out '600'" in candidate


@pytest.mark.parametrize(
    "scenario",
    ["success", "preexisting", "missing", "duplicate", "extra", "changed", "stale", "version"],
)
def test_aflimits_sanitizer_exports_only_complete_exact_readback(tmp_path, scenario):
    candidate = (FIXTURE / "candidate.set").read_text(encoding="ascii")
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    (scratch / "aflimits.set").write_text(candidate, encoding="ascii")
    statements = candidate.splitlines()
    unexpected = "set protocols bgp neighbor '192.0.2.99' remote-as '64519'"
    if scenario == "missing":
        statements.pop()
    if scenario == "duplicate":
        statements.append(statements[-1])
    if scenario == "extra":
        statements.append(unexpected)
    if scenario == "changed":
        statements[-1] = statements[-1].replace("600", "601")
    (scratch / "aflimits.raw.txt").write_text(
        "\n".join(
            [
                "Version: VyOS 2026.12.24-0014-rolling"
                if scenario != "version"
                else "Version: VyOS 1.4.3",
                "ROSETTA_AFLIMITS_INITIAL_START" if scenario != "stale" else "",
                "show configuration commands",
                unexpected if scenario == "preexisting" else "",
                "ROSETTA_AFLIMITS_INITIAL_END",
                "ROSETTA_AFLIMITS_READBACK_START",
                "show configuration commands",
                *statements,
                "ROSETTA_AFLIMITS_READBACK_END",
                "",
            ]
        ),
        encoding="ascii",
    )
    result = subprocess.run(
        [sys.executable, str(SANITIZER), str(scratch), str(capture), "aflimits"],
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
    assert provenance["phase"] == "aflimits"
    assert provenance["readback_statement_count"] == 6
    assert not (scratch / "aflimits.raw.txt").exists()


def test_aflimits_mode_is_wired_without_reusing_bgpcontrols():
    run = (ROOT / "lab/vyos/run.sh").read_text(encoding="utf-8")
    container = (ROOT / "lab/vyos/run-container.sh").read_text(encoding="utf-8")
    guest = (ROOT / "lab/vyos/run-vyos-config.exp").read_text(encoding="utf-8")
    assert "lab/vyos/aflimits/candidate.set" in run
    assert "vyos-aflimits" in run
    assert any(
        {"bgpcontrols", "aflimits"} <= set(line.strip().rstrip(")").split("|"))
        for line in container.splitlines()
    )
    registrations = [
        line.split(" in {", 1)[1].split("}", 1)[0].split()
        for line in guest.splitlines()
        if "$phase in {" in line
    ]
    assert (
        sum({"bgpedge", "aflimits", "largecomm", "access"} <= set(row) for row in registrations)
        == 2
    )
    assert '"ROSETTA_[string toupper $phase]_READBACK_START"' in guest
