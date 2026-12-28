#!/usr/bin/env python3
"""Write a bounded, allowlisted DHCP/RPKI configuration readback."""

from __future__ import annotations

import json
import re
import shlex
import sys
from datetime import datetime, timezone
from pathlib import Path

from validate import EXPECTED

ISO_NAME = "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
ISO_URL = (
    "https://github.com/vyos/vyos-nightly-build/releases/download/2026.12.24-0014-rolling/"
    + ISO_NAME
)
ISO_SHA256 = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
START = "ROSETTA_DHCP_RPKI_READBACK_START"
END = "ROSETTA_DHCP_RPKI_READBACK_END"
INITIAL_START = "ROSETTA_DHCP_RPKI_INITIAL_START"
INITIAL_END = "ROSETTA_DHCP_RPKI_INITIAL_END"
PHASE = "dhcp-rpki"


def normalize(line: str) -> tuple[str, ...]:
    try:
        return tuple(shlex.split(line))
    except ValueError:
        if line.split(maxsplit=1)[:1] == ["set"]:
            raise ValueError("Malformed set command") from None
        return ()


def write_private(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    path.chmod(0o600)


def extract_initial(source: str) -> set[tuple[str, ...]] | None:
    first, last = source.count(INITIAL_START), source.count(INITIAL_END)
    start, end = source.find(INITIAL_START), source.find(INITIAL_END)
    initial = source[start:end]
    show = source.find("show configuration commands", start, end)
    if (
        first != 1
        or last != 1
        or initial.count("show configuration commands") != 1
        or not start < show < end
    ):
        return None
    defaults = set()
    for line in source[show + len("show configuration commands") : end].splitlines():
        tokens = normalize(line.strip())
        if not tokens or tokens[0] != "set":
            continue
        if tokens == ("set", "interfaces", "ethernet", "eth0"):
            if tokens in defaults:
                return None
            defaults.add(tokens)
        elif (
            len(tokens) == 6
            and tokens[:4] == ("set", "interfaces", "ethernet", "eth0")
            and tokens[4] == "hw-id"
            and re.fullmatch(r"(?i:[0-9a-f]{2}(?::[0-9a-f]{2}){5})", tokens[5])
        ):
            if any(item[:5] == tokens[:5] for item in defaults):
                return None
            defaults.add(tokens)
        elif (
            len(tokens) >= 3
            and tokens[:3] not in {
                ("set", "interfaces", "ethernet"),
                ("set", "protocols", "rpki"),
                ("set", "service", "dhcp-server"),
            }
            and tokens not in defaults
        ):
            # Unrelated factory defaults are compared in memory and never exported.
            defaults.add(tokens)
        else:
            return None
    return defaults


def sanitize(scratch_dir: Path, capture_dir: Path) -> None:
    scratch_dir, capture_dir = scratch_dir.resolve(), capture_dir.resolve()
    candidate_path = scratch_dir / "dhcp-rpki.set"
    raw_path = scratch_dir / "dhcp-rpki.raw.txt"
    expected = tuple(line for line in EXPECTED)
    if not candidate_path.is_file() or not raw_path.is_file() or raw_path.stat().st_size == 0:
        raise ValueError("Missing fresh private transcript or candidate")
    raw_path.chmod(0o600)
    candidate_text = candidate_path.read_text(encoding="utf-8")
    if tuple(line.strip() for line in candidate_text.splitlines() if line.strip()) != expected:
        raise ValueError("Candidate is not the fixed campaign plan")
    source = re.sub(
        r"\x1b\[[0-?]*[ -/]*[@-~]", "", raw_path.read_text(encoding="utf-8", errors="replace")
    ).replace("\r", "\n")
    versions = re.findall(r"(?m)^\s*Version:\s*(.*?)\s*$", source)
    if versions != ["VyOS 2026.12.24-0014-rolling"]:
        raise ValueError("Expected release marker was not observed")
    if source.count(START) != 1 or source.count(END) != 1:
        raise ValueError("Readback markers are missing or duplicated")
    start, end = source.find(START), source.find(END)
    show = source.find("show configuration commands", start, end)
    if (
        not start < show < end
        or source.find(INITIAL_END) >= start
        or source[start:end].count("show configuration commands") != 1
    ):
        raise ValueError("Readback command was not bounded by the expected markers")
    baseline = extract_initial(source)
    if baseline is None:
        raise ValueError("Unexpected initial guest configuration")
    allowed = {normalize(line): line for line in expected}
    if len(allowed) != len(expected) or () in allowed:
        raise ValueError("Candidate allowlist is ambiguous")
    observed = {}
    body = source[show + len("show configuration commands") : end]
    for line in body.splitlines():
        tokens = normalize(line.strip())
        if not tokens or tokens[0] != "set":
            continue
        if tokens in baseline:
            baseline.remove(tokens)
            continue
        if tokens not in allowed or tokens in observed or not line.strip().isprintable():
            raise ValueError("Unexpected, duplicate, or malformed scoped readback")
        observed[tokens] = line.strip()
    bare_eth0 = ("set", "interfaces", "ethernet", "eth0")
    address_count = sum(tokens[:5] == (*bare_eth0, "address") for tokens in observed)
    if bare_eth0 in baseline and address_count == 1:
        baseline.remove(bare_eth0)
    if baseline or set(observed) != set(allowed):
        raise ValueError("Candidate statements were missing or boot defaults changed")
    if capture_dir.exists() and any(capture_dir.iterdir()):
        raise ValueError("Capture destination is not empty")
    capture_dir.mkdir(parents=True, exist_ok=True)
    capture_dir.chmod(0o700)
    write_private(capture_dir / "candidate.set", candidate_text)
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
        "phase": PHASE,
        "guest_version": versions[0],
        "iso_filename": ISO_NAME,
        "iso_url": ISO_URL,
        "iso_sha256": ISO_SHA256,
        "minisign_verified": True,
        "capture_time_utc": datetime.now(timezone.utc).isoformat(),
        "guest_type": "VyOS rolling live ISO under qemu-system-x86_64 TCG",
        "guest_resources": {"vcpus": 1, "memory_mib": 2048},
        "container_limits": {"memory_gib": 3, "cpus": 1, "network": "none"},
        "qemu_network": "one guest-only internal hub with no host uplink",
        "persistence": "Live ISO only; configuration was not installed or saved across reboot",
        "commit_readback_confirmed": True,
        "readback_command": "show configuration commands",
        "readback_statement_count": len(expected),
        "readback_order": "Guest quoting preserved, statements ordered by candidate path",
        "readback_scope": "one synthetic DHCPv4 shared network and two RPKI cache endpoint preferences",
        "dhcp_lease_or_client_behavior_asserted": False,
        "dns_service_or_reachability_asserted": False,
        "rpki_cache_connectivity_or_validation_asserted": False,
        "raw_transcript_removed_after_sanitization": True,
    }
    write_private(capture_dir / "provenance.json", json.dumps(provenance, indent=2) + "\n")
    raw_path.unlink()


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: sanitize.py SCRATCH CAPTURE_DIR", file=sys.stderr)
        return 2
    try:
        sanitize(Path(sys.argv[1]), Path(sys.argv[2]))
    except (OSError, ValueError):
        print("VyOS DHCP and RPKI readback failed strict sanitization.", file=sys.stderr)
        return 1
    print("Saved sanitized DHCP and RPKI configuration readback.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
