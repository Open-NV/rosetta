"""Bounded link outage evidence for one isolated VyOS guest."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from lab.vyos.macsec import report as initial
from lab.vyos.macsec_recovery import bundle, probe

COLUMNS = (
    "local_tx_encrypted_packets",
    "local_rx_decrypted_octets",
    "peer_tx_encrypted_packets",
    "peer_rx_decrypted_octets",
)
FAILURES = probe.FAILURE_REASONS
SAMPLE = re.compile(r"PASS 3 3 3 0 3 3" + r" ([1-9][0-9]{0,9})" * 8)


def decode_progress(text, digest, code):
    if not re.fullmatch("[a-f0-9]{64}", digest) or type(code) is not int or not 0 <= code <= 255:
        raise ValueError("invalid trial identity")
    lines = text.splitlines()
    milestones = [f"start {digest}", "login", "shell", "verified", "started"]
    if not lines or lines[0] != milestones[0]:
        raise ValueError("missing trial start")
    record = {
        "schema": "opennv-vyos-macsec-link-recovery/v1",
        "archive_sha256": digest,
        "iso": initial.ISO,
        "iso_sha256": initial.ISO_SHA,
        "minisign_verified": True,
        "topology": "one live ISO, two guest-only Ethernet ports, VyOS and a namespaced Linux peer",
        "physical_link_tested": False,
        "key_rollover_tested": False,
        "wire_confidentiality_tested": False,
    }
    if code:
        if lines == milestones[: len(lines)]:
            reason = "timeout" if code == 124 else "incomplete"
        elif lines[-1].startswith("fail "):
            reason = lines[-1][5:]
            if not (
                (lines[:-1] == milestones and reason in FAILURES)
                or (lines[:-1] == milestones[:3] and reason in initial.BOOT_FAILURES)
            ):
                raise ValueError("invalid failure")
        else:
            raise ValueError("unexpected trial result")
        return dict(record, status="fail", reason=reason)
    if lines[:-1] != milestones or not (match := SAMPLE.fullmatch(lines[-1])):
        raise ValueError("missing or unexpected recovery event")
    numbers = tuple(map(int, match.groups()))
    if any(not floor <= value <= 10**9 for value, floor in zip(numbers, (3, 252) * 4, strict=True)):
        raise ValueError("insufficient counter movement")
    for name, offset in [("baseline", 0), ("restored", 4)]:
        record[name] = {
            "sent": 3,
            "received": 3,
            "counter_delta": dict(zip(COLUMNS, numbers[offset : offset + 4], strict=True)),
        }
    return dict(record, status="pass", peer_parent_down={"sent": 3, "received": 0})


def evidence(scratch, code):
    expected = bundle.archive()
    if (scratch / "probe.py").read_bytes() != expected:
        raise ValueError("changed probe")
    return decode_progress(
        (scratch / "progress").read_text(encoding="ascii"),
        hashlib.sha256(expected).hexdigest(),
        code,
    )


def main():
    try:
        result = evidence(Path(sys.argv[1]), int(sys.argv[3]))
        result["capture_time_utc"] = datetime.now(timezone.utc).isoformat()
        with (Path(sys.argv[2]) / "trial.json").open("x", encoding="ascii") as handle:
            json.dump(result, handle, indent=2, sort_keys=True)
            handle.write("\n")
    except (ValueError, TypeError, OSError, IndexError):
        print("Invalid recovery evidence.", file=sys.stderr)
        return 2
    print("VyOS MACsec recovery", result["status"])
    return 0 if result["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
