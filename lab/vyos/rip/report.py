"""Reconstruct only known commands and closed-set outcome markers."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from . import bundle, probe
else:
    import bundle
    import probe

ISO_SHA = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
ISO = "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
MILESTONES = ("login", "shell", "verified", "started")
CLAIMS = (
    "accepted_route_via_partner",
    "denied_import_absent_in_samples",
    "permitted_export_received",
    "unexpected_exports_absent_in_observed_updates",
    "withdrawn_route_removed",
    "namespace_deleted",
)


def decode_readback(masks, *, profile=probe):
    fields = masks.split(",")
    if len(fields) != len(profile.EXPECTED):
        raise ValueError("partial readback")
    output = []
    for words, field in zip(profile.EXPECTED, fields, strict=True):
        if not re.fullmatch("0|[1-9][0-9]{0,3}", field) or int(field) >= (1 << len(words)):
            raise ValueError("invalid quoting")
        output.append(
            " ".join(
                "'" + word + "'" if int(field) & (1 << index) else word
                for index, word in enumerate(words)
            )
        )
    return "\n".join(output) + "\n"


def decode_progress(text, expected, code, *, profile=probe):
    lines = text.splitlines()
    if (
        not lines
        or lines.pop(0) != "start " + expected
        or not re.fullmatch("[a-f0-9]{64}", expected)
    ):
        raise ValueError("invalid archive digest")
    last = "start"
    readback = None
    for milestone in MILESTONES:
        if not lines or lines[0] != milestone:
            break
        last = lines.pop(0)
    if last == "started" and lines and lines[0].startswith("readback "):
        readback = decode_readback(lines.pop(0)[9:], profile=profile)
        last = "readback"
    if code == 0:
        if last != "readback" or lines != ["pass"]:
            raise ValueError("incomplete evidence")
        return "complete", None, readback
    if code < 0 or len(lines) > 1:
        raise ValueError("invalid status")
    if not lines:
        return last, "incomplete", readback
    if (
        last not in {"started", "readback"}
        or not lines[0].startswith("fail ")
        or lines[0][5:] not in profile.FAILURES
    ):
        raise ValueError("unexpected marker")
    return last, lines[0][5:], readback


def evidence(scratch, code, *, package=bundle, profile=probe):
    packed = package.archive()
    digest = hashlib.sha256(packed).hexdigest()
    if (scratch / "probe.py").read_bytes() != packed:
        raise ValueError("archive changed")
    candidate = profile.CANDIDATE.encode("ascii")
    if (package.ROOT / "candidate.set").read_bytes() != candidate:
        raise ValueError("candidate changed")
    last, reason, readback = decode_progress(
        (scratch / "progress").read_text(encoding="ascii"), digest, code, profile=profile
    )
    report = {
        "schema": "opennv-vyos-ripv2-ethernet/v1",
        "observed_utc": datetime.now(timezone.utc).isoformat(),
        "iso": {"name": ISO, "sha256": ISO_SHA, "signature_verified": True},
        "archive_sha256": digest,
        "candidate_sha256": hashlib.sha256(candidate).hexdigest(),
        "container": {"cpus": 1, "memory_gib": 3, "network": "none"},
        "guest": {"vcpus": 1, "memory_mib": 2048, "emulation": "qemu-system-x86_64 TCG"},
        "topology": "One guest, isolated Ethernet hub, synthetic RIPv2 peer in a separate Linux network namespace",
        "status": "pass" if code == 0 else "fail",
        "reason": reason,
        "last_step": last,
        "readback_statements": len(profile.EXPECTED) if readback else 0,
        "observations": {claim: True for claim in CLAIMS} if code == 0 else {},
        "authentication_tested": False,
        "packet_forwarding_tested": False,
        "independent_router_interoperability_tested": False,
    }
    return report, readback


def main(collect=evidence):
    try:
        result, readback = collect(Path(sys.argv[1]), int(sys.argv[3]))
        folder = Path(sys.argv[2])
        folder.mkdir(exist_ok=True, parents=True, mode=0o700)
        folder.chmod(0o700)
        if readback:
            with (folder / "running-readback.set").open("x", encoding="ascii") as stream:
                stream.write(readback)
        with (folder / "trial.json").open("x", encoding="ascii") as stream:
            json.dump(result, stream, indent=2, sort_keys=True)
            stream.write("\n")
        print("VyOS RIPv2 partner trial", result["status"])
        return 0 if result["status"] == "pass" else 1
    except (ValueError, IndexError, TypeError, OSError):
        print("RIPv2 report rejected invalid evidence", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
