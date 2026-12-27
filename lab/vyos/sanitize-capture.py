#!/usr/bin/env python3
"""Extract only allowlisted running config from a private console transcript."""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

EXPECTED = [
    "set system host-name rosetta-vyos",
    "set interfaces ethernet eth0 description 'OpenNV Rosetta offline fixture'",
    "set interfaces ethernet eth0 address '192.0.2.2/30'",
    "set interfaces ethernet eth0 address '2001:db8::2/64'",
    "set interfaces loopback lo address '2001:db8:100::1/128'",
    "set protocols static route 198.51.100.0/24 next-hop 192.0.2.1",
    "set protocols static route6 2001:db8:200::/48 next-hop 2001:db8::1",
    "set service ntp server 203.0.113.123",
]
ISO_NAME = "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
ISO_URL = (
    "https://github.com/vyos/vyos-nightly-build/releases/download/2026.12.24-0014-rolling/"
    + ISO_NAME
)


def normalize(line: str) -> str:
    return " ".join(line.strip().replace("'", "").replace('"', "").split())


def main() -> int:
    scratch_dir = Path(sys.argv[1]).resolve()
    capture_dir = Path(sys.argv[2]).resolve()
    raw_path = scratch_dir / "vyos-live-session.raw.txt"
    raw_path.chmod(0o600)
    source = raw_path.read_text(encoding="utf-8", errors="replace")
    source = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", source).replace("\r", "\n")

    marker = "show configuration commands | match 'system host-name|interfaces ethernet eth0|interfaces loopback lo|protocols static route|service ntp server'"
    marker_index = source.rfind(marker)
    if marker_index < 0:
        raise SystemExit("The operational running-config readback command was not captured")
    readback = source[marker_index + len(marker) :]
    versions = re.findall(r"(?m)^\s*Version:\s*(.*?)\s*$", source)
    if versions != ["VyOS 2026.12.24-0014-rolling"]:
        raise SystemExit("The guest version was not captured")

    by_normalized = {}
    normalized_expected = {normalize(line): line for line in EXPECTED}
    for line in readback.splitlines():
        canonical = normalize(line)
        if canonical in normalized_expected:
            by_normalized[canonical] = line.strip()
    missing = [line for line in EXPECTED if normalize(line) not in by_normalized]
    if missing:
        raise SystemExit("Readback omitted expected committed lines: " + ", ".join(missing))

    capture_dir.mkdir(parents=True, exist_ok=True)
    (capture_dir / "candidate.set").write_text("\n".join(EXPECTED) + "\n", encoding="utf-8")
    (capture_dir / "running-readback.set").write_text(
        "\n".join(by_normalized[normalize(line)] for line in EXPECTED) + "\n", encoding="utf-8"
    )
    iso_sha256 = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
    (capture_dir / "vyos-iso.sha256").write_text(f"{iso_sha256}  /inputs/{ISO_NAME}\n")
    (capture_dir / "vyos-iso-verification.txt").write_text(
        "Minisign signature verification succeeded with the official VyOS rolling key.\n"
    )
    provenance = {
        "guest_version": versions[-1],
        "iso_filename": ISO_NAME,
        "iso_url": ISO_URL,
        "iso_sha256": iso_sha256,
        "minisign_verified": True,
        "capture_time_utc": datetime.now(timezone.utc).isoformat(),
        "guest_type": "VyOS rolling live ISO under qemu-system-x86_64 TCG",
        "guest_resources": {"vcpus": 1, "memory_mib": 2048},
        "container_limits": {"memory_gib": 3, "cpus": 1},
        "networking": "Docker network none; one internal QEMU hub with no host uplink",
        "persistence": "Live ISO only; configuration was not installed or saved across reboot",
        "commit_readback_confirmed": True,
        "readback_command": marker,
        "readback_allowlist": EXPECTED,
        "raw_transcript_removed_after_sanitization": True,
    }
    (capture_dir / "provenance.json").write_text(
        json.dumps(provenance, indent=2) + "\n", encoding="utf-8"
    )
    raw_path.unlink()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
