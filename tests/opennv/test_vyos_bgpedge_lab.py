from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from lab.vyos.bgpedge import preflight, sanitize
from opennv_rosetta import parse, translate
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]
LAB = ROOT / "lab/vyos"
PLAN = LAB / "bgpedge"
CANDIDATE = PLAN / "candidate.set"
PREFLIGHT = PLAN / "preflight.py"
SANITIZER = PLAN / "sanitize.py"
RUNNER = LAB / "run-vyos-config.exp"
CONTAINER = LAB / "run-container.py"
CONTAINER_SHELL = LAB / "run-container.sh"
SHELL_RUNNER = LAB / "run.sh"
VERSION = sanitize.VERSION
HWID = "02:00:00:00:00:71"


def candidate() -> str:
    return CANDIDATE.read_text(encoding="ascii")


def raw_readback(
    *,
    initial: tuple[str, ...] = (f"set interfaces ethernet eth0 hw-id {HWID}",),
    final: tuple[str, ...] = (f"set interfaces ethernet eth0 hw-id {HWID}",),
    version: str = VERSION,
    extra: tuple[str, ...] = (),
    missing: str | None = None,
    duplicate: str | None = None,
    markers: tuple[str, str, str, str] = (
        sanitize.INITIAL_START,
        sanitize.INITIAL_END,
        sanitize.READBACK_START,
        sanitize.READBACK_END,
    ),
) -> str:
    initial_start, initial_end, readback_start, readback_end = markers
    observed = [line for line in candidate().splitlines() if line != missing]
    observed.extend(extra)
    if duplicate:
        observed.append(duplicate)
    return "\n".join(
        [
            initial_start,
            "show configuration commands",
            *initial,
            initial_end,
            *[f"vyos@lab# {line}" for line in candidate().splitlines()],
            "vyos@lab# commit",
            "vyos@lab# run show version",
            "Version: " + version,
            "vyos@lab# exit",
            readback_start,
            "show configuration commands",
            *final,
            *observed,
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
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    (scratch / "bgpedge.set").write_text(candidate(), encoding="ascii")
    (scratch / "bgpedge.raw.txt").write_text(raw, encoding="utf-8")
    return scratch, capture


def run_sanitizer(scratch: Path, capture: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SANITIZER), str(scratch), str(capture)],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )


def test_candidate_is_fixed_typed_and_round_trips_offline():
    text = candidate()
    assert hashlib.sha256(text.encode("ascii")).hexdigest() == preflight.CANDIDATE_SHA256
    assert len(require_valid(text).commands) == 15
    model = parse("vyos", text)
    assert parse("vyos", translate("vyos", model)) == model
    assert run_preflight().returncode == 0


def test_preflight_rejects_candidate_drift(tmp_path: Path):
    changed = tmp_path / "candidate.set"
    changed.write_text(candidate() + "set protocols bgp system-as 64513\n", encoding="ascii")
    assert run_preflight(changed).returncode != 0


def test_phase_is_opt_in_and_isolated_from_external_networks():
    wrapper = SHELL_RUNNER.read_text(encoding="utf-8")
    container_shell = CONTAINER_SHELL.read_text(encoding="utf-8")
    container = CONTAINER.read_text(encoding="utf-8")
    runner = RUNNER.read_text(encoding="utf-8")
    assert "bgpedge)" in wrapper and "bgpedge/preflight.py" in wrapper
    assert "vyos-bgpedge/" in wrapper
    assert "|bgpedge|" in container_shell
    assert '"bgpedge"' in container and '"bgpedge/candidate.set"' in container
    assert '"--network",\n            "none"' in container
    assert "--cpus" in container and "--memory-swap" in container
    assert "bgpedge" in runner
    assert "ROSETTA_BGPEDGE_INITIAL_START" not in runner
    assert 'send_log "\\nROSETTA_[string toupper $phase]_INITIAL_START\\n"' in runner
    assert "set protocols bgp neighbor 192.0.2." in candidate()
    assert "run show bgp" not in candidate().lower()


