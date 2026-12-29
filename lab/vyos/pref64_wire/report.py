#!/usr/bin/env python3
"""Decode the closed PREF64 wire-probe protocol into sanitized evidence."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from ..pref64.probe import CANDIDATE
    from ..pref64.report import ISO_NAME, ISO_SHA256, decode_readback
    from .bundle import archive
else:
    REPOSITORY = Path(__file__).resolve().parents[3]
    sys.path.insert(0, str(REPOSITORY))
    from lab.vyos.pref64.probe import CANDIDATE
    from lab.vyos.pref64.report import ISO_NAME, ISO_SHA256, decode_readback
    from lab.vyos.pref64_wire.bundle import archive

PREFIXES = (
    "2001:db8::/32",
    "2001:db8:4000::/40",
    "2001:db8:4800::/48",
    "2001:db8:5600::/56",
    "2001:db8:6400::/64",
    "64:ff9b::/96",
)
EXPECTED_LIFETIMES = (65528, 1200, 65528, 1800, 65528, 3600)
STEPS = ("login", "shell", "verified", "started")
FAILURES = frozenset(
    {
        "preflight",
        "interfaces",
        "routes",
        "configure",
        "commit",
        "readback",
        "baseline",
        "missing",
        "unexpected",
        "capture",
        "timeout",
        "decode",
        "options",
        "lifetime",
        "internal",
    }
)
MAX_PROGRESS_BYTES = 4096


def decode_lifetimes(value: str) -> tuple[int, ...]:
    fields = value.split(",")
    if len(fields) != len(PREFIXES):
        raise ValueError("incomplete PREF64 lifetime list")
    values = []
    for field in fields:
        if not re.fullmatch(r"0|[1-9][0-9]{0,4}", field):
            raise ValueError("noncanonical PREF64 lifetime")
        lifetime = int(field)
        if lifetime > 65528 or lifetime % 8:
            raise ValueError("PREF64 lifetime outside RFC encoding range")
        values.append(lifetime)
    return tuple(values)


def decode_progress(progress: str, probe_sha: str, return_code: int) -> dict:
    if not re.fullmatch(r"[0-9a-f]{64}", probe_sha) or return_code < 0:
        raise ValueError("invalid probe identity")
    if len(progress.encode("ascii", errors="strict")) > MAX_PROGRESS_BYTES:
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

    result = {
        "status": "fail",
        "reason": "incomplete",
        "last_step": last_step,
        "readback": None,
        "lifetimes": None,
    }
    if last_step == "started" and lines and lines[0].startswith("readback "):
        result["readback"] = decode_readback(lines.pop(0)[9:])
        result["last_step"] = "readback"
    if result["readback"] is not None and lines and lines[0].startswith("lifetimes "):
        result["lifetimes"] = decode_lifetimes(lines.pop(0)[10:])
        result["last_step"] = "lifetimes"

    if return_code:
        if lines:
            if len(lines) != 1 or not lines[0].startswith("fail "):
                raise ValueError("unexpected failure progress")
            reason = lines[0][5:]
            if reason not in FAILURES:
                raise ValueError("unknown failure marker")
            result["reason"] = reason
        return result

    if (
        last_step != "started"
        or result["readback"] is None
        or result["lifetimes"] is None
        or len(lines) != 2
    ):
        raise ValueError("incomplete successful PREF64 probe")
    if result["lifetimes"] != EXPECTED_LIFETIMES:
        raise ValueError("observed PREF64 lifetimes differ from candidate")
    if lines != ["pass", "exit 0"]:
        raise ValueError("success was not followed by a clean probe exit")
    result.update({"status": "pass", "reason": None, "last_step": "complete"})
    return result


def build_report(scratch: Path, return_code: int) -> dict:
    if not scratch.is_dir() or return_code < 0:
        raise ValueError("invalid report inputs")
    progress = (scratch / "progress").read_text(encoding="ascii")
    staged_probe = (scratch / "probe.py").read_bytes()
    expected_probe = archive()
    if not isinstance(expected_probe, bytes) or staged_probe != expected_probe:
        raise ValueError("staged probe archive identity changed")
    candidate_path = Path(__file__).resolve().parent.parent / "pref64" / "candidate.set"
    candidate = candidate_path.read_bytes()
    if candidate != CANDIDATE.encode("ascii"):
        raise ValueError("candidate identity changed")
    probe_sha = hashlib.sha256(staged_probe).hexdigest()
    decoded = decode_progress(progress, probe_sha, return_code)
    lifetimes = decoded["lifetimes"]
    return {
        "schema": "opennv-vyos-pref64-wire-observation/v1",
        "case_id": "vyos-router-advert-pref64-wire-lifetimes",
        "status": decoded["status"],
        "reason": decoded["reason"],
        "last_step": decoded["last_step"],
        "observed_utc": datetime.now(timezone.utc).isoformat(),
        "candidate_sha256": hashlib.sha256(candidate).hexdigest(),
        "probe_sha256": probe_sha,
        "iso": {"name": ISO_NAME, "sha256": ISO_SHA256, "signature_verified": True},
        "container": {"network": "none", "cpus": 1, "memory_gib": 3},
        "guest": {"vcpus": 1, "memory_mib": 2048, "emulation": "qemu-system-x86_64 TCG"},
        "topology": "one VyOS guest with two isolated Ethernet interfaces on one guest-only hub",
        "lifetimes_seconds": (
            dict(zip(PREFIXES, lifetimes, strict=True)) if lifetimes is not None else {}
        ),
        "ra_packet_observed": lifetimes is not None,
        "pref64_commands_committed_and_read_back": decoded["readback"] is not None,
        "readback": decoded["readback"],
    }


def main() -> int:
    if len(sys.argv) != 4:
        print("Usage: report.py SCRATCH OUTPUT_DIR RETURN_CODE", file=sys.stderr)
        return 2
    try:
        scratch, output = Path(sys.argv[1]), Path(sys.argv[2])
        report = build_report(scratch, int(sys.argv[3]))
        output.mkdir(mode=0o700, parents=True, exist_ok=True)
        output.chmod(0o700)
        if report["readback"] is not None:
            with (output / "running-readback.set").open("x", encoding="ascii") as stream:
                stream.write(report.pop("readback"))
        with (output / "candidate.set").open("x", encoding="ascii") as stream:
            stream.write(CANDIDATE)
        with (output / "trial.json").open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
        print("VyOS PREF64 wire probe", report["status"])
        return 0 if report["status"] == "pass" else 1
    except (ImportError, OSError, UnicodeError, ValueError, TypeError, KeyError):
        print("PREF64 wire report rejected incomplete or invalid evidence", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
