"""Digest-bound report for the RIP horizon worker run."""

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

ISO = "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
ISO_SHA = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
MILESTONES = ("login", "shell", "verified", "started")
CLAIMS = (
    "eth0_poison_reverse_metric_16",
    "eth2_disabled_split_horizon_finite_metric",
    "denied_route_filtered",
    "two_peer_interfaces",
    "namespace_deleted",
)


def decode_readback(masks):
    fields = masks.split(",")
    if len(fields) != len(probe.EXPECTED):
        raise ValueError("partial readback")
    output = []
    for words, field in zip(probe.EXPECTED, fields, strict=True):
        if not re.fullmatch("0|[1-9][0-9]{0,3}", field) or int(field) >= (1 << len(words)):
            raise ValueError("invalid quoting")
        output.append(
            " ".join(
                "'" + word + "'" if int(field) & (1 << index) else word
                for index, word in enumerate(words)
            )
        )
    return "\n".join(output) + "\n"


def evidence(scratch, code):
    packed = bundle.archive()
    digest = hashlib.sha256(packed).hexdigest()
    if (scratch / "probe.py").read_bytes() != packed:
        raise ValueError("archive changed")
    candidate = probe.CANDIDATE.encode("ascii")
    if (bundle.ROOT / "candidate.set").read_bytes() != candidate:
        raise ValueError("candidate changed")
    lines = (scratch / "progress").read_text(encoding="ascii").splitlines()
    if not lines or lines.pop(0) != "start " + digest:
        raise ValueError("archive digest mismatch")
    last = "start"
    for milestone in MILESTONES:
        if lines and lines[0] == milestone:
            last = lines.pop(0)
        else:
            break
    readback = None
    if last == "started" and lines and lines[0].startswith("readback "):
        readback = decode_readback(lines.pop(0)[9:])
        last = "readback"
    if code == 0:
        if last != "readback" or lines != ["pass"]:
            raise ValueError("incomplete evidence")
        status, reason = "pass", None
    else:
        if code < 0 or len(lines) > 1:
            raise ValueError("invalid result")
        if not lines:
            status, reason = "incomplete", "incomplete"
        elif last in {"started", "readback"} and lines[0].startswith("fail "):
            reason = lines[0][5:]
            if reason not in probe.FAILURES:
                raise ValueError("unknown failure")
            status = "fail"
        else:
            raise ValueError("unexpected result")
    result = {
        "schema": "opennv-vyos-rip-horizon-ethernet/v1",
        "observed_utc": datetime.now(timezone.utc).isoformat(),
        "iso": {"name": ISO, "sha256": ISO_SHA, "signature_verified": True},
        "archive_sha256": digest,
        "candidate_sha256": hashlib.sha256(candidate).hexdigest(),
        "container": {"cpus": 1, "memory_gib": 3, "network": "none"},
        "guest": {"vcpus": 1, "memory_mib": 2048, "emulation": "qemu-system-x86_64 TCG"},
        "topology": "One VyOS guest with eth0/eth1 and eth2/eth3 on separate private QEMU hubs; both peer ports share a guest-only Linux namespace",
        "status": status,
        "reason": reason,
        "last_step": last,
        "readback_statements": len(probe.EXPECTED) if readback else 0,
        "observations": dict.fromkeys(CLAIMS, True) if status == "pass" else {},
        "packet_forwarding_tested": False,
        "independent_router_interoperability_tested": False,
    }
    return result, readback


def main():
    try:
        result, readback = evidence(Path(sys.argv[1]), int(sys.argv[3]))
        folder = Path(sys.argv[2])
        folder.mkdir(exist_ok=True, parents=True, mode=0o700)
        folder.chmod(0o700)
        if readback:
            with (folder / "running-readback.set").open("x", encoding="ascii") as stream:
                stream.write(readback)
        with (folder / "trial.json").open("x", encoding="ascii") as stream:
            json.dump(result, stream, indent=2, sort_keys=True)
            stream.write("\n")
        print("VyOS RIP split-horizon peer trial", result["status"])
        return 0 if result["status"] == "pass" else 1
    except (ValueError, IndexError, TypeError, OSError):
        print("RIP horizon report rejected invalid evidence", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
