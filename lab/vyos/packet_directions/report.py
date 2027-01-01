"""Validate bounded directional capture counts without exporting any packet bytes."""

import hashlib
import json
import re
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.vyos.packet_directions.bundle import archive
from lab.vyos.packet_directions.directions import DIRECTIONS, ENDPOINTS
from lab.vyos.packet_monitor.probe import SLOTS


def decode(progress, code):
    digest = hashlib.sha256(archive()).hexdigest()
    if (
        type(code) is not int
        or code not in (0, 1)
        or len(progress) > 1024
        or not progress.isascii()
    ):
        raise ValueError("Invalid monitor result")
    rows = progress.splitlines()
    if (
        progress != "\n".join(rows) + "\n"
        or rows[:5] != ["start " + digest, "login", "shell", "verified", "started"]
        or rows[-1] != f"exit {code}"
    ):
        raise ValueError("Unverified probe or session")
    events = rows[5:-1]
    if not events or len(events) > 6:
        raise ValueError("Incomplete monitor sequence")
    checks = {}
    if code:
        if events[-1] not in {
            "fail preflight",
            "fail setup",
            "fail warmup",
            "fail monitor",
            "fail cleanup",
        }:
            raise ValueError("Invalid failure event")
        if events[-1] in {"fail preflight", "fail setup", "fail warmup"}:
            if len(events) != 1:
                raise ValueError("Unexpected capture before startup")
        elif events[0] != "ready" or (events[-1] == "fail cleanup" and len(events) != 6):
            raise ValueError("Incomplete monitor failure")
    elif len(events) != 6 or events[0] != "ready" or events[-1] != "cleaned":
        raise ValueError("Incomplete monitor sequence")
    for i, (slot, line) in enumerate(zip(SLOTS, events[1:-1])):
        if not line.startswith(slot + " "):
            raise ValueError("Unexpected monitor order")
        outcome = line[len(slot) + 1 :]
        row = {"direction": DIRECTIONS[slot], "family": ("ipv4", "ipv6")[i % 2]}
        if hit := re.fullmatch(r"counts 3 2 (0|[1-9][0-9]?) (0|[1-9][0-9]?)", outcome):
            seen, dropped = map(int, hit.groups())
            row.update(
                captured=seen,
                dropped=dropped,
                status="matched" if (seen, dropped) == (ENDPOINTS[i % 2][2], 0) else "mismatch",
            )
        elif outcome in {"returned", "summary", "file", "launch", "timeout", "traffic", "stop"}:
            if outcome in {"launch", "timeout", "traffic", "stop"} and (
                events[-1] != "fail monitor" or i != len(events) - 3
            ):
                raise ValueError("Unexpected continuation after monitor failure")
            row["status"] = outcome
        else:
            raise ValueError("Unknown monitor outcome")
        checks[slot] = row
    return {"probe_sha256": digest, "exit_code": code, "checks": checks, "cleanup": not code}


def counts(progress, code):
    result = decode(progress, code)
    passed = sum(row["status"] == "matched" for row in result["checks"].values())
    return (passed if result["cleanup"] else 0, len(SLOTS))


if __name__ == "__main__":
    scratch, dest = map(Path, sys.argv[1:3])
    text = (scratch / "progress").read_text("ascii")
    status = int(sys.argv[3])
    report = decode(text, status)
    for name, content in (
        ("progress.txt", text),
        ("result.json", json.dumps(report, indent=2) + "\n"),
    ):
        with (dest / name).open("x", encoding="ascii") as target:
            target.write(content)
    matched, total = counts(text, status)
    print(f"Verified {matched} of {total} directional captures")
    raise SystemExit(int(matched != total))
