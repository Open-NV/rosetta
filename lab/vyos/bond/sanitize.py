#!/usr/bin/env python3
"""Keep only the fixed bond candidate lines confirmed by a fresh CLI readback."""

from __future__ import annotations

import json
import re
import shlex
import sys
from datetime import datetime, timezone
from pathlib import Path

ISO_SHA256 = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
VERSION = "VyOS 2026.12.24-0014-rolling"
EXPECTED_PATH = Path(__file__).with_name("candidate.set")
START = "ROSETTA_BOND_READBACK_START"
END = "ROSETTA_BOND_READBACK_END"
INITIAL_START = "ROSETTA_BOND_INITIAL_START"
INITIAL_END = "ROSETTA_BOND_INITIAL_END"
STRICT_PREFIXES = (
    "set interfaces bonding ",
    "set interfaces ethernet eth0 ",
    "set interfaces ethernet eth1 ",
    "set system config-management ",
)


def tokens(line: str) -> tuple[str, ...]:
    try:
        return tuple(shlex.split(line))
    except ValueError:
        return ()


def write_private(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    path.chmod(0o600)


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: sanitize.py SCRATCH CAPTURE_DIR", file=sys.stderr)
        return 2
    scratch = Path(sys.argv[1]).resolve()
    capture = Path(sys.argv[2]).resolve()
    candidate_path = scratch / "bond.set"
    raw_path = scratch / "bond.raw.txt"
    if not candidate_path.is_file() or candidate_path.read_bytes() != EXPECTED_PATH.read_bytes():
        print("The private bond candidate differs from its fixed allowlist.", file=sys.stderr)
        return 1
    if not raw_path.is_file() or raw_path.stat().st_size == 0:
        print("No fresh private bond console transcript was produced.", file=sys.stderr)
        return 1
    captured = datetime.fromtimestamp(raw_path.stat().st_mtime, timezone.utc)
    raw_path.chmod(0o600)
    source = re.sub(
        r"\x1b\[[0-?]*[ -/]*[@-~]", "", raw_path.read_text(encoding="utf-8", errors="replace")
    ).replace("\r", "\n")
    expected_lines = [
        line.strip() for line in candidate_path.read_text().splitlines() if line.strip()
    ]
    allowed = {tokens(line): line for line in expected_lines}
    if len(allowed) != len(expected_lines) or () in allowed or len(expected_lines) != 7:
        print("The fixed bond statement allowlist is invalid.", file=sys.stderr)
        return 1
    versions = re.findall(r"(?m)^\s*Version:\s*(.*?)\s*$", source)
    if versions != [VERSION]:
        print("The expected VyOS release was not captured.", file=sys.stderr)
        return 1
    if any(source.count(marker) != 1 for marker in (INITIAL_START, INITIAL_END, START, END)):
        print("The initial or final readback markers are incomplete.", file=sys.stderr)
        return 1

    initial_start = source.index(INITIAL_START)
    initial_end = source.index(INITIAL_END)
    initial_show = source.find("show configuration commands", initial_start, initial_end)
    start = source.index(START)
    end = source.index(END)
    final_show = source.find("show configuration commands", start, end)
    if not (initial_start < initial_show < initial_end < start < final_show < end):
        print("The readbacks are not complete and correctly ordered.", file=sys.stderr)
        return 1

    session = source[initial_end:start]
    position = 0
    for command in [*expected_lines, "commit", "run show version", "exit"]:
        echoes = list(re.finditer(r"(?m)^[^\n]*#[ \t]*" + re.escape(command) + r"[ \t]*$", session))
        if len(echoes) != 1 or echoes[0].start() < position:
            print("Missing, repeated or unordered bond configuration command.", file=sys.stderr)
            return 1
        position = echoes[0].end()

    boot_defaults: set[tuple[str, ...]] = set()
    present_members: set[str] = set()
    identities: set[str] = set()
    for line in source[initial_show:initial_end].splitlines():
        item = tokens(line)
        if item in allowed or item[:2] == ("set", "interfaces") and item[2:3] == ("bonding",):
            print("The bond trial overlaps the initial guest settings.", file=sys.stderr)
            return 1
        if item == ("set", "interfaces", "loopback", "lo"):
            if item in boot_defaults:
                return 1
            boot_defaults.add(item)
            continue
        if item[:3] != ("set", "interfaces", "ethernet") or item[3:4] not in {("eth0",), ("eth1",)}:
            continue
        member = item[3]
        if member in present_members:
            print("A required guest Ethernet interface was duplicated.", file=sys.stderr)
            return 1
        if (
            len(item) == 6
            and item[4] == "hw-id"
            and re.fullmatch(r"(?i:[0-9a-f]{2}(?::[0-9a-f]{2}){5})", item[-1])
        ):
            if item[-1].lower() in identities:
                print("A required guest Ethernet interface was ambiguous.", file=sys.stderr)
                return 1
            identities.add(item[-1].lower())
        elif len(item) != 4:
            print("A guest bond member has an unexpected initial setting.", file=sys.stderr)
            return 1
        present_members.add(member)
        boot_defaults.add(item)
    if len(identities) == 1:
        print("The guest Ethernet interfaces have inconsistent identity formats.", file=sys.stderr)
        return 1
    if present_members != {"eth0", "eth1"}:
        print("Both fixed guest Ethernet interfaces were not present initially.", file=sys.stderr)
        return 1

    observed: dict[tuple[str, ...], str] = {}
    remaining_defaults = set(boot_defaults)
    for line in source[final_show:end].splitlines():
        item = tokens(line)
        if item in allowed:
            plain = allowed[item]
            quoted = plain.rsplit(" ", 1)[0] + " '" + item[-1] + "'"
            if item in observed or line.strip() not in (plain, quoted):
                print(
                    "The bond readback contains a duplicate or invalid candidate line.",
                    file=sys.stderr,
                )
                return 1
            observed[item] = line.strip()
        elif item in remaining_defaults:
            remaining_defaults.remove(item)
        elif any(
            line.strip().startswith(prefix) or item[: len(prefix.split())] == tuple(prefix.split())
            for prefix in STRICT_PREFIXES
        ):
            print("The bond readback contains an unexpected interface setting.", file=sys.stderr)
            return 1
    if remaining_defaults or set(observed) != set(allowed):
        print("The exact bond candidate was not confirmed by readback.", file=sys.stderr)
        return 1

    capture.mkdir(parents=True, exist_ok=True)
    capture.chmod(0o700)
    write_private(capture / "candidate.set", "\n".join(expected_lines) + "\n")
    write_private(
        capture / "running-readback.set",
        "\n".join(observed[tokens(line)] for line in expected_lines) + "\n",
    )
    write_private(
        capture / "vyos-iso.sha256",
        f"{ISO_SHA256}  /inputs/vyos-2026.12.24-0014-rolling-generic-amd64.iso\n",
    )
    write_private(
        capture / "provenance.json",
        json.dumps(
            {
                "guest_version": VERSION,
                "phase": "bond",
                "guest_interfaces": ["eth0", "eth1"],
                "member_check": "name-and-hw-id" if identities else "name-only",
                "readback_statement_count": len(observed),
                "bond_mode": "active-backup",
                "bond_member_count": 2,
                "guest_network": "two QEMU virtio NICs on separate internal hubs without a host uplink",
                "readback_command": "show configuration commands",
                "commit_readback_confirmed": True,
                "commit_confirm_experiment": False,
                "watchdog_or_reset_configured": False,
                "hardware_or_failover_behavior_asserted": False,
                "guest_resources": {"vcpus": 1, "memory_mib": 2048},
                "container_limits": {"memory_gib": 3, "cpus": 1, "network": "none"},
                "iso_sha256": ISO_SHA256,
                "capture_time_utc": captured.isoformat(),
                "capture_clock": "host transcript last write",
                "sanitized_utc": datetime.now(timezone.utc).isoformat(),
                "raw_transcript_removed_after_sanitization": True,
            },
            indent=2,
        )
        + "\n",
    )
    raw_path.unlink()
    print("Saved sanitized bond configuration readback for seven statements.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
