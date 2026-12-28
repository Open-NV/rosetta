#!/usr/bin/env python3
"""Export only fixed non-secret AAA candidate/readback evidence."""

from __future__ import annotations

import json
import os
import re
import shlex
import sys
from datetime import datetime, timezone
from pathlib import Path

from validate import PLANS, validate

ISO_NAME = "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
ISO_SHA256 = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
INITIAL_START = "ROSETTA_AAA_INITIAL_START"
INITIAL_END = "ROSETTA_AAA_INITIAL_END"
READBACK_START = "ROSETTA_AAA_READBACK_START"
READBACK_END = "ROSETTA_AAA_READBACK_END"


def _body(source: str, start: str, end: str) -> list[str]:
    if source.count(start) != 1 or source.count(end) != 1:
        raise ValueError("bad markers")
    first, last = source.index(start), source.index(end)
    if first >= last:
        raise ValueError("bad marker order")
    return source[first + len(start) : last].splitlines()


def _config_lines(rows: list[str]) -> list[tuple[str, ...]]:
    result: list[tuple[str, ...]] = []
    for row in rows:
        stripped = row.strip()
        if not stripped.startswith("set "):
            continue
        try:
            tokens = tuple(shlex.split(stripped))
        except ValueError as exc:
            raise ValueError("malformed readback") from exc
        if not tokens or tokens[0] != "set":
            continue
        lowered = " ".join(tokens).lower()
        if any(word in lowered for word in (" key ", "secret", "password", "username")):
            raise ValueError("credential-shaped readback")
        if tokens[:3] == ("set", "system", "login") or tokens[:4] == (
            "set",
            "interfaces",
            "ethernet",
            "eth0",
        ):
            result.append(tokens)
        else:
            raise ValueError("unexpected configuration line")
    return result


def _write_private(path: Path, content: str) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(content)


def sanitize(scratch: Path, capture: Path, phase: str = "aaa") -> None:
    candidate, digest, _ = PLANS[phase]
    expected_lines = validate(candidate, phase)
    candidate_path = scratch / f"{phase}.set"
    raw_path = scratch / f"{phase}.raw.txt"
    if not candidate_path.is_file() or candidate_path.read_bytes() != candidate.read_bytes():
        raise ValueError("scratch candidate differs")
    if not raw_path.is_file() or raw_path.stat().st_size == 0:
        raise ValueError("capture input missing")
    if capture.exists() and (not capture.is_dir() or any(capture.iterdir())):
        raise ValueError("capture output is not empty")
    source = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", raw_path.read_text(encoding="utf-8"))
    if re.findall(r"(?m)^[ \t]*Version:[ \t]*(.*?)[ \t]*$", source) != [
        "VyOS 2026.12.24-0014-rolling"
    ]:
        raise ValueError("unexpected image version")
    if not source.index(INITIAL_END) < source.index(READBACK_START):
        raise ValueError("bad marker sequence")
    initial = _config_lines(_body(source, INITIAL_START, INITIAL_END))
    readback = _config_lines(_body(source, READBACK_START, READBACK_END))
    expected = {tuple(shlex.split(line)) for line in expected_lines}
    final_set = set(readback)
    if initial:
        raise ValueError("unexpected initial scoped state")
    if len(readback) != len(final_set) or final_set != expected:
        raise ValueError("incomplete or unexpected AAA readback")
    if capture.exists():
        capture.chmod(0o700)
    else:
        capture.mkdir(mode=0o700, parents=True, exist_ok=False)
    try:
        _write_private(capture / "candidate.set", "\n".join(expected_lines) + "\n")
        observed_lines = [shlex.join(tokens) for tokens in readback]
        _write_private(capture / "running-readback.set", "\n".join(observed_lines) + "\n")
        provenance = {
            "phase": phase,
            "captured_at_utc": datetime.now(timezone.utc).isoformat(),
            "image": ISO_NAME,
            "iso_sha256": ISO_SHA256,
            "candidate_sha256": digest,
            "readback_statement_count": len(readback),
            "readback_scope": "Fixed Ethernet reference and allowlisted non-key login controls/endpoints",
            "endpoint_key_values_recorded": False,
            "login_attempted": False,
        }
        _write_private(
            capture / "provenance.json",
            json.dumps(provenance, indent=2, sort_keys=True) + "\n",
        )
    except Exception:
        for child in capture.iterdir():
            child.unlink(missing_ok=True)
        capture.rmdir()
        raise
    raw_path.unlink()


def main() -> int:
    if len(sys.argv) not in (3, 4):
        print("Usage: sanitize.py SCRATCH CAPTURE [PHASE]", file=sys.stderr)
        return 2
    try:
        sanitize(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3] if len(sys.argv) == 4 else "aaa")
    except Exception:
        print(
            "AAA capture was not exported; inspect only the private scratch state.", file=sys.stderr
        )
        return 1
    print("Verified allowlisted VyOS AAA readback.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
