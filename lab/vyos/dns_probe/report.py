#!/usr/bin/env python3
"""Decode only the fixed DNS probe progress and marker allowlist."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from probe import CANDIDATE

ISO_NAME = "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
ISO_SHA256 = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
STEPS = ("login", "shell", "verified", "started")
FAILURES = frozenset(
    {
        "preflight",
        "preflight_interfaces",
        "preflight_routes",
        "preflight_namespace",
        "configure",
        "commit",
        "readback",
        "bridge_validation",
        "namespace",
        "peer_setup",
        "stub_start",
        "allowed_query",
        "allowed_response",
        "upstream_not_seen",
        "denied_query",
        "denied_upstream_seen",
        "client_peer",
        "counter_validation",
        "cleanup",
        "internal",
    }
)
PASS = "ROSETTA_DNS status=PASS accepted=2 answer=2 upstream_seen=2 denied=1 denied_upstream=0 cleanup=1"


def decode_readback(value: str) -> str:
    commands = CANDIDATE.splitlines()
    if not re.fullmatch(r"[1-5](,[1-5]){4}", value):
        raise ValueError("invalid DNS configuration readback")
    indices = [int(line)-1 for line in value.split(",")]
    if sorted(indices) != list(range(len(commands))):
        raise ValueError("duplicate DNS configuration readback")
    return "".join(commands[i] + "\n" for i in indices)


def decode_progress(progress: str, probe_sha: str, return_code: int) -> dict:
    if not re.fullmatch(r"[0-9a-f]{64}", probe_sha) or return_code < 0:
        raise ValueError("invalid probe identity")
    lines = progress.splitlines()
    if not lines or lines.pop(0) != "start " + probe_sha:
        raise ValueError("probe identity mismatch")
    for step in STEPS:
        if not lines or lines.pop(0) != step:
            raise ValueError("incomplete probe startup")
    result = {"status": "fail", "reason": "incomplete", "readback": None}
    if return_code:
        if len(lines) != 1 or not lines[0].startswith("fail ") or lines[0][5:] not in FAILURES:
            raise ValueError("unknown failure marker")
        result["reason"] = lines[0][5:]
        return result
    if len(lines) != 2 or not lines[0].startswith("readback "):
        raise ValueError("incomplete successful probe")
    result["readback"] = decode_readback(lines[0][9:])
    if lines[1] != PASS:
        raise ValueError("unknown DNS success marker")
    result.update({"status": "pass", "reason": None})
    return result


def build_report(scratch: Path, return_code: int) -> dict:
    progress = (scratch / "progress").read_text(encoding="ascii")
    staged_probe = scratch / "probe.py"
    probe_sha = hashlib.sha256(staged_probe.read_bytes()).hexdigest()
    if probe_sha != hashlib.sha256(Path(__file__).with_name("probe.py").read_bytes()).hexdigest():
        raise ValueError("probe identity changed")
    candidate = Path(__file__).with_name("candidate.set").read_bytes()
    if candidate != CANDIDATE.encode("ascii"):
        raise ValueError("candidate identity changed")
    native_sha = hashlib.sha256(candidate).hexdigest()
    decoded = decode_progress(progress, probe_sha, return_code)
    return {
        "schema": "opennv-vyos-dns-forwarding-probe/v1",
        "case_id": "vyos-dns-forwarding-allow-from-guest-veth",
        "status": decoded["status"],
        "reason": decoded["reason"],
        "observed_utc": datetime.now(timezone.utc).isoformat(),
        "candidate_sha256": native_sha,
        "readback_order": [CANDIDATE.splitlines().index(line)+1 for line in (decoded["readback"] or "").splitlines()],
        "probe_sha256": probe_sha,
        "iso": {"name": ISO_NAME, "sha256": ISO_SHA256, "signature_verified": True},
        "container": {"network": "none", "cpus": 1, "memory_gib": 3},
        "guest": {"vcpus": 1, "memory_mib": 2048, "emulation": "qemu-system-x86_64 TCG"},
        "topology": "one VyOS guest with one guest-only Ethernet link to a Linux namespace containing a DNS client and fixed-response stub",
        "accepted_synthetic_queries_forwarded_and_answered": decoded["status"] == "pass",
        "out_of_prefix_query_not_forwarded_to_stub": decoded["status"] == "pass",
        "dns_listener_and_forwarding_commit_readback": decoded["readback"] is not None,
        "external_dns_or_host_network_used": False,
        "public_dns_resolution_asserted": False,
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
        if report["dns_listener_and_forwarding_commit_readback"]:
            ordered = decode_readback(",".join(map(str,report["readback_order"])))
            (output / "running-readback.set").write_text(ordered, encoding="ascii")
        (output / "candidate.set").write_text(CANDIDATE, encoding="ascii")
        (output / "trial.json").write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print("VyOS DNS forwarding probe", report["status"])
        return 0 if report["status"] == "pass" else 1
    except (OSError, ValueError, TypeError, KeyError):
        print("DNS report rejected incomplete or invalid evidence", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
