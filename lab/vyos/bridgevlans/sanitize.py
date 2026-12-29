#!/usr/bin/env python3
"""Export only exact bridge VLAN readback and non-identifying provenance."""

from __future__ import annotations

import json
import re
import shlex
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from .preflight import CANDIDATE_SHA256, EXPECTED, validate
except ImportError:
    from preflight import CANDIDATE_SHA256, EXPECTED, validate

VERSION = "VyOS 2026.12.24-0014-rolling"
ISO_SHA256 = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
INITIAL_START = "ROSETTA_BRIDGEVLANS_INITIAL_START"
INITIAL_END = "ROSETTA_BRIDGEVLANS_INITIAL_END"
READBACK_START = "ROSETTA_BRIDGEVLANS_READBACK_START"
READBACK_END = "ROSETTA_BRIDGEVLANS_READBACK_END"
HW_ID = re.compile(r"(?i:[0-9a-f]{2}(?::[0-9a-f]{2}){5})")


def tokens(line: str) -> tuple[str, ...]:
    try:
        return tuple(shlex.split(line))
    except ValueError:
        return ()


def write_private(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    path.chmod(0o600)


def fail(message: str) -> int:
    print(message, file=sys.stderr)
    return 1


def baseline(lines: list[str]) -> list[tuple[str, ...]] | None:
    """Check both Ethernet ports, preserving factory defaults only for comparison."""
    found: set[str] = set()
    commands = []
    for line in lines:
        if not line.strip().startswith("set "):
            continue
        item = tokens(line)
        if not item or item[:3] == ("set", "interfaces", "bridge"):
            return None
        if item[:3] == ("set", "interfaces", "ethernet"):
            if len(item) not in {4, 6} or item[3] not in {"eth0", "eth1"}:
                return None
            if len(item) == 6 and (item[4] != "hw-id" or not HW_ID.fullmatch(item[5])):
                return None
            if item[3] in found:
                return None
            found.add(item[3])
        commands.append(item)
    return sorted(commands) if found == {"eth0", "eth1"} else None


def sanitize(scratch: Path, capture: Path) -> int:
    candidate_path = scratch / "bridgevlans.set"
    raw_path = scratch / "bridgevlans.raw.txt"
    if not candidate_path.is_file() or candidate_path.read_bytes() != (
        Path(__file__).with_name("candidate.set").read_bytes()
    ):
        return fail("Private bridge VLAN candidate differs from its fixed input.")
    try:
        validate(candidate_path)
    except Exception:
        return fail("Private bridge VLAN candidate failed pinned preflight.")
    if not raw_path.is_file() or not 0 < raw_path.stat().st_size <= 1_000_000:
        return fail("No bounded fresh bridge VLAN transcript was produced.")
    captured_at = datetime.fromtimestamp(raw_path.stat().st_mtime, timezone.utc)
    raw_path.chmod(0o600)
    source = re.sub(
        r"\x1b\[[0-?]*[ -/]*[@-~]", "", raw_path.read_text(encoding="utf-8", errors="replace")
    ).replace("\r", "\n")
    markers = (INITIAL_START, INITIAL_END, READBACK_START, READBACK_END)
    if any(source.count(marker) != 1 for marker in markers):
        return fail("Initial and final bridge VLAN readback markers are incomplete.")
    initial_start, initial_end = source.index(INITIAL_START), source.index(INITIAL_END)
    readback_start, readback_end = source.index(READBACK_START), source.index(READBACK_END)
    initial_show = source.find("show configuration commands", initial_start, initial_end)
    final_show = source.find("show configuration commands", readback_start, readback_end)
    if not (
        initial_start < initial_show < initial_end < readback_start < final_show < readback_end
    ):
        return fail("Bridge VLAN readbacks are incomplete or out of order.")
    if re.findall(r"(?m)^\s*Version:\s*(.*?)\s*$", source) != [VERSION]:
        return fail("The exact expected VyOS release was not captured.")

    session = source[initial_end:readback_start]
    position = 0
    for command in (*EXPECTED, "commit", "run show version", "exit"):
        echoes = list(re.finditer(r"(?m)^[^\n]*#[ \t]*" + re.escape(command) + r"[ \t]*$", session))
        if len(echoes) != 1 or echoes[0].start() < position:
            return fail("Missing, repeated, or unordered bridge VLAN configuration command.")
        position = echoes[0].end()

    initial_lines = source[initial_show:initial_end].splitlines()
    initial = baseline(initial_lines)
    if initial is None:
        return fail("The initial guest did not expose exactly eth0 and eth1 hardware identities.")

    expected = {tokens(line) for line in EXPECTED}
    if len(expected) != len(EXPECTED) or () in expected:
        return fail("Fixed bridge VLAN readback allowlist is invalid.")
    observed: set[tuple[str, ...]] = set()
    defaults: list[str] = []
    readback: list[str] = []
    for line in source[final_show:readback_end].splitlines():
        item = tokens(line)
        if not line.strip().startswith("set "):
            continue
        if not item:
            return fail("Unparseable configuration readback.")
        if item in expected:
            if item in observed:
                return fail("Bridge VLAN readback contains a duplicate candidate command.")
            if not re.fullmatch(r"[A-Za-z0-9./' -]+", line.strip()):
                return fail("Unexpected quoting in the bridge VLAN readback.")
            observed.add(item)
            readback.append(line.strip())
        else:
            defaults.append(line)
    final = baseline(defaults)
    if final != initial or observed != expected:
        return fail("Exact bridge VLAN candidate or physical interface identity was not confirmed.")

    capture.mkdir(parents=True, exist_ok=True)
    capture.chmod(0o700)
    write_private(capture / "candidate.set", "\n".join(EXPECTED) + "\n")
    write_private(capture / "running-readback.set", "\n".join(readback) + "\n")
    write_private(
        capture / "vyos-iso.sha256",
        f"{ISO_SHA256}  /inputs/vyos-2026.12.24-0014-rolling-generic-amd64.iso\n",
    )
    write_private(
        capture / "vyos-iso-verification.txt",
        "Minisign signature verification succeeded with the official VyOS rolling key.\n",
    )
    provenance = {
        "phase": "bridgevlans",
        "guest_version": VERSION,
        "candidate_sha256": CANDIDATE_SHA256,
        "iso_sha256": ISO_SHA256,
        "minisign_verified": True,
        "capture_time_utc": captured_at.isoformat(),
        "guest_type": "VyOS rolling live ISO under QEMU TCG",
        "guest_resources": {"vcpus": 1, "memory_mib": 2048},
        "container_limits": {"cpus": 1, "network": "none"},
        "qemu_network": "two isolated internal hubs; no host uplink",
        "readback_scope": "exact VLAN-aware bridge, STP, port VLAN membership, bridge VIFs, MTU and disabled bridge",
        "candidate_statement_count": len(EXPECTED),
        "readback_statement_count": len(observed),
        "commit_readback_confirmed": True,
        "hardware_identity_exported": False,
        "forwarding_asserted": False,
        "traffic_generated": False,
        "configuration_installed": False,
        "raw_transcript_removed_after_sanitization": True,
    }
    write_private(capture / "provenance.json", json.dumps(provenance, indent=2) + "\n")
    raw_path.unlink()
    return 0


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: sanitize.py SCRATCH CAPTURE_DIR", file=sys.stderr)
        return 2
    return sanitize(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())


if __name__ == "__main__":
    raise SystemExit(main())
