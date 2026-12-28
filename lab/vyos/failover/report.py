#!/usr/bin/env python3
"""Validate the fixed active-backup probe progress and emit identifier-free evidence."""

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

ISO_NAME = "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
ISO_SHA256 = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
READBACK_MASK = ",".join("1" for _ in probe.EXPECTED)
FAILURES = probe.FAILURES
ORDER = ("base", "down", "switched", "restore")


def _readback(value: str) -> int:
    if value != READBACK_MASK:
        raise ValueError("readback mismatch")
    return len(probe.EXPECTED)


def decode(progress: str, probe_sha256: str, return_code: int) -> dict:
    if not re.fullmatch(r"[0-9a-f]{64}", probe_sha256) or return_code < 0:
        raise ValueError("invalid probe identity")
    rows = progress.splitlines()
    if not rows or rows.pop(0) != "start " + probe_sha256:
        raise ValueError("probe identity mismatch")
    milestones = ("login", "shell", "verified", "started")
    last_step = "start"
    for expected in milestones:
        if rows and rows[0] == expected:
            rows.pop(0)
            last_step = expected
        else:
            break
    result = {
        "status": "fail",
        "reason": "incomplete",
        "last_step": last_step,
        "probe_sha256": probe_sha256,
        "iso": {"name": ISO_NAME, "sha256": ISO_SHA256, "signature_verified": True},
        "configuration_readback_verified": False,
        "metrics": {},
    }
    stage_index = 0
    if last_step == "started" and rows and rows[0].startswith("readback "):
        result["readback_statement_count"] = _readback(rows.pop(0)[9:])
        result["configuration_readback_verified"] = True
        last_step = "readback"
    metrics = {}
    observations = []
    while result["configuration_readback_verified"] and stage_index < len(ORDER) and rows:
        stage = ORDER[stage_index]
        row = rows[0]
        if stage == "switched":
            if row != "switched":
                break
            rows.pop(0)
            observations.append({"stage": "member-switch-confirmed"})
            last_step = stage
            stage_index += 1
            continue
        match = re.fullmatch(rf"{stage} ([0-9]+) ([0-9]+)", row)
        if not match:
            break
        rows.pop(0)
        tx, rx = int(match[1]), int(match[2])
        if tx != probe.PING_COUNT or rx != probe.PING_COUNT:
            raise ValueError("incomplete ping stage")
        metrics[f"{stage}_tx"] = tx
        metrics[f"{stage}_rx"] = rx
        observations.append({"stage": stage, "tx": tx, "rx": rx})
        last_step = stage
        stage_index += 1
    result["metrics"] = metrics
    result["observations"] = observations
    result["last_step"] = last_step
    if return_code == 0:
        if (
            rows != ["pass"]
            or stage_index != len(ORDER)
            or not result["configuration_readback_verified"]
        ):
            raise ValueError("incomplete failover evidence")
        result["status"] = "pass"
        result["reason"] = None
        result["last_step"] = "complete"
        result["active_member_switch_confirmed"] = True
        result["member_restore_confirmed"] = True
    else:
        if rows:
            if len(rows) != 1 or not rows[0].startswith("fail ") or rows[0][5:] not in FAILURES:
                raise ValueError("unrecognized failure stage")
            result["reason"] = rows[0][5:]
    return result


def build_report(scratch: Path, return_code: int) -> dict:
    progress = (scratch / "progress").read_text(encoding="ascii")
    probe_path = scratch / "probe.py"
    probe_sha256 = hashlib.sha256(probe_path.read_bytes()).hexdigest()
    if (
        probe_sha256
        != hashlib.sha256(Path(__file__).with_name("probe.py").read_bytes()).hexdigest()
    ):
        raise ValueError("probe identity changed")
    source_candidate = (
        Path(__file__).resolve().parent.parent / "bond" / "candidate.set"
    ).read_text(encoding="ascii")
    if source_candidate != probe.CANDIDATE:
        raise ValueError("bond candidate mismatch")
    return {
        "schema": "opennv-vyos-active-backup-failover/v1",
        **decode(progress, probe_sha256, return_code),
        "candidate_sha256": hashlib.sha256(source_candidate.encode("ascii")).hexdigest(),
        "guest": {"vcpus": 1, "memory_mib": 2048, "emulation": "qemu-system-x86_64 TCG"},
        "observed_utc": datetime.now(timezone.utc).isoformat(),
        "container": {"network": "none", "cpus": 1, "memory_gib": 3},
        "topology": "one live VyOS guest with four guest-only NICs across two private QEMU hubs and one Linux bridge peer namespace",
        "physical_failover_asserted": False,
        "physical_interfaces_or_identifiers_exported": False,
    }


def main() -> int:
    if len(sys.argv) != 4:
        print("Usage: report.py SCRATCH OUTPUT_DIR RETURN_CODE", file=sys.stderr)
        return 2
    try:
        scratch = Path(sys.argv[1])
        output = Path(sys.argv[2])
        return_code = int(sys.argv[3])
        if not scratch.is_dir():
            raise ValueError("scratch unavailable")
        report = build_report(scratch, return_code)
        output.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (output / "trial.json").open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
        print("VyOS active-backup failover", report["status"])
        return 0 if report["status"] == "pass" else 1
    except (OSError, ValueError, TypeError, KeyError):
        print("Failover report rejected incomplete or invalid evidence", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
