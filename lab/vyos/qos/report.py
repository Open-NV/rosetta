"""Recover only verified fixed QoS settings, qdisc families and failure stages."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from lab.vyos.qinq.report import BOOT_FAILURES, DIGEST, ISO
from lab.vyos.qos import bundle, ethernet, probe


def decode_readback(mask, expected):
    tokens = mask.split(",")
    if len(tokens) != len(expected):
        raise ValueError("Unexpected QoS quote count")
    saved = []
    for row, token in zip(expected, tokens, strict=True):
        words = row.split()
        if not re.fullmatch(r"0|[1-9][0-9]{0,4}", token) or int(token) >= 1 << len(words):
            raise ValueError("Invalid QoS quote mask")
        saved.append(
            " ".join("'" + w + "'" if int(token) & (1 << i) else w for i, w in enumerate(words))
        )
    if probe.encode(saved, expected) != mask:
        raise ValueError("Invalid QoS readback")
    return saved


def decode(progress, digest, code, *, trial=3):
    if type(code) is not int or not 0 <= code <= 255 or not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("Invalid QoS probe identity")
    if digest != hashlib.sha256(bundle.archive(trial=trial)).hexdigest():
        raise ValueError("Unrecognized QoS probe")
    plan = ethernet if trial == 4 else probe
    commands = (
        (bundle.ROOT / ("original.set" if trial == 1 else "second.set"))
        .read_text("ascii")
        .splitlines()
        if trial in (1, 2)
        else plan.candidate()
    )
    header = ["start " + digest, "login", "shell", "verified", "started"]
    rows = progress.splitlines()
    if not rows or rows[0] != header[0]:
        raise ValueError("QoS guest digest mismatch")
    stage = 0
    while stage < len(header) and rows and rows[0] == header[stage]:
        stage += 1
        rows.pop(0)
    report = dict(
        iso=ISO,
        iso_sha256=DIGEST,
        minisign_verified=True,
        probe_sha256=digest,
        last_step=header[stage - 1].split()[0],
        cases=[],
    )
    saved = []
    if stage == len(header):
        for label, dev, kind, lo, hi in plan.CASES:
            if not rows or not rows[0].startswith(("observed ", "rejected ")):
                break
            fields = rows.pop(0).split(" ")
            entry = dict(case=label, interface=dev, expected=kind)
            if len(fields) == 4 and fields[:2] == ["observed", label] and fields[3] in probe.KINDS:
                saved.extend(decode_readback(fields[2], commands[lo:hi]))
                entry.update(
                    status="matched" if fields[3] == kind else "different-qdisc",
                    qdisc=fields[3],
                    matched_statements=hi - lo,
                )
            elif (
                len(fields) == 3 and fields[:2] == ["rejected", label] and fields[2] in probe.STEPS
            ):
                entry.update(status="incomplete", stage=fields[2])
            else:
                raise ValueError("Unexpected QoS event")
            report["cases"].append(entry)
            report["last_step"] = label
    if len(report["cases"]) == len(plan.CASES) and rows in (["pass"], ["partial"]):
        passed = all(c["status"] == "matched" for c in report["cases"])
        if rows != ["pass" if passed else "partial"] or code != int(not passed):
            raise ValueError("QoS outcome mismatch")
        report["status"] = rows[0]
    else:
        allowed = (
            BOOT_FAILURES
            if stage == 3
            else {"preflight", "isolation", "show", "internal"}
            if stage == 5
            else set()
        )
        if not code or (rows and rows not in [["fail " + k] for k in allowed]):
            raise ValueError("Incomplete or unrecognized QoS result")
        report.update(
            status="incomplete",
            reason=rows[0][5:] if rows else "timeout" if code == 124 else "interrupted",
        )
    return report, "".join(line + "\n" for line in saved)


def main():
    scratch, output = map(Path, sys.argv[1:3])
    if len(sys.argv) != 4 and sys.argv[4:] != ["qos-ethernet"]:
        raise SystemExit(2)
    trial = 4 if len(sys.argv) == 5 else 3
    digest = hashlib.sha256(bundle.archive(trial=trial)).hexdigest()
    record, text = decode(
        (scratch / "progress").read_text("ascii"), digest, int(sys.argv[3]), trial=trial
    )
    record["capture_time_utc"] = datetime.now(timezone.utc).isoformat()
    if text:
        with (output / "running-readback.set").open("x", encoding="ascii") as out:
            out.write(text)
    with (output / "trial.json").open("x", encoding="ascii") as out:
        json.dump(record, out, indent=2)
        out.write("\n")
    print("VyOS QoS", record["status"], [r["status"] for r in record["cases"]])


if __name__ == "__main__":
    main()
