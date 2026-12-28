from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
AAA = ROOT / "lab/vyos/aaa"
CANDIDATE = AAA / "candidate.set"
VALIDATE = AAA / "validate.py"
SANITIZE = AAA / "sanitize.py"
EXPECT = AAA / "run.exp"
PROJECT_PYTHON = sys.executable


def _candidate() -> list[str]:
    return CANDIDATE.read_text(encoding="ascii").splitlines()


def _raw(
    initial: list[str] | None = None,
    final: list[str] | None = None,
    version: str = "VyOS 2026.12.24-0014-rolling",
) -> str:
    return "\n".join(
        [
            "Version: " + version,
            "ROSETTA_AAA_INITIAL_START",
            *(initial or []),
            "ROSETTA_AAA_INITIAL_END",
            "ROSETTA_AAA_READBACK_START",
            *(_candidate() if final is None else final),
            "ROSETTA_AAA_READBACK_END",
            "",
        ]
    )


def _sanitize(
    tmp_path: Path,
    *,
    initial: list[str] | None = None,
    final: list[str] | None = None,
    raw: str | None = None,
):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    (scratch / "aaa.set").write_bytes(CANDIDATE.read_bytes())
    (scratch / "aaa.raw.txt").write_text(
        _raw(initial, final) if raw is None else raw,
        encoding="utf-8",
    )
    result = subprocess.run(
        [str(PROJECT_PYTHON), str(SANITIZE), str(scratch), str(capture)],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    return result, scratch, capture


def test_candidate_is_sealed_credential_free_and_schema_valid() -> None:
    result = subprocess.run(
        [str(PROJECT_PYTHON), str(VALIDATE), str(CANDIDATE)],
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert result.returncode == 0, result.stderr
    source = CANDIDATE.read_text(encoding="ascii").lower()
    assert "radius" not in source
    assert "key" not in source and "secret" not in source and "password" not in source
    assert "set system login tacacs security-mode mandatory" in source
    assert "set system login tacacs timeout 5" in source
    assert "set system login tacacs source-address 192.0.2.71" in source
    assert "set system login tacacs server 192.0.2.64 disable" in source
    assert len(_candidate()) == 7


def test_runner_keeps_ephemeral_key_out_of_files_and_logs_and_discards_failed_commit() -> None:
    source = EXPECT.read_text(encoding="utf-8")
    assert source.count("od -An -N24 -tx1 /dev/urandom") >= 2
    assert "unset active_key second_key" in source
    assert "discard" in source
    assert "log_file -a -noappend $raw_file" in source
    assert "server 192.0.2.63 key '$active_key'" in source
    assert "server 192.0.2.64 key '$second_key'" in source
    assert "log_file -a $raw_file" in source
    assert 'show configuration commands"' not in source
    assert (
        "show configuration commands | match '^set system login tacacs server 192[.]0[.]2[.]63 port '"
        in source
    )
    assert (
        "show configuration commands | match '^set system login tacacs server 192[.]0[.]2[.]63 key"
        not in source
    )


def test_sanitizer_exports_only_exact_allowlisted_lines(tmp_path: Path) -> None:
    result, scratch, capture = _sanitize(tmp_path)
    assert result.returncode == 0, result.stderr
    assert not (scratch / "aaa.raw.txt").exists()
    assert (capture / "running-readback.set").read_text(encoding="utf-8") == CANDIDATE.read_text(
        encoding="ascii"
    )
    provenance = json.loads((capture / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["readback_statement_count"] == 7
    assert provenance["endpoint_key_values_recorded"] is False
    assert provenance["login_attempted"] is False
    assert set(p.name for p in capture.iterdir()) == {
        "candidate.set",
        "running-readback.set",
        "provenance.json",
    }


def test_sanitizer_preserves_actual_readback_order_and_version_spacing(tmp_path: Path) -> None:
    final = list(reversed(_candidate()))
    result, _, capture = _sanitize(
        tmp_path,
        final=final,
        raw=_raw(final=final, version="VyOS 2026.12.24-0014-rolling").replace(
            "Version: ", "Version:   "
        ),
    )
    assert result.returncode == 0, result.stderr
    assert (capture / "running-readback.set").read_text(encoding="utf-8").splitlines() == final


def test_sanitizer_accepts_launcher_created_empty_private_capture_directory(tmp_path: Path) -> None:
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    capture.mkdir(mode=0o700)
    (scratch / "aaa.set").write_bytes(CANDIDATE.read_bytes())
    (scratch / "aaa.raw.txt").write_text(_raw(), encoding="utf-8")
    result = subprocess.run(
        [str(PROJECT_PYTHON), str(SANITIZE), str(scratch), str(capture)],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert (capture / "provenance.json").is_file()
    assert not (scratch / "aaa.raw.txt").exists()


@pytest.mark.parametrize(
    "mutation",
    [
        "missing",
        "duplicate",
        "unexpected-login",
        "unexpected-eth0",
        "key-leak",
        "wrong-version",
        "bad-marker",
    ],
)
def test_sanitizer_rejects_drift_and_credential_shaped_readback(
    tmp_path: Path, mutation: str
) -> None:
    final = _candidate()
    initial = []
    version = "VyOS 2026.12.24-0014-rolling"
    if mutation == "missing":
        final = final[:-1]
    elif mutation == "duplicate":
        final.append(final[-1])
    elif mutation == "unexpected-login":
        final.append("set system login tacacs source-address 192.0.2.72")
    elif mutation == "unexpected-eth0":
        final.append("set interfaces ethernet eth0 address 198.51.100.2/24")
    elif mutation == "key-leak":
        final.append("set system login tacacs server 192.0.2.63 key hidden")
    elif mutation == "wrong-version":
        version = "VyOS 2026.12.23-0014-rolling"
    raw = _raw(initial=initial, final=final, version=version)
    if mutation == "bad-marker":
        raw = raw.replace("ROSETTA_AAA_READBACK_END", "BAD_END")
    result, scratch, capture = _sanitize(tmp_path, raw=raw)
    assert result.returncode != 0
    assert not capture.exists()
    assert (scratch / "aaa.raw.txt").exists()


def test_sanitizer_rejects_any_initial_scoped_state(tmp_path: Path) -> None:
    result, _, capture = _sanitize(tmp_path, initial=[_candidate()[0]])
    assert result.returncode != 0
    assert not capture.exists()


@pytest.mark.parametrize(
    "mutation",
    [
        "clean",
        "wrong-phase",
        "changed-plan",
        "initial",
        "secret",
        "other",
        "duplicate-version",
        "inverted",
    ],
)
def test_radius_sanitizer_sealed_dual_stack(tmp_path, mutation):
    scratch, capture = tmp_path / "scratch", tmp_path / "export"
    scratch.mkdir()
    source = (AAA / "radius.set").read_text()
    candidate = scratch / "aaa-radius.set"
    candidate.write_text(
        source if mutation != "changed-plan" else source.replace("priority 255", "priority 1")
    )
    lines = source.splitlines()
    assert len(lines) == 11
    assert "tacacs" not in source
    assert " key " not in source
    assert "set system login radius server 2001:db8:71::8 priority 1" in lines
    assert "set system login radius server 192.0.2.68 priority 255" in lines
    if mutation == "secret":
        lines.append("set system login radius server 192.0.2.68 key fake-test-marker")
    if mutation == "other":
        lines.append("set system host-name extraneous")
    # Exercise quotes, terminal controls, CRLF, and noncanonical query ordering.
    lines = [s.replace(" timeout 6", " timeout '6'") for s in reversed(lines)]
    raw = _raw([lines[0]] if mutation == "initial" else [], lines)
    if mutation == "duplicate-version":
        raw = "Version: VyOS other\n" + raw
    if mutation == "inverted":
        a, b = raw.split("ROSETTA_AAA_READBACK_START")
        raw = "ROSETTA_AAA_READBACK_START" + b + a
    transcript = scratch / "aaa-radius.raw.txt"
    transcript.write_text(raw.replace("\n", "\r\n").replace("Version: ", "\x1b[0m  Version:   "))
    phase = "aaa" if mutation == "wrong-phase" else "aaa-radius"
    proc = subprocess.run(
        [sys.executable, str(SANITIZE), str(scratch), str(capture), phase],
        timeout=10,
        capture_output=True,
    )
    assert b"fake-test-marker" not in proc.stdout + proc.stderr
    if mutation == "clean":
        assert proc.returncode == 0
        assert not transcript.exists()
        assert (capture / "running-readback.set").read_text().splitlines() == list(
            reversed(source.splitlines())
        )
        assert (capture / "candidate.set").read_text() == source
        meta = json.loads((capture / "provenance.json").read_text())
        assert meta["phase"] == "aaa-radius" and meta["readback_statement_count"] == 11
        assert meta["login_attempted"] is False and meta["endpoint_key_values_recorded"] is False
    else:
        assert proc.returncode != 0 and not capture.exists()
        assert transcript.exists()


@pytest.mark.parametrize(
    ("phase", "plan"), [("aaa", "candidate.set"), ("aaa-radius", "radius.set")]
)
def test_digest_in_guest_matches_sealed_plan(phase, plan):
    import hashlib

    digest = hashlib.sha256((AAA / plan).read_bytes()).hexdigest()
    assert f"{phase} {{ set digest {digest} }}" in EXPECT.read_text()
    assert digest in VALIDATE.read_text()
    runner = EXPECT.read_text()
    assert runner.index("exec sha256sum") < runner.index("spawn qemu-system")
    before, private = runner.split("\nlog_file\n", 1)
    during, after = private.split("log_file -a $raw_file", 1)
    assert " key " not in before and " key " not in after
    assert during.count(" key '$") == 4 and "log_file" not in during
