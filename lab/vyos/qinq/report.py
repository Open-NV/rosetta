"""Accept only the expected VyOS process milestones and verified fixed probes."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from lab.vyos.qinq import bundle, probe

ISO = "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
DIGEST = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
BOOT_FAILURES = {"sudo", "copy", "digest", "sudo_timeout", "copy_timeout", "digest_timeout"}


def decode_readback(value):
    masks = value.split(",")
    lines = probe.CANDIDATE.splitlines()
    if len(masks) != len(lines):
        raise ValueError("Incomplete QinQ readback")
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
    if probe.encode_readback(result) != value:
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
        "topology": "two internal QEMU hubs, one VyOS live ISO, two namespace peers",
        "last_step": milestones[stage - 1].split()[0],
        "flows": [],
    }
    readback = None
    if stage == 5 and rows and rows[0].startswith("readback "):
        readback = decode_readback(rows.pop(0)[9:])
        report["last_step"] = "readback"
        report["matched_statements"] = len(readback.splitlines())
        for label, outer, inner, expected in probe.FLOWS:
            if not rows or not rows[0].startswith("flow "):
                break
            if rows.pop(0) != f"flow {label} {outer} {inner} 3 {expected}":
                raise ValueError("Invalid QinQ tag, stage or packet count")
            report["flows"].append(
                dict(
                    case=label,
                    service_vlan=outer,
                    customer_vlan=inner,
                    sent=3,
                    delivered=expected,
                    replies=expected,
                )
            )
            report["last_step"] = label
    if code == 0:
        if rows != ["pass"] or report["last_step"] != probe.FLOWS[-1][0]:
            raise ValueError("Incomplete VyOS QinQ trial")
        report["status"] = "pass"
    else:
        reason = "timeout" if code == 124 else "incomplete"
        if rows:
            allowed = BOOT_FAILURES if stage == 3 else probe.FAILURES if stage == 5 else set()
            if len(rows) != 1 or rows[0] not in {"fail " + key for key in allowed}:
                raise ValueError("Invalid QinQ milestone")
            reason = rows[0][5:]
            if stage == 5 and reason not in {"internal", "cleanup"}:
                before = {"preflight", "isolation", "configure", "commit", "show", "readback"}
                if (reason in before) == bool(readback):
                    raise ValueError("Invalid QinQ failure stage")
                if reason == "topology" and report["flows"]:
                    raise ValueError("Unexpected topology failure stage")
        report.update(status="fail", reason=reason)
    return report, readback


def main():
    scratch, output = map(Path, sys.argv[1:3])
    sha = hashlib.sha256(bundle.archive()).hexdigest()
    report, readback = decode((scratch / "progress").read_text("ascii"), sha, int(sys.argv[3]))
    report["capture_time_utc"] = datetime.now(timezone.utc).isoformat()
    if readback:
        with (output / "running-readback.set").open("x", encoding="ascii") as out:
            out.write(readback)
    with (output / "trial.json").open("x", encoding="ascii") as out:
        json.dump(report, out, indent=2)
        out.write("\n")
    print("VyOS QinQ", report["status"], report.get("reason", ""))


if __name__ == "__main__":
    main()
