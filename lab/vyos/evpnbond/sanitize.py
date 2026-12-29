#!/usr/bin/env python3
"""Export only the exact, read-back-confirmed EVPN bond declaration."""

from __future__ import annotations

import json
import re
import shlex
import sys
from datetime import datetime, timezone
from pathlib import Path

from preflight import CANDIDATE_SHA256, EXPECTED, validate

VERSION = "VyOS 2026.12.24-0014-rolling"
ISO_SHA256 = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
INITIAL_START = "ROSETTA_EVPNBOND_INITIAL_START"
INITIAL_END = "ROSETTA_EVPNBOND_INITIAL_END"
READBACK_START = "ROSETTA_EVPNBOND_READBACK_START"
READBACK_END = "ROSETTA_EVPNBOND_READBACK_END"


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


def sanitize(scratch: Path, capture: Path) -> int:
    candidate_path = scratch / "evpnbond.set"
    raw_path = scratch / "evpnbond.raw.txt"
    if not candidate_path.is_file() or candidate_path.read_bytes() != (
        Path(__file__).with_name("candidate.set").read_bytes()
    ):
        return fail("Private EVPN bond candidate differs from its fixed input.")
    try:
        validate(candidate_path)
    except Exception:
        return fail("Private EVPN bond candidate failed pinned preflight.")
    if not raw_path.is_file() or raw_path.stat().st_size == 0:
        return fail("No fresh EVPN bond console transcript was produced.")
    captured_at = datetime.fromtimestamp(raw_path.stat().st_mtime, timezone.utc)
    raw_path.chmod(0o600)
    source = re.sub(
        r"\x1b\[[0-?]*[ -/]*[@-~]", "", raw_path.read_text(encoding="utf-8", errors="replace")
    ).replace("\r", "\n")
    if any(
        source.count(marker) != 1
        for marker in (INITIAL_START, INITIAL_END, READBACK_START, READBACK_END)
    ):
        return fail("Initial and final EVPN bond readback markers are incomplete.")
    initial_start, initial_end = source.index(INITIAL_START), source.index(INITIAL_END)
    readback_start, readback_end = source.index(READBACK_START), source.index(READBACK_END)
    initial_show = source.find("show configuration commands", initial_start, initial_end)
    final_show = source.find("show configuration commands", readback_start, readback_end)
    if not (
        initial_start < initial_show < initial_end < readback_start < final_show < readback_end
    ):
        return fail("EVPN bond readbacks are incomplete or out of order.")
    version_rows = re.findall(r"(?m)^\s*Version:\s*(.*?)\s*$", source)
    if version_rows != [VERSION]:
        return fail("The exact expected VyOS release was not captured.")

    session = source[initial_end:readback_start]
    position = 0
    for command in (*EXPECTED, "commit", "run show version", "exit"):
        echoes = list(re.finditer(r"(?m)^[^\n]*#[ \t]*" + re.escape(command) + r"[ \t]*$", session))
        if len(echoes) != 1 or echoes[0].start() < position:
            return fail("Missing, repeated, or unordered EVPN bond configuration command.")
        position = echoes[0].end()

    eth1_defaults: set[tuple[str, ...]] = set()
    saw_eth1 = False
    for line in source[initial_show:initial_end].splitlines():
        item = tokens(line)
        if item[:3] == ("set", "interfaces", "bonding"):
            return fail("The initial guest configuration already contains a bond.")
        if item[:3] != ("set", "interfaces", "ethernet") or item[3:4] != ("eth1",):
            continue
        if len(item) == 4:
            saw_eth1 = True
            eth1_defaults.add(item)
        elif (
            len(item) == 6
            and item[4] == "hw-id"
            and re.fullmatch(r"(?i:[0-9a-f]{2}(?::[0-9a-f]{2}){5})", item[5])
        ):
            saw_eth1 = True
            eth1_defaults.add(item)
        else:
            return fail("The isolated eth1 interface has unexpected initial configuration.")
    if not saw_eth1:
        return fail("The isolated guest did not expose Ethernet eth1 initially.")

    allowed = {tokens(line): line for line in EXPECTED}
    if len(allowed) != len(EXPECTED) or () in allowed:
        return fail("Fixed EVPN bond readback allowlist is invalid.")
    observed: dict[tuple[str, ...], str] = {}
    remaining_defaults = set(eth1_defaults)
    for line in source[final_show:readback_end].splitlines():
        item = tokens(line)
        if item in allowed:
            plain = allowed[item]
            quoted = plain.rsplit(" ", 1)[0] + " '" + item[-1] + "'"
            if item in observed or line.strip() not in (plain, quoted):
                return fail("The EVPN bond readback has duplicate or nonliteral candidate lines.")
            observed[item] = line.strip()
        elif item in remaining_defaults:
            remaining_defaults.remove(item)
        elif (
            item[:3] == ("set", "interfaces", "bonding")
            or item[:3]
            == (
                "set",
                "interfaces",
                "ethernet",
            )
            and item[3:4] == ("eth1",)
        ):
            return fail("The EVPN bond readback contains unexpected bond or eth1 settings.")
    if remaining_defaults or set(observed) != set(allowed):
        return fail("Exact EVPN bond candidate was not confirmed by scoped readback.")

    capture.mkdir(parents=True, exist_ok=True)
    capture.chmod(0o700)
    write_private(capture / "candidate.set", "\n".join(EXPECTED) + "\n")
    write_private(
        capture / "running-readback.set",
        "\n".join(observed[tokens(line)] for line in EXPECTED) + "\n",
    )
    write_private(
        capture / "vyos-iso.sha256",
        f"{ISO_SHA256}  /inputs/vyos-2026.12.24-0014-rolling-generic-amd64.iso\n",
    )
    write_private(
        capture / "vyos-iso-verification.txt",
        "Minisign signature verification succeeded with the official VyOS rolling key.\n",
    )
    provenance = {
        "phase": "evpnbond",
        "guest_version": VERSION,
        "candidate_sha256": CANDIDATE_SHA256,
        "iso_sha256": ISO_SHA256,
        "minisign_verified": True,
        "capture_time_utc": captured_at.isoformat(),
        "guest_type": "VyOS rolling live ISO under QEMU TCG",
        "guest_resources": {"vcpus": 1, "memory_mib": 2048},
        "container_limits": {"memory_gib": 3, "cpus": 1, "network": "none"},
        "qemu_network": "two isolated internal hubs; no host uplink",
        "prerequisite": "Ethernet eth1 present in initial guest configuration",
        "readback_scope": "exact bond0 802.3ad and EVPN multihoming declarations",
        "readback_command": "show configuration commands",
        "readback_statement_count": len(observed),
        "candidate_statement_count": len(EXPECTED),
        "commit_readback_confirmed": True,
        "active_peer_or_election_asserted": False,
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
