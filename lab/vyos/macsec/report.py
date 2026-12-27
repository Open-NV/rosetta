"""Turn a complete sequence of safe MACsec milestones into a trial record."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

COLUMNS = (
    "ping_tx",
    "ping_rx",
    "tx_encrypted_delta",
    "rx_decrypted_delta",
    "peer_tx_encrypted_delta",
    "peer_rx_decrypted_delta",
)
BOOT_FAILURES = {"sudo", "copy", "digest", "sudo_timeout", "copy_timeout", "digest_timeout"}
FAILURES = {
    "preflight_template",
    "preflight_ram",
    "preflight_ip",
    "preflight_ping",
    "preflight_supplicant",
    "preflight_sudo",
    "preflight_eth0",
    "preflight_eth1",
    "preflight_routes",
    "preflight_default",
    "preflight_namespace",
    "preflight_macsec",
    "preflight_peer",
    "preflight",
    "namespace",
    "peer_driver",
    "peer_start",
    "config",
    "commit",
    "warm_no_tx",
    "warm_no_peer_rx",
    "warm_no_peer_tx",
    "warm_no_rx",
    "warm_no_reply",
    "ping_loss",
    "ping_summary",
    "ping_command",
    "mka_timeout",
    "counter_read",
    "ping",
    "counter_validation",
    "cleanup",
    "internal",
}
ISO = "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
ISO_SHA = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"


def decode_progress(progress: str, probe_sha256: str, return_code: int) -> dict:
    if not re.fullmatch("[0-9a-f]{64}", probe_sha256):
        raise ValueError("Missing probe identity")
    lines = progress.splitlines()
    steps = [f"start {probe_sha256}", "login", "shell", "verified", "started"]
    bootstrap = len(lines) == 4 and lines[-1] in {f"fail {reason}" for reason in BOOT_FAILURES}
    if bootstrap:
        if not return_code:
            raise ValueError("Launch failure reported as success")
        reason = lines.pop()[5:]
    if not lines or len(lines) > 6 or lines[:5] != steps[: len(lines)]:
        raise ValueError("Unrecognized guest milestones")
    evidence = {
        "iso": ISO,
        "iso_sha256": ISO_SHA,
        "minisign_verified": True,
        "probe_sha256": probe_sha256,
        "topology": "single live ISO, two virtio ports on isolated QEMU hub, Linux namespace peer",
        "last_step": steps[min(5, len(lines)) - 1].split()[0],
    }
    if bootstrap:
        return dict(evidence, status="fail", reason=reason)
    if return_code:
        if len(lines) <= 5:
            reason = "timeout" if return_code == 124 else "incomplete"
        else:
            reason = lines[-1].removeprefix("fail ")
            if not lines[-1].startswith("fail ") or reason not in FAILURES:
                raise ValueError("Unrecognized guest failure")
        return dict(evidence, status="fail", reason=reason)
    expression = "ROSETTA_MACSEC_PROBE status=PASS " + " ".join(
        f"{name}=([1-9][0-9]{{0,9}})" for name in COLUMNS
    )
    match = re.fullmatch(expression, lines[-1])
    if len(lines) != 6 or not match:
        raise ValueError("Incomplete MACsec test")
    counters = dict(zip(COLUMNS, map(int, match.groups()), strict=True))
    if counters["ping_tx"] != 3 or counters["ping_rx"] != 3:
        raise ValueError("Incomplete ICMP exchange")
    for prefix in ("", "peer_"):
        if (
            counters[prefix + "tx_encrypted_delta"] < 3
            or counters[prefix + "rx_decrypted_delta"] < 3 * 84
        ):
            raise ValueError("MACsec counters do not cover the ping exchange")
    return dict(evidence, status="pass", counters=counters)


def main() -> int:
    scratch, output = map(Path, sys.argv[1:3])
    probe_hash = hashlib.sha256(Path(__file__).with_name("probe.py").read_bytes()).hexdigest()
    report = decode_progress(
        (scratch / "progress").read_text("ascii"), probe_hash, int(sys.argv[3])
    )
    report["capture_time_utc"] = datetime.now(timezone.utc).isoformat()
    with (output / "trial.json").open("x", encoding="ascii") as record:
        json.dump(report, record, indent=2)
        record.write("\n")
    print("VyOS MACsec", report["status"], report.get("reason", ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
