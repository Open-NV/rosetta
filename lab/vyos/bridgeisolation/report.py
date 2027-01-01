"""Decode only ordered, closed-set bridge isolation evidence."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from . import bundle
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from lab.vyos.bridgeisolation import bundle

EXPECTED = {"baseline": (1, 1), "one_isolated": (1, 1), "both_isolated": (0, 0), "restored": (1, 1)}
BOOT = ("login", "shell", "verified", "started")
FAILURE = re.compile(
    r"^fail (preflight|isolation|configure|commit|show|readback|topology|peer|cleanup|internal)$"
)
EVENT = re.compile(r"^(baseline|one_isolated|both_isolated|restored) ([01]) ([01])$")


def decode(progress: str, exit_code: int):
    if (
        not isinstance(progress, str)
        or not progress.isascii()
        or len(progress) > 4096
        or type(exit_code) is not int
        or not 0 <= exit_code <= 255
    ):
        raise ValueError("Invalid evidence envelope")
    rows = progress.splitlines()
    digest = hashlib.sha256(bundle.archive()).hexdigest()
    prefix = ["start " + digest, *BOOT]
    report = {
        "schema": "opennv.vyos.bridge-isolation.v1",
        "probe_sha256": digest,
        "exit_code": exit_code,
        "status": "failed",
        "last_step": "unidentified",
        "expected": {name: list(values) for name, values in EXPECTED.items()},
        "observations": {},
    }
    for expected in prefix:
        if not rows or rows[0] != expected:
            # A failure before guest startup is bounded to the last known boot milestone.
            return report
        rows.pop(0)
        report["last_step"] = expected.split(" ", 1)[0]

    order = list(EXPECTED)
    step = 0
    saw_cleanup = False
    saw_complete = False
    failure = None
    while rows:
        line = rows.pop(0)
        if line == "cleanup":
            if step != len(order) or saw_cleanup or saw_complete:
                raise ValueError("Invalid cleanup order")
            saw_cleanup = True
            report["last_step"] = "cleanup"
            continue
        if line == "complete":
            if not saw_cleanup or saw_complete:
                raise ValueError("Invalid completion order")
            saw_complete = True
            report["last_step"] = "complete"
            continue
        match = EVENT.fullmatch(line)
        if match:
            name, left, right = match.groups()
            if saw_cleanup or saw_complete or step >= len(order) or name != order[step]:
                raise ValueError("Invalid or out-of-order stage event")
            report["observations"][name] = [int(left), int(right)]
            report["last_step"] = name
            step += 1
            continue
        if FAILURE.fullmatch(line):
            if rows or saw_complete or exit_code == 0:
                raise ValueError("Invalid failure event order")
            failure = line[5:]
            report["failure"] = failure
            report["last_step"] = "failed"
            break
        if line == "exit 0":
            if rows or not saw_cleanup or not saw_complete or exit_code != 0:
                raise ValueError("Invalid guest exit")
            report["last_step"] = "exit"
            break
        raise ValueError("Unexpected evidence event")

    if failure:
        return report
    if step != len(order) or not saw_cleanup or not saw_complete or report["last_step"] != "exit":
        return report
    mismatches = [
        name
        for name, expected in EXPECTED.items()
        if report["observations"][name] != list(expected)
    ]
    report.update(
        status="mismatch" if mismatches else "matched",
        mismatch=int(bool(mismatches)),
        mismatches=mismatches,
    )
    return report


def counts(evidence):
    """Recheck the complete trial against the guest code before counting stages."""
    if not isinstance(evidence, dict) or not isinstance(evidence.get("observations"), dict):
        raise ValueError("Missing isolation observations")
    observed = evidence["observations"]
    if set(observed) != set(EXPECTED):
        raise ValueError("Incomplete isolation observations")
    digest = hashlib.sha256(bundle.archive()).hexdigest()
    events = ["start " + digest, *BOOT]
    for name in EXPECTED:
        values = observed[name]
        if (
            not isinstance(values, list)
            or len(values) != 2
            or any(type(value) is not int or value not in (0, 1) for value in values)
        ):
            raise ValueError("Invalid delivery observation")
        events.append(f"{name} {values[0]} {values[1]}")
    events.extend(["cleanup", "complete", "exit 0"])
    checked = decode("\n".join(events), 0)
    if {k: v for k, v in evidence.items() if k != "capture_time_utc"} != checked:
        raise ValueError("Unexpected probe, exit state or isolation result")
    total = len(EXPECTED)
    return total - len(checked["mismatches"]), total


def main():
    if len(sys.argv) != 4:
        raise SystemExit(2)
    scratch, capture_dir = Path(sys.argv[1]), Path(sys.argv[2])
    try:
        exit_code = int(sys.argv[3])
        report = decode((scratch / "progress").read_text("ascii"), exit_code)
    except (OSError, UnicodeError, ValueError):
        report = {
            "schema": "opennv.vyos.bridge-isolation.v1",
            "status": "invalid",
            "mismatch": None,
        }
    report["capture_time_utc"] = datetime.now(timezone.utc).isoformat()
    capture_dir.mkdir(parents=True, exist_ok=True)
    with (capture_dir / "trial.json").open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    print("VyOS bridge isolation", report["status"], "mismatch", report.get("mismatch"))
    return int(report["status"] != "matched")


if __name__ == "__main__":
    raise SystemExit(main())
