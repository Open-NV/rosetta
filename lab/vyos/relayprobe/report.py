"""Release only bounded relay results, never the console or packet contents."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

LAB = Path(__file__).resolve().parent
ISO_NAME = "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
ISO_SHA256 = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
CANDIDATE_SHA256 = "ce2021782e73188fc5ea62dafd19bf2d632b61121a5da5da05af6fc8772e8a70"
CHECKS = ("discover", "offer", "request", "ack", "giaddr", "xid", "chaddr", "cleanup")
PASS = "ROSETTA_RELAYPROBE status=PASS " + " ".join(f"{name}=1" for name in CHECKS)
FAILURES = frozenset(
    {
        "preflight",
        "configure",
        "commit",
        "readback",
        "topology",
        "server",
        "discover_timeout",
        "giaddr_invalid",
        "offer_invalid",
        "request_timeout",
        "ack_invalid",
        "cleanup",
        "internal",
    }
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def decode_readback(value: str) -> str:
    """Restore only the pinned command tokens with the observed quote positions."""
    path = LAB / "candidate.set"
    if digest(path) != CANDIDATE_SHA256:
        raise ValueError("Unexpected relay candidate")
    commands = path.read_text(encoding="ascii").splitlines()
    output = []
    for line, mask in zip(commands, value.split(","), strict=True):
        words = line.split()
        if not re.fullmatch(r"0|[1-9][0-9]{0,2}", mask) or int(mask) >= 1 << len(words):
            raise ValueError("Invalid readback position")
        output.append(
            " ".join(
                f"'{word}'" if int(mask) & (1 << index) else word
                for index, word in enumerate(words)
            )
        )
    return "\n".join(output) + "\n"


def decode_progress(text: str, sha: str, code: int) -> dict:
    if not re.fullmatch("[0-9a-f]{64}", sha) or code < 0 or not text.isascii() or len(text) > 1024:
        raise ValueError("Invalid relay evidence")
    lines = text.splitlines()
    if not lines or lines.pop(0) != "start " + sha:
        raise ValueError("Wrong probe")
    last = "start"
    for step in ("login", "shell", "verified", "started"):
        if not lines or lines[0] != step:
            break
        last = lines.pop(0)
    readback = None
    if last == "started" and lines and lines[0].startswith("readback "):
        readback = decode_readback(lines.pop(0).removeprefix("readback "))
        last = "readback"
    if code:
        reason = "incomplete"
        if lines:
            if len(lines) != 1 or not lines[0].startswith("fail ") or lines[0][5:] not in FAILURES:
                raise ValueError("Invalid failure marker")
            reason = lines[0][5:]
        return dict(status="fail", reason=reason, last_step=last, readback=readback, metrics={})
    if last != "readback" or lines != [PASS, "exit 0"]:
        raise ValueError("Missing complete relay exchange")
    return dict(
        status="pass",
        reason=None,
        last_step="complete",
        readback=readback,
        metrics=dict.fromkeys(CHECKS, 1),
    )


def build_report(scratch: Path, code: int) -> dict:
    sha = digest(LAB / "probe.py")
    if digest(scratch / "probe.py") != sha or digest(LAB / "candidate.set") != CANDIDATE_SHA256:
        raise ValueError("Probe or candidate changed")
    progress = scratch / "progress"
    if not 0 < progress.stat().st_size <= 1024:
        raise ValueError("Progress length outside bound")
    result = decode_progress(progress.read_text(encoding="ascii"), sha, code)
    readback = result.pop("readback")
    passed = result["status"] == "pass"
    return {
        "schema": "opennv-vyos-dhcpv4-relay/v1",
        **result,
        "observed_utc": datetime.now(timezone.utc).isoformat(),
        "candidate_sha256": CANDIDATE_SHA256,
        "probe_sha256": sha,
        "readback": readback,
        "readback_sha256": hashlib.sha256(readback.encode("ascii")).hexdigest()
        if readback
        else None,
        "readback_representation": "candidate order with guest quote masks",
        "iso": {"name": ISO_NAME, "sha256": ISO_SHA256, "signature_verified": True},
        "container": {"network": "none", "cpus": 1, "memory_gib": 3},
        "guest": {"vcpus": 1, "memory_mib": 2048, "emulation": "qemu-system-x86_64 TCG"},
        "topology": "Two internal hubs in one guest. eth0 to eth2 server namespace and eth1 to eth3 client namespace.",
        "four_message_exchange_confirmed": passed,
        "relay_address_and_client_identity_confirmed": passed,
        "host_network_or_uplink_used": False,
        "physical_forwarding_asserted": False,
        "option_82_discard_tested": False,
        "lease_renewal_tested": False,
    }


def main() -> int:
    if len(sys.argv) != 4:
        return 2
    try:
        scratch, out = map(Path, sys.argv[1:3])
        result = build_report(scratch, int(sys.argv[3]))
        out.mkdir(mode=0o700, parents=True, exist_ok=True)
        out.chmod(0o700)
        readback = result.pop("readback")
        if readback:
            with (out / "running-readback.set").open("x", encoding="ascii") as file:
                file.write(readback)
        with (out / "trial.json").open("x", encoding="ascii") as file:
            json.dump(result, file, sort_keys=True, indent=2)
            file.write("\n")
        print("Relay packet trial", result["status"])
        return 0 if result["status"] == "pass" else 1
    except (OSError, ValueError, TypeError):
        print("Relay evidence invalid or incomplete", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
