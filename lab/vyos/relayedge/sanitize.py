#!/usr/bin/env python3
"""Export only the exact DHCP relay readback and bounded provenance."""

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
INITIAL_START = "ROSETTA_RELAYEDGE_INITIAL_START"
INITIAL_END = "ROSETTA_RELAYEDGE_INITIAL_END"
READBACK_START = "ROSETTA_RELAYEDGE_READBACK_START"
READBACK_END = "ROSETTA_RELAYEDGE_READBACK_END"
HW_ID = re.compile(r"(?i:[0-9a-f]{2}(?::[0-9a-f]{2}){5})")


def tokens(line: str) -> tuple[str, ...]:
    try:
        return tuple(shlex.split(line))
    except ValueError:
        return ()


def write_private(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    path.chmod(0o600)


def baseline(
    lines: list[str], *, addressed: frozenset[str] = frozenset()
) -> list[tuple[str, ...]] | None:
    """Compare defaults, allowing an empty parent to become an exact address child."""
    found: set[str] = set()
    commands = []
    ethernet = ("set", "interfaces", "ethernet")
    for line in lines:
        if not line.strip().startswith("set "):
            continue
        item = tokens(line)
        if not item or item[:3] in {
            ("set", "service", name) for name in ("dhcp-relay", "dhcpv6-relay")
        }:
            return None
        if item[:3] == ethernet:
            if len(item) not in {4, 6} or item[3] not in {"eth0", "eth1"} or item[3] in found:
                return None
            if len(item) == 6 and (item[4] != "hw-id" or not HW_ID.fullmatch(item[5])):
                return None
            found.add(item[3])
        commands.append(item)
    # VyOS prints bare parents only while empty. Never infer a hardware ID.
    for name in addressed - found:
        commands.append((*ethernet, name))
    return sorted(commands) if found | addressed == {"eth0", "eth1"} else None


def fail(message: str) -> int:
    print(message, file=sys.stderr)
    return 1


def sanitize(scratch: Path, capture: Path, phase: str = "relayedge") -> int:
    if phase == "relayedge":
        commands, check, digest = EXPECTED, validate, CANDIDATE_SHA256
        scope = "DHCPv4 relay listen/upstream interfaces, server and relay-agent packet policy"
    elif phase == "relaydual":
        from lab.vyos.relaydual import preflight as dual

        commands, check, digest = dual.EXPECTED, dual.validate, dual.CANDIDATE_SHA256
        scope = "Two dual-stack Ethernet ports, DHCPv4 server pair, DHCPv6 relay addresses, hop limits and interface ID"
    else:
        return fail("Unknown DHCP relay phase.")
    prefix = "ROSETTA_" + phase.upper()
    markers = tuple(
        prefix + "_" + name
        for name in ("INITIAL_START", "INITIAL_END", "READBACK_START", "READBACK_END")
    )

    candidate_path = scratch / f"{phase}.set"
    raw_path = scratch / f"{phase}.raw.txt"
    fixed_candidate = Path(__file__).parent.parent / phase / "candidate.set"
    if not candidate_path.is_file() or candidate_path.read_bytes() != fixed_candidate.read_bytes():
        return fail("Private DHCP relay candidate differs from its fixed input.")
    try:
        check(candidate_path)
    except Exception:
        return fail("Private DHCP relay candidate failed pinned preflight.")
    if not raw_path.is_file() or not 0 < raw_path.stat().st_size <= 1_000_000:
        return fail("No bounded fresh DHCP relay transcript was produced.")
    captured_at = datetime.fromtimestamp(raw_path.stat().st_mtime, timezone.utc)
    raw_path.chmod(0o600)
    source = re.sub(
        r"\x1b\[[0-?]*[ -/]*[@-~]", "", raw_path.read_text(encoding="utf-8", errors="replace")
    ).replace("\r", "\n")
    if any(source.count(marker) != 1 for marker in markers):
        return fail("Initial and final DHCP relay readback markers are incomplete.")
    initial_start, initial_end = source.index(markers[0]), source.index(markers[1])
    readback_start, readback_end = source.index(markers[2]), source.index(markers[3])
    initial_show = source.find("show configuration commands", initial_start, initial_end)
    final_show = source.find("show configuration commands", readback_start, readback_end)
    if not (
        initial_start < initial_show < initial_end < readback_start < final_show < readback_end
    ):
        return fail("DHCP relay readbacks are incomplete or out of order.")
    if re.findall(r"(?m)^\s*Version:\s*(.*?)\s*$", source) != [VERSION]:
        return fail("The exact expected VyOS release was not captured.")

    session = source[initial_end:readback_start]
    position = 0
    for command in (*commands, "commit", "run show version", "exit"):
        echoes = list(re.finditer(r"(?m)^[^\n]*#[ \t]*" + re.escape(command) + r"[ \t]*$", session))
        if len(echoes) != 1 or echoes[0].start() < position:
            return fail("Missing, repeated, or unordered DHCP relay configuration command.")
        position = echoes[0].end()

    initial = baseline(source[initial_show:initial_end].splitlines())
    if initial is None:
        return fail("Initial guest did not expose exactly eth0 and eth1.")
    expected = {tokens(line) for line in commands}
    observed: set[tuple[str, ...]] = set()
    defaults: list[str] = []
    readback: list[str] = []
    for line in source[final_show:readback_end].splitlines():
        if not line.strip().startswith("set "):
            continue
        item = tokens(line)
        if not item:
            return fail("Unparseable DHCP relay configuration readback.")
        if item in expected:
            if item in observed or not re.fullmatch(r"[A-Za-z0-9:./' -]+", line.strip()):
                return fail("Duplicate or unexpected quoting in DHCP relay readback.")
            observed.add(item)
            readback.append(line.strip())
        else:
            defaults.append(line)
    addressed = frozenset(
        row[3]
        for row in observed
        if row[:3] == ("set", "interfaces", "ethernet") and row[4] == "address"
    )
    if observed != expected or baseline(defaults, addressed=addressed) != initial:
        return fail("Exact DHCP relay candidate or physical interface identity was not confirmed.")

    capture.mkdir(parents=True, exist_ok=True)
    capture.chmod(0o700)
    write_private(capture / "candidate.set", "\n".join(commands) + "\n")
    write_private(capture / "running-readback.set", "\n".join(readback) + "\n")
    write_private(
        capture / "provenance.json",
        json.dumps(
            {
                "phase": phase,
                "guest_version": VERSION,
                "candidate_sha256": digest,
                "iso_sha256": ISO_SHA256,
                "capture_time_utc": captured_at.isoformat(),
                "readback_scope": scope,
                "candidate_statement_count": len(commands),
                "readback_statement_count": len(observed),
                "commit_readback_confirmed": True,
                "hardware_identity_exported": False,
                "forwarding_asserted": False,
                "traffic_generated": False,
                "configuration_installed": False,
                "raw_transcript_removed_after_sanitization": True,
            },
            indent=2,
        )
        + "\n",
    )
    raw_path.unlink()
    return 0


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: sanitize.py SCRATCH CAPTURE_DIR", file=sys.stderr)
        return 2
    return sanitize(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())


if __name__ == "__main__":
    raise SystemExit(main())
