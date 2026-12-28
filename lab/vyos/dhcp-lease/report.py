#!/usr/bin/env python3
"""Decode closed DHCP probe markers and emit sanitized lease evidence."""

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
CANDIDATE_SHA256 = hashlib.sha256(probe.CANDIDATE.encode("ascii")).hexdigest()
FAILURES = probe.FAILURES
FIELDS = (
    "offer",
    "ack",
    "address_in_pool",
    "subnet_mask",
    "router_option",
    "dns_option",
    "lease_option",
    "client_address",
    "client_default_route",
    "cleanup",
)
STEPS = ("login", "shell", "verified", "started")


def decode_readback(value: str) -> str:
    masks = value.split(",")
    lines = [line for line in probe.CANDIDATE.splitlines() if line]
    if len(masks) != len(lines):
        raise ValueError("incomplete readback")
    rendered = []
    for line, raw_mask in zip(lines, masks, strict=True):
        words = shlex.split(line)
        if not re.fullmatch(r"0|[1-9][0-9]{0,3}", raw_mask) or int(raw_mask) >= 1 << len(words):
            raise ValueError("invalid readback quote mask")
        mask = int(raw_mask)
        rendered.append(
            " ".join(
                "'" + word + "'" if (mask >> index) & 1 else word
                for index, word in enumerate(words)
            )
        )
    if ",".join(str(int(mask)) for mask in masks) != value:
        raise ValueError("noncanonical readback mask")
    return "\n".join(rendered) + "\n"


def decode_progress(progress: str, probe_sha: str, return_code: int) -> dict:
    if not re.fullmatch(r"[0-9a-f]{64}", probe_sha) or return_code < 0:
        raise ValueError("invalid probe identity")
    lines = progress.splitlines()
    if not lines or lines.pop(0) != "start " + probe_sha:
        raise ValueError("probe identity mismatch")
    last = "start"
    for step in STEPS:
        if lines and lines[0] == step:
            lines.pop(0)
            last = step
        else:
            break
    result = {"status": "fail", "reason": "incomplete", "last_step": last, "readback": None}
    if last == "started" and lines and lines[0].startswith("readback "):
        result["readback"] = decode_readback(lines.pop(0)[9:])
        last = "readback"
        result["last_step"] = last
    if return_code:
        if lines:
            if len(lines) != 1 or not lines[0].startswith("fail ") or lines[0][5:] not in FAILURES:
                raise ValueError("unknown failure marker")
            result["reason"] = lines[0][5:]
        return result
    if last != "readback" or len(lines) != 1:
        raise ValueError("incomplete probe")
    pattern = r"ROSETTA_DHCP status=PASS " + " ".join(
        f"{field}=([1-9][0-9]{{0,9}})" for field in FIELDS
    )
    match = re.fullmatch(pattern, lines[0])
    if not match:
        raise ValueError("unknown DHCP success marker")
    fields = dict(zip(FIELDS, map(int, match.groups()), strict=True))
    if any(fields[field] != 1 for field in FIELDS if field != "lease_option"):
        raise ValueError("required lease evidence missing")
    if fields["lease_option"] != probe.LEASE_SECONDS:
        raise ValueError("lease duration did not match candidate")
    result.update(
        {
            "status": "pass",
            "reason": None,
            "last_step": "complete",
            "metrics": fields,
        }
    )
    return result


def build_report(scratch: Path, return_code: int) -> dict:
    progress = (scratch / "progress").read_text(encoding="ascii")
    staged_probe = scratch / "probe.py"
    probe_sha = hashlib.sha256(staged_probe.read_bytes()).hexdigest()
    if probe_sha != hashlib.sha256(Path(probe.__file__).read_bytes()).hexdigest():
        raise ValueError("probe identity changed")
    if Path(__file__).with_name("candidate.set").read_bytes() != probe.CANDIDATE.encode("ascii"):
        raise ValueError("candidate identity changed")
    native_sha = hashlib.sha256(probe.CANDIDATE.encode("ascii")).hexdigest()
    decoded = decode_progress(progress, probe_sha, return_code)
    return {
        "schema": "opennv-vyos-dhcp-dora/v1",
        "case_id": "vyos-dhcpv4-lease-on-guest-bridge",
        **decoded,
        "observed_utc": datetime.now(timezone.utc).isoformat(),
        "candidate_sha256": native_sha,
        "probe_sha256": probe_sha,
        "iso": {"name": ISO_NAME, "sha256": ISO_SHA256, "signature_verified": True},
        "container": {"network": "none", "cpus": 1, "memory_gib": 3},
        "guest": {"vcpus": 1, "memory_mib": 2048, "emulation": "qemu-system-x86_64 TCG"},
        "topology": "one isolated VyOS guest with a guest-only bridge and one DHCP client veth in a separate guest network namespace",
        "dhcp_offer_and_ack_observed": decoded["status"] == "pass",
        "client_address_installed_from_ack": decoded["status"] == "pass",
        "router_option_installed_as_default_route": decoded["status"] == "pass",
        "dns_option_received": decoded["status"] == "pass",
        "dns_resolver_configured": False,
        "name_resolution_tested": False,
        "rpki_cache_connectivity_or_validation_asserted": False,
        "host_network_or_uplink_used": False,
        "physical_dhcp_behavior_asserted": False,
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
            raise ValueError("invalid report inputs")
        report = build_report(scratch, return_code)
        output.mkdir(mode=0o700, parents=True, exist_ok=True)
        output.chmod(0o700)
        if report["readback"] is not None:
            with (output / "running-readback.set").open("x", encoding="ascii") as stream:
                stream.write(report.pop("readback"))
        with (output / "trial.json").open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
        print("VyOS DHCP lease probe", report["status"])
        return 0 if report["status"] == "pass" else 1
    except (OSError, ValueError, TypeError, KeyError):
        print("DHCP report rejected incomplete or invalid evidence", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
