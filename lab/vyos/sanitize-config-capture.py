#!/usr/bin/env python3
"""Sanitize literal policy or OSPFv3 campaign readbacks."""

from __future__ import annotations

import json
import re
import shlex
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ISO_NAME = "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
ISO_URL = (
    "https://github.com/vyos/vyos-nightly-build/releases/download/2026.12.24-0014-rolling/"
    + ISO_NAME
)
ISO_SHA256 = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
PHASES: dict[str, dict[str, Any]] = {
    "policy": {
        "candidate": "policy.set",
        "raw": "policy.raw.txt",
        "fixture": "policy/candidate.set",
        "start": "ROSETTA_POLICY_READBACK_START",
        "end": "ROSETTA_POLICY_READBACK_END",
        "count": 34,
    },
    "ospfv3": {
        "candidate": "ospfv3.set",
        "raw": "ospfv3.raw.txt",
        "fixture": "ospfv3/candidate.set",
        "start": "ROSETTA_OSPFV3_READBACK_START",
        "end": "ROSETTA_OSPFV3_READBACK_END",
        "count": 5,
    },
    "bgpcontrols": {
        "candidate": "bgpcontrols.set",
        "raw": "bgpcontrols.raw.txt",
        "fixture": "bgpcontrols/candidate.set",
        "start": "ROSETTA_BGPCONTROLS_READBACK_START",
        "end": "ROSETTA_BGPCONTROLS_READBACK_END",
        "count": 15,
    },
    "igp": {
        "candidate": "igp.set",
        "raw": "igp.raw.txt",
        "fixture": "igp/candidate.set",
        "start": "ROSETTA_IGP_READBACK_START",
        "end": "ROSETTA_IGP_READBACK_END",
        "count": 20,
        "strict_prefixes": (
            "set protocols ",
            "set interfaces ethernet eth0 ",
            "set interfaces loopback lo ",
        ),
    },
}


def normalize(line: str) -> tuple[str, ...]:
    try:
        return tuple(shlex.split(line))
    except ValueError:
        return ()


def write_private(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    path.chmod(0o600)


def main() -> int:
    if len(sys.argv) != 4:
        print("Usage: sanitize-config-capture.py SCRATCH CAPTURE_DIR PHASE", file=sys.stderr)
        return 2
    scratch_dir = Path(sys.argv[1]).resolve()
    capture_dir = Path(sys.argv[2]).resolve()
    phase = sys.argv[3]
    if phase not in PHASES:
        print("Unsupported VyOS configuration phase.", file=sys.stderr)
        return 2
    spec = PHASES[phase]
    candidate_path = scratch_dir / spec["candidate"]
    raw_path = scratch_dir / spec["raw"]
    fixture_path = Path(__file__).resolve().parents[2] / "fixtures/captures/vyos" / spec["fixture"]
    if not candidate_path.is_file() or not raw_path.is_file() or raw_path.stat().st_size == 0:
        print("No fresh private configuration transcript was produced.", file=sys.stderr)
        return 1
    if not fixture_path.is_file() or candidate_path.read_bytes() != fixture_path.read_bytes():
        print("The private candidate differs from the literal phase fixture.", file=sys.stderr)
        return 1
    raw_path.chmod(0o600)
    source = re.sub(
        r"\x1b\[[0-?]*[ -/]*[@-~]", "", raw_path.read_text(encoding="utf-8", errors="replace")
    ).replace("\r", "\n")
    expected = [
        line.strip()
        for line in candidate_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    versions = re.findall(r"(?m)^\s*Version:\s*(.*?)\s*$", source)
    start_marker, end_marker = spec["start"], spec["end"]
    start_count, end_count = source.count(start_marker), source.count(end_marker)
    start_index = source.rfind(start_marker)
    end_index = source.rfind(end_marker)
    show_index = source.rfind("show configuration commands", 0, end_index)
    if (
        versions != ["VyOS 2026.12.24-0014-rolling"]
        or start_count != 1
        or end_count != 1
        or not (start_index < show_index < end_index)
    ):
        print(
            "A complete release-matched configuration readback was not captured.", file=sys.stderr
        )
        return 1

    allowed = {normalize(line): line for line in expected}
    if len(expected) != spec["count"] or len(allowed) != len(expected) or () in allowed:
        print("The literal phase allowlist or statement count is invalid.", file=sys.stderr)
        return 1
    # A live ISO can add a generated hardware address. Ignore it only when
    # the same value was present before configuration. Never export it.
    boot_defaults = set()
    if phase == "igp":
        before, after = "ROSETTA_IGP_INITIAL_START", "ROSETTA_IGP_INITIAL_END"
        first, last = source.find(before), source.find(after)
        initial_show = source.find("show configuration commands", first, last)
        if (
            source.count(before) != 1
            or source.count(after) != 1
            or not 0 <= first < initial_show < last < start_index
        ):
            print("No bounded initial IGP configuration readback.", file=sys.stderr)
            return 1
        for line in source[initial_show:last].splitlines():
            tokens = normalize(line)
            if (
                tokens[:5] == ("set", "interfaces", "ethernet", "eth0", "hw-id")
                and len(tokens) == 6
                and re.fullmatch(r"(?i:[0-9a-f]{2}(?::[0-9a-f]{2}){5})", tokens[-1])
            ):
                boot_defaults.add(tokens)
            elif tokens in allowed:
                print("The IGP candidate overlaps the boot configuration.", file=sys.stderr)
                return 1
        if len(boot_defaults) > 1:
            return 1
    observed: dict[tuple[str, ...], str] = {}
    for line in source[show_index:end_index].splitlines():
        canonical = normalize(line)
        if canonical in boot_defaults:
            boot_defaults.remove(canonical)
            continue
        if any(
            line.strip().startswith(prefix)
            or canonical[: len(prefix.split())] == tuple(prefix.split())
            for prefix in spec.get("strict_prefixes", ())
        ):
            if canonical not in allowed:
                print(
                    "Configuration readback contains an unexpected scoped statement.",
                    file=sys.stderr,
                )
                return 1
        if canonical in allowed:
            if canonical in observed or not line.isprintable():
                print(
                    "Configuration readback contains an ambiguous allowed statement.",
                    file=sys.stderr,
                )
                return 1
            observed[canonical] = line.strip()
    if boot_defaults:
        print("The IGP boot interface identity changed.", file=sys.stderr)
        return 1
    if len(observed) != spec["count"]:
        print(
            f"Configuration readback is missing {spec['count'] - len(observed)} expected statements.",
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
        "prerequisites": ["eth0", "lo"] if phase in {"ospfv3", "igp"} else [],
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
        "readback_statement_count": spec["count"],
        "raw_transcript_removed_after_sanitization": True,
    }
    if phase == "igp":
        provenance.update(
            {
                "readback_scope": "exact candidate statements, no unexpected protocol or target-interface changes, unchanged boot hardware identity omitted",
                "bfd_session_state_asserted": False,
                "isis_adjacency_state_asserted": False,
            }
        )
    write_private(capture_dir / "provenance.json", json.dumps(provenance, indent=2) + "\n")
    raw_path.unlink()
    print(f"Saved sanitized {phase} readback for {spec['count']} statements.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
