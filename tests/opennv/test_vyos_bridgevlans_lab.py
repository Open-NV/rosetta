from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from lab.vyos.bridgevlans import preflight, sanitize
from opennv_rosetta import parse, translate

ROOT = Path(__file__).parents[2]
PLAN = ROOT / "lab/vyos/bridgevlans"
CANDIDATE = PLAN / "candidate.set"
PREFLIGHT = PLAN / "preflight.py"
HW0 = "02:00:00:00:10:01"
HW1 = "02:00:00:00:10:02"


def candidate() -> str:
    return CANDIDATE.read_text(encoding="ascii")


def raw_readback(
    *,
    version: str = sanitize.VERSION,
    missing: str | None = None,
    extra: str | None = None,
    duplicate: str | None = None,
    final_hw1: str = HW1,
    markers: tuple[str, str, str, str] = (
        sanitize.INITIAL_START,
        sanitize.INITIAL_END,
        sanitize.READBACK_START,
        sanitize.READBACK_END,
    ),
) -> str:
    initial_start, initial_end, readback_start, readback_end = markers
    initial = [
        "set interfaces ethernet eth0 hw-id " + HW0,
        "set interfaces ethernet eth1 hw-id " + HW1,
    ]
    final = [
        "set interfaces ethernet eth0 hw-id " + HW0,
        "set interfaces ethernet eth1 hw-id " + final_hw1,
        *[line for line in candidate().splitlines() if line != missing],
    ]
    if extra:
        final.append(extra)
    if duplicate:
        final.append(duplicate)
    return "\n".join(
        [
            initial_start,
            "show configuration commands",
            *initial,
            initial_end,
            *["vyos@lab# " + line for line in candidate().splitlines()],
            "vyos@lab# commit",
            "vyos@lab# run show version",
            "Version: " + version,
            "vyos@lab# exit",
            readback_start,
            "show configuration commands",
            *final,
            readback_end,
            "",
        ]
    )


def run_preflight(path: Path = CANDIDATE) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(PREFLIGHT), str(path)],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )


def setup(tmp_path: Path, raw: str) -> tuple[Path, Path]:
    scratch, capture_dir = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    (scratch / "bridgevlans.set").write_text(candidate(), encoding="ascii")
    (scratch / "bridgevlans.raw.txt").write_text(raw, encoding="utf-8")
    return scratch, capture_dir


def test_candidate_is_pinned_typed_and_round_trips():
    lines = preflight.validate(CANDIDATE)
    assert len(lines) == 10
    model = parse("vyos", candidate())
    assert parse("vyos", translate("vyos", model)) == model
    interfaces = model["opennv-rosetta:device"]["interfaces"]["interface"]
    assert interfaces == preflight.EXPECTED_INTERFACES
    assert run_preflight().returncode == 0


def test_preflight_rejects_any_candidate_drift(tmp_path: Path):
    changed = tmp_path / "candidate.set"
    changed.write_text(candidate().replace("hello-time 2", "hello-time 3"), encoding="ascii")
    assert run_preflight(changed).returncode != 0


def test_sanitizer_exports_exact_readback_without_hardware_identity(tmp_path: Path):
    scratch, capture_dir = setup(tmp_path, raw_readback())
    assert sanitize.sanitize(scratch, capture_dir) == 0
    assert not (scratch / "bridgevlans.raw.txt").exists()
    assert (capture_dir / "candidate.set").read_text(encoding="ascii") == candidate()
    assert (capture_dir / "running-readback.set").read_text(encoding="ascii") == candidate()
    exported = "".join(path.read_text(errors="ignore") for path in capture_dir.iterdir())
    assert HW0 not in exported and HW1 not in exported
    report = json.loads((capture_dir / "provenance.json").read_text(encoding="utf-8"))
    assert report["phase"] == "bridgevlans"
    assert report["candidate_statement_count"] == report["readback_statement_count"] == 10
    assert report["commit_readback_confirmed"] is True
    assert report["hardware_identity_exported"] is False
    assert report["forwarding_asserted"] is False
    assert report["traffic_generated"] is False
    assert report["container_limits"]["network"] == "none"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"version": "VyOS 2026.12.23-0014-rolling"},
        {"missing": "set interfaces bridge br100 stp"},
        {"extra": "set interfaces bridge br200 stp"},
        {"duplicate": "set interfaces bridge br100 stp"},
        {"final_hw1": "02:00:00:00:10:03"},
        {"markers": ("BAD", sanitize.INITIAL_END, sanitize.READBACK_START, sanitize.READBACK_END)},
    ],
)
def test_sanitizer_rejects_wrong_release_drift_or_identity(tmp_path: Path, kwargs):
    scratch, capture_dir = setup(tmp_path, raw_readback(**kwargs))
    assert sanitize.sanitize(scratch, capture_dir) != 0
    assert not capture_dir.exists()


def test_sanitizer_rejects_unexpected_secret_bearing_configuration(tmp_path: Path):
    scratch, capture_dir = setup(
        tmp_path,
        raw_readback(extra="set service https api keys id lab key SECRET-CANARY"),
    )
    assert sanitize.sanitize(scratch, capture_dir) != 0
    assert not capture_dir.exists()


def test_committed_readback_preserves_device_order_and_scoped_quotes(tmp_path):
    raw = raw_readback()
    before, after = raw.split(sanitize.READBACK_START)
    first, second = candidate().splitlines()[:2]
    after = after.replace(
        first + "\n" + second,
        second + "\n" + first,
    )
    after = after.replace("hello-time 2", "hello-time '2'")
    raw = (before + sanitize.READBACK_START + after).replace(
        "show configuration commands\n",
        "show configuration commands\nset system host-name 'factory'\n",
    )
    scratch, directory = setup(tmp_path, raw)
    assert sanitize.sanitize(scratch, directory) == 0
    lines = (directory / "running-readback.set").read_text().splitlines()
    assert lines[:2] == [second, first]
    assert lines[2].endswith("hello-time '2'")
    assert len(lines) == 10
    assert "factory" not in "".join(p.read_text() for p in directory.iterdir())


@pytest.mark.parametrize(
    "line",
    [
        "set interfaces bridge br100 stp",
        "set interfaces ethernet eth1 address dhcp",
        "set system host-name 'factory'",
    ],
)
def test_rejects_preexisting_bridge_or_changed_defaults(tmp_path, line):
    raw = raw_readback().replace(
        sanitize.INITIAL_END,
        line + "\n" + sanitize.INITIAL_END,
    )
    scratch, directory = setup(tmp_path, raw)
    assert sanitize.sanitize(scratch, directory) != 0
    assert not directory.exists()
