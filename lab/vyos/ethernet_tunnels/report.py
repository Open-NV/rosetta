"""Accept only the expected VyOS process milestones and verified fixed probes."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from lab.vyos.ethernet_tunnels import bundle, probe

ISO = "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
DIGEST = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
BOOT_FAILURES = {"sudo", "copy", "digest", "sudo_timeout", "copy_timeout", "digest_timeout"}


def decode_readback(value):
    masks = value.split(",")
    lines = probe.CANDIDATE.splitlines()
    if len(masks) != len(lines):
        raise ValueError("Incomplete Ethernet tunnel readback")
    result = []
    for line, mask in zip(lines, masks, strict=True):
        words = line.split()
        if not re.fullmatch(r"0|[1-9][0-9]{0,4}", mask) or int(mask) >= 1 << len(words):
            raise ValueError("Invalid quote index")
        result.append(
            " ".join(
                "'" + word + "'" if (int(mask) >> index) & 1 else word
                for index, word in enumerate(words)
            )
        )
    if probe.readback(result) != value:
        raise ValueError("Readback failed canonical comparison")
    return "\n".join(result) + "\n"


def decode(progress, digest, code):
    if type(code) is not int or code < 0 or code > 255:
        raise ValueError("Invalid process result")
    milestones = ["start " + digest, "login", "shell", "verified", "started"]
    rows = progress.splitlines()
    if not re.fullmatch("[0-9a-f]{64}", digest) or not rows or rows[0] != milestones[0]:
        raise ValueError("Invalid guest identity")
    stage = 0
    while stage < len(milestones) and rows and rows[0] == milestones[stage]:
        rows.pop(0)
        stage += 1
    report = {
        "iso": ISO,
        "iso_sha256": DIGEST,
        "minisign_verified": True,
        "probe_sha256": digest,
        "topology": "one VyOS live ISO, one in-guest peer namespace, one internal QEMU hub",
        "last_step": milestones[stage - 1].split()[0],
        "candidate_sha256": hashlib.sha256(probe.CANDIDATE.encode("ascii")).hexdigest(),
        "tests_hardware": False,
        "checks": [],
    }
    readbacks = {}
    failed_delivery = False
    if stage == 5 and rows and rows[0].startswith("readback "):
        readbacks["running-readback"] = decode_readback(rows.pop(0)[9:])
        report["last_step"] = "readback"
        for phase, expected in probe.TESTS:
            if not rows or not rows[0].startswith("result "):
                break
            tokens = rows.pop(0).split(" ")
            if (
                len(tokens) != 4
                or tokens[1] != phase
                or not all(x in {"0", "1", "2", "3"} for x in tokens[2:])
            ):
                raise ValueError("Unexpected or ambiguous Ethernet tunnel results")
            forward, reverse = map(int, tokens[2:])
            report["checks"].append(
                {
                    "phase": phase,
                    "payload_bytes": 1372,
                    "sent_per_direction": 3,
                    "forward_replies": forward,
                    "reverse_replies": reverse,
                    "peer_geneve_vni": 10121 if phase in ("wrong-vni", "gretap-control") else 10120,
                }
            )
            report["last_step"] = phase + "-traffic"
            if (forward, reverse) != (expected, expected):
                failed_delivery = True
                break
    if code == 0:
        if rows != ["pass"] or failed_delivery or report["last_step"] != "restored-traffic":
            raise ValueError("Incomplete Ethernet tunnel exchange")
        report["status"] = "pass"
    else:
        reason = "timeout" if code == 124 else "incomplete"
        if rows:
            allowed = BOOT_FAILURES if stage == 3 else probe.FAILURES if stage == 5 else set()
            if len(rows) != 1 or rows[0] not in {"fail " + value for value in allowed}:
                raise ValueError("Unexpected Ethernet tunnel milestone")
            reason = rows[0][5:]
            if reason == "delivery" and not failed_delivery:
                raise ValueError("No failed delivery recorded")
        report.update(status="fail", reason=reason)
    return report, readbacks


def main():
    scratch, output = map(Path, sys.argv[1:3])
    digest = hashlib.sha256(bundle.archive()).hexdigest()
    report, readbacks = decode((scratch / "progress").read_text("ascii"), digest, int(sys.argv[3]))
    report["capture_time_utc"] = datetime.now(timezone.utc).isoformat()
    for phase, text in readbacks.items():
        with (output / (phase + ".set")).open("x", encoding="ascii") as f:
            f.write(text)
    with (output / "trial.json").open("x", encoding="ascii") as out:
        json.dump(report, out, indent=2)
        out.write("\n")
    print("VyOS Ethernet tunnel", report["last_step"], report["status"], report.get("reason", ""))


if __name__ == "__main__":
    main()
