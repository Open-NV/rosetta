#!/usr/bin/env python3
"""Decode only the fixed PREF64 progress protocol into bounded evidence."""

from __future__ import annotations

import hashlib
import json
import re
import shlex
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from . import probe
else:
    import probe

ISO_NAME = "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
ISO_SHA256 = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
STEPS = ("login", "shell", "verified", "started")
PASS = "ROSETTA_PREF64 status=PASS prefixes=6 lengths=32,40,48,56,64,96 explicit_lifetimes=3"
FAILURES = probe.FAILURES | frozenset(
    {"sudo", "sudo_timeout", "copy", "copy_timeout", "digest", "digest_timeout"}
)


def decode_readback(value: str) -> str:
    lines = [line for line in probe.CANDIDATE.splitlines() if line]
    masks = value.split(",")
    if len(masks) != len(lines):
        raise ValueError("incomplete PREF64 readback")
    rendered = []
    for line, raw_mask in zip(lines, masks, strict=True):
        words = shlex.split(line)
        if not re.fullmatch(r"0|[1-9][0-9]{0,3}", raw_mask) or int(raw_mask) >= 1 << len(words):
            raise ValueError("invalid PREF64 quote mask")
        mask = int(raw_mask)
        rendered.append(
            " ".join(
                "'" + word + "'" if (mask >> index) & 1 else word
                for index, word in enumerate(words)
            )
        )
    if ",".join(str(int(mask)) for mask in masks) != value:
        raise ValueError("noncanonical PREF64 quote mask")
    return "\n".join(rendered) + "\n"


def decode_progress(progress: str, probe_sha: str, return_code: int) -> dict:
    if not re.fullmatch(r"[0-9a-f]{64}", probe_sha) or return_code < 0:
        raise ValueError("invalid probe identity")
    if len(progress.encode("ascii", errors="strict")) > 2048:
        raise ValueError("progress exceeded bound")
    lines = progress.splitlines()
    if not lines or lines.pop(0) != "start " + probe_sha:
        raise ValueError("probe identity mismatch")
    last_step = "start"
    for step in STEPS:
        if lines and lines[0] == step:
            lines.pop(0)
            last_step = step
        else:
            break
    result = {"status": "fail", "reason": "incomplete", "last_step": last_step, "readback": None}
    if last_step == "started" and lines and lines[0].startswith("readback "):
        result["readback"] = decode_readback(lines.pop(0)[9:])
        result["last_step"] = "readback"
    if return_code:
        if lines:
            if len(lines) != 1 or not lines[0].startswith("fail ") or lines[0][5:] not in FAILURES:
                raise ValueError("unknown failure marker")
            result["reason"] = lines[0][5:]
        return result
    if last_step != "started" or result["readback"] is None or len(lines) != 2:
        raise ValueError("incomplete successful probe")
    if lines[0] != PASS or lines[1] != "exit 0":
        raise ValueError("success was not followed by a clean probe exit")
    result.update({"status": "pass", "reason": None, "last_step": "complete"})
    return result


def build_report(scratch: Path, return_code: int) -> dict:
    if not scratch.is_dir() or return_code < 0:
        raise ValueError("invalid report inputs")
    progress = (scratch / "progress").read_text(encoding="ascii")
    staged_probe = scratch / "probe.py"
    probe_sha = hashlib.sha256(staged_probe.read_bytes()).hexdigest()
    if probe_sha != hashlib.sha256(Path(probe.__file__).read_bytes()).hexdigest():
        raise ValueError("probe identity changed")
    candidate = Path(__file__).with_name("candidate.set").read_bytes()
    if candidate != probe.CANDIDATE.encode("ascii"):
        raise ValueError("candidate identity changed")
    decoded = decode_progress(progress, probe_sha, return_code)
    return {
        "schema": "opennv-vyos-pref64-config-probe/v1",
        "case_id": "vyos-router-advert-pref64-six-prefix-lengths",
        **decoded,
        "observed_utc": datetime.now(timezone.utc).isoformat(),
        "candidate_sha256": hashlib.sha256(candidate).hexdigest(),
        "probe_sha256": probe_sha,
        "iso": {"name": ISO_NAME, "sha256": ISO_SHA256, "signature_verified": True},
        "container": {"network": "none", "cpus": 1, "memory_gib": 3},
        "guest": {"vcpus": 1, "memory_mib": 2048, "emulation": "qemu-system-x86_64 TCG"},
        "topology": "one VyOS guest with one isolated guest-only Ethernet interface and no peer",
        "pref64_commands_committed_and_read_back": decoded["status"] == "pass",
        "prefix_lengths": [32, 40, 48, 56, 64, 96] if decoded["status"] == "pass" else [],
        "explicit_lifetimes_seconds": {
            "2001:db8:4000::/40": 1200,
            "2001:db8:5600::/56": 1800,
            "64:ff9b::/96": 3600,
        },
        "implicit_lifetimes_used": 3,
        "nat64_translation_or_dns64_asserted": False,
        "ra_packet_observed": False,
        "client_behavior_asserted": False,
        "physical_network_behavior_asserted": False,
    }


def main() -> int:
    if len(sys.argv) != 4:
        print("Usage: report.py SCRATCH OUTPUT_DIR RETURN_CODE", file=sys.stderr)
        return 2
    try:
        scratch, output = Path(sys.argv[1]), Path(sys.argv[2])
        return_code = int(sys.argv[3])
        report = build_report(scratch, return_code)
        output.mkdir(mode=0o700, parents=True, exist_ok=True)
        output.chmod(0o700)
        if report["readback"] is not None:
            with (output / "running-readback.set").open("x", encoding="ascii") as stream:
                stream.write(report.pop("readback"))
        with (output / "candidate.set").open("x", encoding="ascii") as stream:
            stream.write(probe.CANDIDATE)
        with (output / "trial.json").open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
        print("VyOS PREF64 probe", report["status"])
        return 0 if report["status"] == "pass" else 1
    except (OSError, ValueError, TypeError, KeyError):
        print("PREF64 report rejected incomplete or invalid evidence", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
