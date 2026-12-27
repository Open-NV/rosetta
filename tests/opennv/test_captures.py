"""Replay only sanitized captures. No image, network or Docker access in CI."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import inspect, parse, translate
from opennv_rosetta.vyos_paths import require_valid

CAPTURES = Path(__file__).parents[2] / "fixtures" / "captures"


@pytest.mark.parametrize("filename", ["candidate.set", "running-readback.set"])
def test_vyos_real_guest(filename):
    folder = CAPTURES / "vyos"
    manifest = json.loads((folder / "provenance.json").read_text())
    assert manifest["guest_version"] == "VyOS 2026.12.24-0014-rolling"
    assert manifest["minisign_verified"] is manifest["commit_readback_confirmed"] is True
    assert (
        manifest["iso_sha256"] == "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
    )
    assert (folder / "vyos-iso.sha256").read_text().split()[0] == manifest["iso_sha256"]
    assert manifest["readback_command"].startswith("show configuration commands | match ")
    candidate = (folder / "candidate.set").read_text()
    assert candidate.splitlines() == manifest["readback_allowlist"]
    text = (folder / filename).read_text()
    assert len(require_valid(text).commands) == 8
    expected = json.loads((folder / "expected.json").read_text())
    assert parse("vyos", text) == expected
    rendered = translate("vyos", expected)
    assert require_valid(rendered).valid
    assert parse("vyos", rendered) == expected

    def commands(source):
        return sorted(s.fields for s in inspect("vyos", source).statements)

    assert commands(text) == commands(candidate) == commands(rendered)


@pytest.mark.parametrize("complete", [True, False])
def test_vyos_sanitizer_ignores_command_echoes_and_unrelated_lines(tmp_path, complete):
    import subprocess
    import sys

    folder = CAPTURES / "vyos"
    manifest = json.loads((folder / "provenance.json").read_text())
    shown = (folder / "running-readback.set").read_text().splitlines()
    if not complete:
        shown.pop()
    transcript = tmp_path / "vyos-live-session.raw.txt"
    transcript.write_text(
        (folder / "candidate.set").read_text()
        + "\nVersion: "
        + manifest["guest_version"]
        + "\n"
        + manifest["readback_command"]
        + "\n"
        + "\n".join(shown)
        + "\nset system host-name unrelated-value\n"
    )
    out = tmp_path / "result"
    check = subprocess.run(
        [
            sys.executable,
            str(CAPTURES.parents[1] / "lab/vyos/sanitize-capture.py"),
            str(tmp_path),
            str(out),
        ],
        capture_output=True,
        text=True,
    )
    assert "unrelated-value" not in check.stdout + check.stderr
    if complete:
        assert check.returncode == 0
        assert (out / "running-readback.set").read_text() == (
            folder / "running-readback.set"
        ).read_text()
        assert not transcript.exists()
    else:
        assert check.returncode != 0
        assert not out.exists()
