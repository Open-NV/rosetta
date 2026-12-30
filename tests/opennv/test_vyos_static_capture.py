"""Signed ISO static path capture, scoped redaction and per-path option fidelity."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, check_device, parse, translate
from opennv_rosetta.vyos_paths import require_valid

REPO = Path(__file__).resolve().parents[2]
FOLDER = REPO / "fixtures/captures/vyos/staticpaths"
LAB = REPO / "lab/vyos"
CANDIDATE = (FOLDER / "candidate.set").read_text(encoding="ascii")
READBACK = (FOLDER / "running-readback.set").read_text(encoding="ascii")


def test_static_path_capture_evidence_and_scope():
    info = json.loads((FOLDER / "provenance.json").read_bytes())
    assert info["removed"] and info["minisign_verified"] and info["commit_readback_confirmed"]
    assert not info["forwarding_asserted"] and not info["bfd_session_state_asserted"]
    assert info["candidate_statement_count"] == info["readback_statement_count"] == 31
    assert not info["known_default_omissions"]
    assert info["guest_resources"]["vcpus"] == 1 and info["container_limits"]["network"] == "none"
    assert info["iso_sha256"] == (FOLDER / "vyos-iso.sha256").read_text().split()[0]
    assert (
        info["artifact_sha256"]["candidate.set"]
        == info["runner_sha256"]["lab/vyos/staticpaths/candidate.set"]
    )
    for name, digest in info["artifact_sha256"].items():
        assert hashlib.sha256((FOLDER / name).read_bytes()).hexdigest() == digest
    assert CANDIDATE == (LAB / "staticpaths/candidate.set").read_text()
    for native in (CANDIDATE, READBACK):
        assert len(require_valid(native).commands) == 31
        model = parse("vyos", native)
        rendered = translate("vyos", model)
        assert sorted(rendered.splitlines()) == sorted(CANDIDATE.splitlines())
    result = check_device("vyos", CANDIDATE, readback=READBACK)
    assert result.comparison == "equivalent-model" and not result.passed_offline_checks
    assert not result.candidate.unresolved and not result.readback.unresolved
    data = model[ROOT]["routing"]
    assert [
        len(data[key]) for key in ("static-route", "vrf-static-route", "vyos-interface-route")
    ] == [9, 3, 2]
    via = {row["next-hop"]: row for row in data["vrf-static-route"]}
    assert (
        via["192.0.2.1"]["vrf"] == "GREEN"
        and via["192.0.2.1"]["vyos-options"]["next-hop-vrf"] == "default"
    )
    assert via["reject"]["vyos-options"] == {"tag": 704}
    assert via["blackhole"]["vyos-options"] == {"tag": 705}
    assert data["vyos-interface-route"][1]["disabled"] is True


@pytest.mark.parametrize(
    "change",
    [
        "none",
        "missing",
        "extra",
        "duplicate",
        "vrf",
        "profile",
        "version",
        "boot",
        "scoped-secret",
        "premature",
    ],
)
def test_readback_sanitizer_is_closed_to_unplanned_values(tmp_path, change):
    scratch = tmp_path / "private"
    scratch.mkdir()
    captured = tmp_path / "out"
    (scratch / "staticpaths.set").write_text(CANDIDATE)
    boot = "set interfaces ethernet eth0\n"
    commands = READBACK
    version = "VyOS 2026.12.24-0014-rolling"
    if change == "missing":
        commands = commands.partition("\n")[2]
    elif change == "extra":
        commands += "set protocols static route 198.51.100.0/24 reject\n"
    elif change == "duplicate":
        commands += commands.splitlines()[0] + "\n"
    elif change == "vrf":
        commands = commands.replace("GREEN", "BLUE")
    elif change == "profile":
        commands = commands.replace("LAB-REMOTE", "LOCAL")
    elif change == "version":
        version = "VyOS 1.4"
    elif change == "boot":
        boot += "set protocols static route 198.51.100.0/24 reject\n"
    elif change == "scoped-secret":
        commands += "set protocols bfd profile EXTRA description PRIVATE_SENTINEL\n"
    marker = "ROSETTA_STATICPATHS_"
    text = (
        f"{marker}INITIAL_START\nshow configuration commands\n{boot}{marker}INITIAL_END\n"
        f"Version: {version}\n{marker}READBACK_START\nshow configuration commands\n"
        f"{commands}set system login user example full-name PRIVATE_SENTINEL\n"
    )
    if change != "premature":
        text += marker + "READBACK_END\n"
    raw = scratch / "staticpaths.raw.txt"
    raw.write_text(text)
    p = subprocess.run(
        [
            sys.executable,
            str(LAB / "sanitize-config-capture.py"),
            str(scratch),
            str(captured),
            "staticpaths",
        ],
        capture_output=True,
        check=False,
    )
    assert b"PRIVATE_SENTINEL" not in p.stdout + p.stderr
    if change == "none":
        assert p.returncode == 0
        assert not raw.exists()
        assert (captured / "running-readback.set").read_text() == READBACK
        assert all(b"PRIVATE_SENTINEL" not in f.read_bytes() for f in captured.iterdir())
    else:
        assert p.returncode != 0
        assert not list(captured.glob("*"))
