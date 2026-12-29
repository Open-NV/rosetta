from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from opennv_rosetta import parse, translate
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]
LAB = ROOT / "lab/vyos"
PLAN = LAB / "evpnbond"
CANDIDATE = PLAN / "candidate.set"
PREFLIGHT = PLAN / "preflight.py"
SANITIZER = PLAN / "sanitize.py"
RUNNER = LAB / "run-vyos-config.exp"
CONTAINER = LAB / "run-container.py"
CONTAINER_SHELL = LAB / "run-container.sh"
SHELL_RUNNER = LAB / "run.sh"
VERSION = "VyOS 2026.12.24-0014-rolling"
HWID = "02:00:00:00:00:42"


def candidate() -> str:
    return CANDIDATE.read_text(encoding="ascii")


def raw_readback(
    *,
    initial_eth1: str | None = f"set interfaces ethernet eth1 hw-id {HWID}",
    final_eth1: str | None = f"set interfaces ethernet eth1 hw-id {HWID}",
    version: str = VERSION,
    extra: list[str] | None = None,
    missing: str | None = None,
    duplicate: str | None = None,
    end_marker: str = "ROSETTA_EVPNBOND_READBACK_END",
) -> str:
    initial = ["set interfaces ethernet eth0 hw-id 02:00:00:00:00:41"]
    if initial_eth1:
        initial.append(initial_eth1)
    final = ["set interfaces ethernet eth0 hw-id 02:00:00:00:00:41"]
    if final_eth1:
        final.append(final_eth1)
    lines = [
        "ROSETTA_EVPNBOND_INITIAL_START",
        "show configuration commands",
        *initial,
        "ROSETTA_EVPNBOND_INITIAL_END",
        *[f"vyos@lab# {line}" for line in candidate().splitlines()],
        "vyos@lab# commit",
        "vyos@lab# run show version",
        f"Version: {version}",
        "vyos@lab# exit",
        "ROSETTA_EVPNBOND_READBACK_START",
        "show configuration commands",
        *final,
        *[line for line in candidate().splitlines() if line != missing],
        *(extra or []),
    ]
    if duplicate:
        lines.append(duplicate)
    lines.extend([end_marker, ""])
    return "\n".join(lines)


def run_preflight(path: Path = CANDIDATE) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(PREFLIGHT), str(path)],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )


def run_sanitizer(scratch: Path, capture: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SANITIZER), str(scratch), str(capture)],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )


def setup(tmp_path: Path, raw: str) -> tuple[Path, Path]:
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    (scratch / "evpnbond.set").write_text(candidate(), encoding="ascii")
    (scratch / "evpnbond.raw.txt").write_text(raw, encoding="utf-8")
    return scratch, capture


def test_candidate_is_exact_pinned_five_line_typed_bond_declaration():
    text = candidate()
    assert text.splitlines() == [
        "set interfaces bonding bond0 mode 802.3ad",
        "set interfaces bonding bond0 member interface eth1",
        "set interfaces bonding bond0 evpn es-id 42",
        "set interfaces bonding bond0 evpn es-sys-mac 02:01:01:01:01:01",
        "set interfaces bonding bond0 evpn es-df-pref 10",
    ]
    assert hashlib.sha256(text.encode("ascii")).hexdigest() == (
        "bbe559882afbc89ae160ef7fd9d5ec87508e9120be8ac4b1a25e6177c7f5b48d"
    )
    assert len(require_valid(text).commands) == 5
    model = parse("vyos", text)
    assert parse("vyos", translate("vyos", model)) == model
    bond = model["opennv-rosetta:device"]["interfaces"]["interface"][0]["config"]["vyos-bonding"]
    assert bond == {
        "mode": "802.3ad",
        "bond-member": [{"interface": "eth1"}],
        "evpn-mh": {
            "es-id": 42,
            "es-sys-mac": "02:01:01:01:01:01",
            "es-df-pref": 10,
        },
    }
    assert run_preflight().returncode == 0


