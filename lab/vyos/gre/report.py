#!/usr/bin/env python3
"""Validate closed-set GRE probe progress and write sanitized metadata only."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from . import probe
else:
    import probe

CASE_ID = "vyos-gre-ipv4-two-way-packet-path"
ISO_NAME = "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
ISO_SHA256 = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
NATIVE_SHA256 = "7bd6ca2a3779b4026bf21352cbdafac94893bcd434c6414b362c70d6bd88b626"
FIELDS = (
    "forward_ping_tx",
    "forward_ping_rx",
    "reverse_ping_tx",
    "reverse_ping_rx",
    "vyos_gre_tx_delta",
    "vyos_gre_rx_delta",
    "peer_gre_tx_delta",
    "peer_gre_rx_delta",
)
FAILURES = {
    "preflight",
    "preflight_interfaces",
    "preflight_routes",
    "preflight_namespace",
    "preflight_tunnel",
    "namespace",
    "peer_setup",
    "configure",
    "commit",
    "readback",
    "ping_forward",
    "ping_reverse",
    "counter_read",
    "counter_validation",
    "cleanup",
    "internal",
    "prelogin_timeout",
    "prelogin",
    "password_timeout",
    "password",
    "shell_timeout",
    "shell",
    "sudo",
    "copy",
    "digest",
    "sudo_timeout",
    "copy_timeout",
    "digest_timeout",
}
STEPS = ("login", "shell", "verified", "started")


def decode_readback(value):
    masks = value.split(",")
    lines = probe.CANDIDATE.splitlines()
    if len(masks) != len(lines):
        raise ValueError("Incomplete GRE readback")
    result = []
    for line, mask in zip(lines, masks, strict=True):
        words = line.split()
        if not re.fullmatch(r"0|[1-9][0-9]{0,3}", mask) or int(mask) >= 1 << len(words):
            raise ValueError("Invalid quote index")
        result.append(
            " ".join(
                "'" + word + "'" if (int(mask) >> index) & 1 else word
                for index, word in enumerate(words)
            )
        )
    if probe.encode_readback(result) != value:
        raise ValueError("Readback failed canonical comparison")
    return "\n".join(result) + "\n"


def decode_progress(progress: str, probe_sha256: str, return_code: int) -> dict:
    if not re.fullmatch(r"[0-9a-f]{64}", probe_sha256):
        raise ValueError("probe identity unavailable")
    lines = progress.splitlines()
    if not lines or lines[0] != "start " + probe_sha256:
        raise ValueError("unrecognized probe identity")
    remaining = lines[1:]
    last = "start"
    for step in STEPS:
        if not remaining or remaining[0] != step:
            break
        last = remaining.pop(0)
    evidence = {}
    if last == "started" and remaining and remaining[0].startswith("readback "):
        evidence["readback"] = decode_readback(remaining.pop(0)[9:])
        last = "readback"
    if return_code:
        reason = "incomplete"
        if remaining:
            if (
                len(remaining) != 1
                or not remaining[0].startswith("fail ")
                or remaining[0][5:] not in FAILURES
            ):
                raise ValueError("unrecognized failure progress")
            reason = remaining[0][5:]
        return {"status": "fail", "reason": reason, "last_step": last, **evidence}
    if last != "readback" or len(remaining) != 1:
        raise ValueError("incomplete GRE probe")
    match = re.fullmatch(
        r"ROSETTA_GRE status=PASS " + " ".join(f"{field}=([1-9][0-9]{{0,9}})" for field in FIELDS),
        remaining[0],
    )
    if not match:
        raise ValueError("unrecognized GRE marker")
    metrics = dict(zip(FIELDS, map(int, match.groups()), strict=True))
    if any(metrics[field] != 3 for field in FIELDS[:4]) or any(
        metrics[field] < 6 for field in FIELDS[4:]
    ):
        raise ValueError("incomplete GRE exchange")
    return {"status": "pass", "last_step": "complete", "metrics": metrics, **evidence}


def build_report(scratch: Path, return_code: int) -> dict:
    progress = (scratch / "progress").read_text(encoding="ascii")
    probe_sha = hashlib.sha256((scratch / "probe.py").read_bytes()).hexdigest()
    if probe_sha != hashlib.sha256(Path(probe.__file__).read_bytes()).hexdigest():
        raise ValueError("Probe changed after launch")
    if Path(__file__).with_name("candidate.set").read_bytes() != probe.CANDIDATE.encode("ascii"):
        raise ValueError("Candidate changed after launch")
    if hashlib.sha256(probe.CANDIDATE.encode("ascii")).hexdigest() != NATIVE_SHA256:
        raise ValueError("Native input identity changed")
    decoded = decode_progress(progress, probe_sha, return_code)
    return {
        "schema": "opennv-gre-packet-lab/v1",
        "case_id": CASE_ID,
        **decoded,
        "observed_utc": datetime.now(timezone.utc).isoformat(),
        "container": {"network": "none", "cpus": 1, "memory_gib": 3},
        "native_sha256": NATIVE_SHA256,
        "probe_sha256": probe_sha,
        "iso": {"name": ISO_NAME, "sha256": ISO_SHA256, "signature_verified": True},
        "topology": "one VyOS live guest; two guest-only virtio ports on an isolated QEMU hub; Linux GRE peer in guest network namespace",
    }


def main() -> int:
    if len(sys.argv) != 4:
        print("Usage: report.py SCRATCH OUTPUT_DIR RETURN_CODE", file=sys.stderr)
        return 2
    try:
        scratch = Path(sys.argv[1])
        output = Path(sys.argv[2])
        return_code = int(sys.argv[3])
        if not scratch.is_dir() or return_code < 0:
            raise ValueError
        report = build_report(scratch, return_code)
        output.mkdir(mode=0o700, parents=True, exist_ok=True)
        if "readback" in report:
            with (output / "running-readback.set").open("x", encoding="ascii") as stream:
                stream.write(report.pop("readback"))
        target = output / "gre.json"
        with target.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
        print("VyOS GRE packet probe", report["status"])
        return 0 if report["status"] == "pass" else 1
    except (OSError, ValueError, TypeError, KeyError):
        print("GRE report rejected incomplete or invalid evidence", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
