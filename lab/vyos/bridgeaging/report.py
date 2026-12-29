"""Strict decoder for the bridge aging probe's closed marker stream."""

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
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from lab.vyos.bridgeaging import bundle, probe
BOOT = {"sudo", "copy", "digest", "sudo_timeout", "copy_timeout", "digest_timeout"}


def decode_mask(mask):
    lines = probe.CANDIDATE.splitlines()
    fields = mask.split(",")
    if len(fields) != len(lines):
        raise ValueError("Missing readback lines")
    output = []
    for line, bits in zip(lines, fields, strict=True):
        tokens = line.split()
        if not re.fullmatch("0|[1-9][0-9]{0,3}", bits) or int(bits) >= 1 << len(tokens):
            raise ValueError("Invalid quote mask")
        output.append(
            " ".join(f"'{t}'" if int(bits) & (1 << i) else t for i, t in enumerate(tokens))
        )
    if probe.encode_readback(output) != mask:
        raise ValueError("Noncanonical quote mask")
    return "\n".join(output) + "\n"


def decode(progress, code):
    if (
        not progress.isascii()
        or len(progress) > 4096
        or type(code) is not int
        or not 0 <= code <= 255
    ):
        raise ValueError("Invalid evidence envelope")
    rows = progress.splitlines()
    digest = hashlib.sha256(bundle.archive()).hexdigest()
    steps = ["start " + digest, "login", "shell", "verified", "started"]
    stage = 0
    while stage < len(steps) and rows and rows[0] == steps[stage]:
        rows.pop(0)
        stage += 1
    if not stage:
        raise ValueError("Unidentified probe")
    report = {
        "iso": "vyos-2026.12.24-0014-rolling-generic-amd64.iso",
        "iso_sha256": "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7",
        "minisign_verified": True,
        "probe_sha256": digest,
        "last_step": steps[stage - 1].split()[0],
        "exit_code": code,
        "topology": "Two isolated Ethernet bridge ports with namespace peers",
        "evidence": {},
    }
    files = {}
    expected = (
        r"PREFLIGHT",
        r"SET_OK",
        r"COMMITTED",
        r"READBACK ([0-9,]{1,60})",
        r"TOPOLOGY",
        r"CLOCK 100",
        r"SYSFS 50 10 1000 100",
        r"SYSFS 51 300 30000 100",
        r"SYSFS 52 0 0 100",
        r"PING 50 1",
        r"FDB 50 present",
        r"AGED 50 absent ([1-9][0-9]{0,4})",
        r"PING 52 1",
        r"FDB 52 (present|absent)",
        r"CLEANUP",
        r"COMPLETE",
    )
    if stage == len(steps):
        for marker in expected:
            if not rows or rows[0].startswith("ROSETTA_FAIL "):
                break
            line = rows.pop(0)
            match = re.fullmatch("ROSETTA_" + marker, line)
            if match is None:
                raise ValueError("Missing or invalid bridge aging event")
            values = line.split()
            report["last_step"] = values[0].removeprefix("ROSETTA_").lower()
            if marker.startswith("READBACK"):
                rendered = decode_mask(match[1])
                files["running-readback.set"] = rendered
                report["readback"] = "running-readback.set"
                report["readback_sha256"] = hashlib.sha256(rendered.encode("ascii")).hexdigest()
            elif marker.startswith("CLOCK"):
                report["user_hz"] = int(values[1])
            elif marker.startswith("SYSFS"):
                report["evidence"]["br" + values[1]] = {
                    "aging_seconds": int(values[2]),
                    "sysfs_clock_t": int(values[3]),
                    "user_hz": int(values[4]),
                }
            elif marker.startswith("AGED"):
                elapsed = int(match[1])
                if not 8000 <= elapsed <= 25000:
                    raise ValueError("Aging bound exceeded")
                report["evidence"]["br50"].update(fdb="aged_out", elapsed_ms=elapsed)
            elif marker.startswith("FDB 52"):
                report["evidence"]["br52"]["fdb"] = match[1]
    if report["last_step"] == "complete":
        mismatch = report["evidence"]["br52"]["fdb"] == "present"
        if code != int(mismatch) or rows != [f"exit {code}"]:
            raise ValueError("Unverified guest exit")
        report["status"] = "mismatch" if mismatch else "matched"
    elif code == 0:
        raise ValueError("Incomplete bridge aging observation")
    else:
        allowed = BOOT if stage == 3 else probe.FAILURES if stage == 5 else set()
        failure_prefix = "fail " if stage == 3 else "ROSETTA_FAIL "
        if rows and (
            len(rows) != 1 or rows[0] not in {failure_prefix + reason for reason in allowed}
        ):
            raise ValueError("Unrecognized failure")
        report.update(
            status="incomplete",
            reason=rows[0][len(failure_prefix) :]
            if rows
            else ("timeout" if code == 124 else "incomplete"),
        )
    return report, files


def main():
    scratch, output = map(Path, sys.argv[1:3])
    report, files = decode((scratch / "progress").read_text("ascii"), int(sys.argv[3]))
    report["capture_time_utc"] = datetime.now(timezone.utc).isoformat()
    for name, data in files.items():
        with (output / name).open("x", encoding="ascii") as stream:
            stream.write(data)
    with (output / "trial.json").open("x", encoding="ascii") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print("VyOS bridge aging", report["status"], report.get("reason", ""))
    return int(report["status"] != "matched")


if __name__ == "__main__":
    raise SystemExit(main())