def test_phase_is_opt_in_and_has_no_peer_or_external_network_path():
    wrapper = SHELL_RUNNER.read_text(encoding="utf-8")
    container_shell = CONTAINER_SHELL.read_text(encoding="utf-8")
    container = CONTAINER.read_text(encoding="utf-8")
    runner = RUNNER.read_text(encoding="utf-8")
    assert "evpnbond)" in wrapper and "evpnbond/preflight.py" in wrapper
    assert "|evpnbond|bridgevlans|" in container_shell
    assert '"evpnbond"' in container and '"evpnbond/candidate.set"' in container
    assert '"--network",\n            "none"' in container
    assert "if {$phase in {bond evpnbond}}" in runner
    assert "hubid=0" in runner and "hubid=1" in runner
    assert 'set readback_start "ROSETTA_EVPNBOND_READBACK_START"' in runner
    assert 'set readback_end "ROSETTA_EVPNBOND_READBACK_END"' in runner
    assert 'send_log "\\nROSETTA_[string toupper $phase]_INITIAL_START\\n"' in runner
    assert "run show" not in candidate().lower()


def test_sanitizer_exports_only_exact_readback_and_no_hardware_identity(tmp_path: Path):
    scratch, capture = setup(tmp_path, raw_readback())
    result = run_sanitizer(scratch, capture)
    assert result.returncode == 0, result.stderr
    assert not (scratch / "evpnbond.raw.txt").exists()
    assert (capture / "candidate.set").read_text(encoding="ascii") == candidate()
    assert (capture / "running-readback.set").read_text(encoding="ascii") == candidate()
    exported = "".join(path.read_text(errors="ignore") for path in capture.iterdir())
    assert HWID not in exported
    report = json.loads((capture / "provenance.json").read_text(encoding="utf-8"))
    assert report["phase"] == "evpnbond"
    assert report["candidate_statement_count"] == report["readback_statement_count"] == 5
    assert report["commit_readback_confirmed"] is True
    assert report["minisign_verified"] is True
    assert report["active_peer_or_election_asserted"] is False
    assert report["forwarding_asserted"] is False
    assert report["traffic_generated"] is False
    assert report["container_limits"]["network"] == "none"


def test_sanitizer_accepts_only_single_quoted_final_tokens(tmp_path: Path):
    raw = raw_readback()
    marker = "ROSETTA_EVPNBOND_READBACK_START"
    before, after = raw.split(marker, 1)
    raw = (
        before
        + marker
        + after.replace(
            "set interfaces bonding bond0 mode 802.3ad\n",
            "set interfaces bonding bond0 mode '802.3ad'\n",
            1,
        )
    )
    scratch, capture = setup(tmp_path, raw)
    assert run_sanitizer(scratch, capture).returncode == 0
    rows = (capture / "running-readback.set").read_text(encoding="ascii").splitlines()
    assert rows[0] == "set interfaces bonding bond0 mode '802.3ad'"
    assert rows[1:] == candidate().splitlines()[1:]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"initial_eth1": None},
        {"initial_eth1": "set interfaces ethernet eth1 address 192.0.2.1/24"},
        {"extra": ["set interfaces bonding bond1 mode 802.3ad"]},
        {"missing": "set interfaces bonding bond0 evpn es-df-pref 10"},
        {"duplicate": "set interfaces bonding bond0 mode 802.3ad"},
        {"version": "VyOS 2026.12.23-0014-rolling"},
        {"end_marker": "BAD_END"},
        {"final_eth1": "set interfaces ethernet eth1 address 192.0.2.2/24"},
    ],
)
def test_sanitizer_rejects_unqualified_or_drifted_guest_state(tmp_path: Path, kwargs):
    scratch, capture = setup(tmp_path, raw_readback(**kwargs))
    assert run_sanitizer(scratch, capture).returncode != 0
    assert not capture.exists()


def test_preflight_rejects_candidate_drift(tmp_path: Path):
    bad = tmp_path / "candidate.set"
    bad.write_text(candidate() + "set protocols bgp system-as 64512\n", encoding="ascii")
    assert run_preflight(bad).returncode != 0