def test_sanitizer_preserves_actual_readback_order_and_exports_no_identity(tmp_path: Path):
    original = candidate().splitlines()
    reordered = (original[8], *original[:8], *original[9:])
    raw = raw_readback(extra=())
    marker = sanitize.READBACK_START
    before, after = raw.split(marker, 1)
    for line in original:
        after = after.replace(line + "\n", "", 1)
    after = after.replace(
        "show configuration commands\n",
        "show configuration commands\n" + "\n".join(reordered) + "\n",
        1,
    )
    scratch, capture = setup(tmp_path, before + marker + after)
    result = run_sanitizer(scratch, capture)
    assert result.returncode == 0, result.stderr
    assert not (scratch / "bgpedge.raw.txt").exists()
    assert (capture / "candidate.set").read_text(encoding="ascii") == candidate()
    readback = (capture / "running-readback.set").read_text(encoding="ascii").splitlines()
    assert readback == list(reordered)
    exported = "".join(path.read_text(errors="ignore") for path in capture.iterdir())
    assert HWID not in exported
    provenance = json.loads((capture / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["phase"] == "bgpedge"
    assert provenance["candidate_statement_count"] == 15
    assert provenance["readback_statement_count"] == 15
    assert provenance["commit_readback_confirmed"] is True
    assert provenance["hardware_identity_exported"] is False
    assert provenance["bgp_session_asserted"] is False
    assert provenance["route_installation_asserted"] is False
    assert provenance["forwarding_asserted"] is False
    assert provenance["test_traffic_injected"] is False
    assert provenance["configuration_installed"] is False
    assert provenance["container_limits"]["network"] == "none"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"initial": ()},
        {"initial": ("set interfaces ethernet eth0 address 192.0.2.99/24",)},
        {
            "initial": (
                f"set interfaces ethernet eth0 hw-id {HWID}",
                "set protocols bgp system-as 64500",
            )
        },
        {"final": ("set interfaces ethernet eth0 hw-id 02:00:00:00:00:72",)},
        {"version": "VyOS 2026.12.23-0014-rolling"},
        {
            "missing": "set protocols bgp address-family ipv4-unicast redistribute static route-map DOC-IN"
        },
        {"extra": ("set protocols bgp address-family ipv4-unicast redistribute connected",)},
        {"duplicate": "set protocols bgp system-as 64512"},
        {"markers": ("BAD", sanitize.INITIAL_END, sanitize.READBACK_START, sanitize.READBACK_END)},
    ],
)
def test_sanitizer_rejects_drift_wrong_release_and_unclean_ethernet_boot(tmp_path: Path, kwargs):
    scratch, capture = setup(tmp_path, raw_readback(**kwargs))
    assert run_sanitizer(scratch, capture).returncode != 0
    assert not capture.exists()


@pytest.mark.parametrize(
    "extra",
    [
        "set service https api keys id lab key SECRET-CANARY",
        "set interfaces ethernet eth1 address 198.51.100.2/24",
    ],
)
def test_sanitizer_rejects_unexpected_or_secret_bearing_configuration(tmp_path: Path, extra: str):
    scratch, capture = setup(tmp_path, raw_readback(extra=(extra,)))
    assert run_sanitizer(scratch, capture).returncode != 0
    assert not capture.exists()


@pytest.mark.parametrize("warning", [True, False])
def test_commit_warning_is_separate_from_readback_success(tmp_path, warning):
    raw = raw_readback()
    if warning:
        raw = raw.replace(
            "vyos@lab# commit\n",
            "vyos@lab# commit\nWARNING: BGP neighbor 192.0.2.2 requires address-family\n",
        )
    scratch, capture = setup(tmp_path, raw)
    assert run_sanitizer(scratch, capture).returncode == 0
    provenance = json.loads((capture / "provenance.json").read_text())
    assert provenance["member_address_family_warning"] is warning
    assert provenance["commit_readback_confirmed"] is True
