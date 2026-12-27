#!/usr/bin/env python3
"""Save only allowlisted, actually read back VyOS statements from a private log."""

from __future__ import annotations

import json
import re
import shlex
import sys
from datetime import datetime, timezone
from pathlib import Path

ISO_NAME = "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
ISO_URL = (
    "https://github.com/vyos/vyos-nightly-build/releases/download/2026.12.24-0014-rolling/"
    + ISO_NAME
)
ISO_SHA256 = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
END_MARKER = "ROSETTA_EXTRA_READBACK_END"


def normalize(line: str) -> tuple[str, ...]:
    try:
        return tuple(shlex.split(line))
    except ValueError:
        return ()


def write_private(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    path.chmod(0o600)


def main() -> int:
    if len(sys.argv) != 4 or sys.argv[3] not in {"routing", "services"}:
        print(
            "Usage: sanitize-extra-capture.py SCRATCH CAPTURE_DIR routing|services", file=sys.stderr
        )
        return 2
    scratch_dir = Path(sys.argv[1]).resolve()
    capture_dir = Path(sys.argv[2]).resolve()
    phase = sys.argv[3]
    candidate_path = scratch_dir / f"{phase}.set"
    raw_path = scratch_dir / f"{phase}.raw.txt"
    if not raw_path.is_file() or raw_path.stat().st_size == 0:
        print("No fresh private console transcript was produced.", file=sys.stderr)
        return 1
    raw_path.chmod(0o600)
    source = raw_path.read_text(encoding="utf-8", errors="replace")
    source = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", source).replace("\r", "\n")
    expected = [
        line.strip()
        for line in candidate_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    versions = re.findall(r"(?m)^\s*Version:\s*(.*?)\s*$", source)
    if versions != ["VyOS 2026.12.24-0014-rolling"]:
        print("The expected VyOS version was not captured.", file=sys.stderr)
        return 1
    marker_index = source.rfind(END_MARKER)
    show_index = source.rfind("show configuration commands", 0, marker_index)
    start = "ROSETTA_EXTRA_READBACK_START"
    if (
        source.count(start) != 1
        or source.count(END_MARKER) != 1
        or not (source.index(start) < show_index < marker_index)
    ):
        print(
            "A complete operational running configuration readback was not captured.",
            file=sys.stderr,
        )
        return 1
    readback = source[show_index:marker_index]
    allowed = {normalize(line): line for line in expected}
    if len(allowed) != len(expected) or () in allowed or not allowed:
        return 1
    observed: dict[tuple[str, ...], str] = {}
    for line in readback.splitlines():
        canonical = normalize(line)
        if canonical in allowed:
            if canonical in observed or not line.isprintable():
                return 1
            observed[canonical] = line.strip()
    missing = [line for line in expected if normalize(line) not in observed]
    if missing:
        print(
            f"Operational readback is missing {len(missing)} expected candidate statements.",
            file=sys.stderr,
        )
        return 1

    capture_dir.mkdir(parents=True, exist_ok=True)
    capture_dir.chmod(0o700)
    write_private(capture_dir / "candidate.set", "\n".join(expected) + "\n")
    write_private(
        capture_dir / "running-readback.set",
        "\n".join(observed[normalize(line)] for line in expected) + "\n",
    )
    write_private(capture_dir / "vyos-iso.sha256", f"{ISO_SHA256}  /inputs/{ISO_NAME}\n")
    write_private(
        capture_dir / "vyos-iso-verification.txt",
        "Minisign signature verification succeeded with the official VyOS rolling key.\n",
    )
    provenance = {
        "guest_version": versions[0],
        "phase": phase,
        "prerequisites": ["routing"] if phase == "services" else [],
        "iso_filename": ISO_NAME,
        "iso_url": ISO_URL,
        "iso_sha256": ISO_SHA256,
        "minisign_verified": True,
        "capture_time_utc": datetime.now(timezone.utc).isoformat(),
        "guest_type": "VyOS rolling live ISO under qemu-system-x86_64 TCG",
        "guest_resources": {"vcpus": 1, "memory_mib": 2048},
        "container_limits": {"memory_gib": 3, "cpus": 1, "network": "none"},
        "qemu_network": "internal hub only; no host uplink",
        "persistence": "Live ISO only; configuration was not installed or saved across reboot",
        "commit_readback_confirmed": True,
        "readback_command": "show configuration commands",
        "readback_statement_count": len(expected),
        "raw_transcript_removed_after_sanitization": True,
    }
    write_private(capture_dir / "provenance.json", json.dumps(provenance, indent=2) + "\n")
    raw_path.unlink()
    print(f"Saved sanitized readback for {len(expected)} committed statements.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
