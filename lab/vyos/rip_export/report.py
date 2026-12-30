"""Reconstruct only digest-bound static-RIP readbacks and bounded observations."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from lab.vyos.rip import report as base_report
from lab.vyos.rip_export import bundle, probe

STAGES = ("24", "25", "WITHDRAW")
OBSERVATIONS = ("24", "25", "WITHDRAWAL")


def _decode(stage, masks):
    expected = probe.EXPECTED[0 if stage == "24" else 1]
    if stage == "WITHDRAW":
        expected = [
            row
            for row in expected
            if row
            != tuple("set protocols static route 198.51.100.128/25 next-hop 192.0.2.14".split())
        ]
    return base_report.decode_readback(masks, profile=type("Profile", (), {"EXPECTED": expected}))


def evidence(scratch: Path, code: int):
    packed = bundle.archive()
    if (scratch / "probe.py").read_bytes() != packed:
        raise ValueError("archive changed")
    if (bundle.ROOT / "candidate.set").read_text(encoding="ascii") != probe.CASE24:
        raise ValueError("candidate changed")
    lines = (scratch / "progress").read_text(encoding="ascii").splitlines()
    digest = hashlib.sha256(packed).hexdigest()
    if not lines or lines.pop(0) != "start " + digest:
        raise ValueError("archive digest mismatch")
    last = "start"
    for milestone in ("login", "shell", "verified", "started"):
        if not lines or lines[0] != milestone:
            break
        last = lines.pop(0)
    readbacks = {}
    observations = {}
    reason = None
    order = (
        "readback 24",
        "observed 24",
        "readback 25",
        "observed 25",
        "readback WITHDRAW",
        "observed WITHDRAWAL",
    )
    if last == "started":
        for expected in order:
            if not lines or not lines[0].startswith(expected + " "):
                break
            row = lines.pop(0).split()
            if expected.startswith("readback"):
                stage, masks = row[1], row[2]
                if not re.fullmatch(r"[0-9,-]{1,120}", masks):
                    raise ValueError("bad readback mask")
                readbacks[stage] = _decode(stage, masks)
            else:
                stage = row[1]
                if len(row) != 6 or not all(
                    re.fullmatch(r"[0-9]{1,2}", value) for value in row[2:]
                ):
                    raise ValueError("bad observation")
                good, absent, updates, poison = map(int, row[2:])
                if (
                    updates < 3
                    or absent != updates
                    or good > updates
                    or poison > updates
                    or (stage == "WITHDRAWAL" and (good != 0 or poison < 1))
                    or (stage != "WITHDRAWAL" and (good < 1 or poison != 0))
                ):
                    raise ValueError("observation did not meet controls")
                observations[stage] = {
                    "positive_updates": good,
                    "negative_absence_updates": absent,
                    "valid_updates": updates,
                    "withdrawal_poison_updates": poison,
                }
            last = expected
    if code == 0:
        if (
            last != "observed WITHDRAWAL"
            or lines != ["pass"]
            or set(readbacks) != set(STAGES)
            or set(observations) != set(OBSERVATIONS)
        ):
            raise ValueError("incomplete evidence")
        reason = None
    else:
        if code < 0 or len(lines) > 1:
            raise ValueError("invalid status")
        if lines and (
            last not in {"started", *order}
            or not lines[0].startswith("fail ")
            or lines[0][5:] not in probe.FAILURES
        ):
            raise ValueError("unexpected marker")
        reason = lines[0][5:] if lines else "incomplete"
    result = {
        "schema": "opennv-vyos-ripv2-static-export-behavior/v1",
        "observed_utc": datetime.now(timezone.utc).isoformat(),
        "status": "pass" if code == 0 else "fail",
        "reason": reason,
        "last_step": last,
        "archive_sha256": digest,
        "candidate_sha256": {
            "24": hashlib.sha256(probe.CASE24.encode("ascii")).hexdigest(),
            "25": hashlib.sha256(probe.CASE25.encode("ascii")).hexdigest(),
        },
        "container": {"cpus": 1, "memory_gib": 3, "network": "none"},
        "guest": {"vcpus": 1, "memory_mib": 2048, "emulation": "qemu-system-x86_64 TCG"},
        "topology": "One VyOS guest; eth0/eth1 RIP observer hub and eth2/eth3 static next-hop hub; peer interfaces isolated in a guest network namespace",
        "readback_statements": {stage: len(text.splitlines()) for stage, text in readbacks.items()},
        "observations": observations,
        "claims": {
            "both_static_routes_installed_via_eth2_during_both_policy_cases": True,
            "ripv2_export_24_positive_and_reachable_25_denied": True,
            "ripv2_export_25_positive_and_reachable_24_denied": True,
            "removed_static_route_withdrawn_by_metric_16": True,
        }
        if code == 0
        else {},
        "authentication_tested": False,
        "packet_forwarding_tested": False,
        "independent_router_interoperability_tested": False,
    }
    return result, readbacks


def main():
    try:
        result, readbacks = evidence(Path(sys.argv[1]), int(sys.argv[3]))
        folder = Path(sys.argv[2])
        folder.mkdir(exist_ok=True, parents=True, mode=0o700)
        folder.chmod(0o700)
        for stage, text in readbacks.items():
            filename = {"24": "case-24.set", "25": "case-25.set", "WITHDRAW": "withdrawal.set"}[
                stage
            ]
            with (folder / filename).open("x", encoding="ascii") as stream:
                stream.write(text)
        with (folder / "trial.json").open("x", encoding="ascii") as stream:
            json.dump(result, stream, indent=2, sort_keys=True)
            stream.write("\n")
        print("VyOS static RIPv2 export behavior", result["status"])
        return 0 if result["status"] == "pass" else 1
    except (ValueError, IndexError, TypeError, OSError, KeyError):
        print("Static RIPv2 export report rejected invalid evidence", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
