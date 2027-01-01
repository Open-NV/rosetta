"""Decode bounded, ordered bridge proxy ARP evidence."""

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
    from lab.vyos.bridgeproxy import bundle

EXPECTED = {"baseline": (0, 0, 1, 1), "proxy_arp_pvlan": (1, 1, 1, 1), "reverted": (0, 0, 1, 1)}
REPEATED = {
    name + suffix: bits
    for name, bits in EXPECTED.items()
    for suffix in ("", "_warm", "_reverse", "_arp")
}
BOOT = ("login", "shell", "verified", "started")
FAILURE = re.compile(
    r"^fail (preflight|isolation|configure|commit|show|readback|topology|peer|cleanup|internal)$"
)
EVENT = re.compile(
    r"^((?:baseline|proxy_arp_pvlan|reverted)(?:_warm|_reverse|_arp)?) ([01]) ([01]) ([01]) ([01])$"
)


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
    repeated = hashlib.sha256(bundle.archive(repeated=True)).hexdigest()
    current = rows[:1] == ["start " + repeated]
    digest = repeated if current else hashlib.sha256(bundle.archive()).hexdigest()
    wanted = REPEATED if current else EXPECTED
    report = {
        "schema": "opennv.vyos.bridge-proxy.v2" if current else "opennv.vyos.bridge-proxy.v1",
        "probe_sha256": digest,
        "exit_code": exit_code,
        "status": "failed",
        "last_step": "unidentified",
        "expected": {name: list(values) for name, values in wanted.items()},
        "observations": {},
    }
    for expected in ("start " + digest, *BOOT):
        if not rows or rows.pop(0) != expected:
            return report
        report["last_step"] = expected.split(" ", 1)[0]
    step = 0
    cleanup = complete = False
    failure = False
    order = list(wanted)
    while rows:
        line = rows.pop(0)
        if line == "cleanup":
            if step != len(order) or cleanup or complete:
                raise ValueError("Invalid cleanup order")
            cleanup = True
            report["last_step"] = "cleanup"
        elif line == "complete":
            if not cleanup or complete:
                raise ValueError("Invalid completion order")
            complete = True
            report["last_step"] = "complete"
        elif match := EVENT.fullmatch(line):
            name, *values = match.groups()
            if cleanup or complete or step >= len(order) or name != order[step]:
                raise ValueError("Invalid or out-of-order stage event")
            report["observations"][name] = [int(value) for value in values]
            report["last_step"] = name
            step += 1
        elif FAILURE.fullmatch(line):
            if complete or exit_code == 0 or rows not in ([], ["cleanup"]):
                raise ValueError("Invalid failure event order")
            report["failure"] = line[5:]
            if rows:
                rows.pop()
                report["last_step"] = "cleanup"
            else:
                report["last_step"] = "failed"
            failure = True
            break
        elif line == "exit 0":
            if rows or not cleanup or not complete or exit_code != 0:
                raise ValueError("Invalid guest exit")
            report["last_step"] = "exit"
            break
        else:
            raise ValueError("Unexpected evidence event")
    if failure:
        return report
    if step != len(order) or not cleanup or not complete or report["last_step"] != "exit":
        return report
    mismatches = [
        name for name, values in wanted.items() if report["observations"][name] != list(values)
    ]
    report.update(
        status="mismatch" if mismatches else "matched",
        mismatch=int(bool(mismatches)),
        mismatches=mismatches,
    )
    return report


def counts(evidence):
    current = isinstance(evidence, dict) and evidence.get("schema") == "opennv.vyos.bridge-proxy.v2"
    wanted = REPEATED if current else EXPECTED
    if (
        not isinstance(evidence, dict)
        or not isinstance(evidence.get("observations"), dict)
        or set(evidence["observations"]) != set(wanted)
    ):
        raise ValueError("Missing proxy ARP observations")
    digest = hashlib.sha256(bundle.archive(repeated=current)).hexdigest()
    events = ["start " + digest, *BOOT]
    for name, expected in wanted.items():
        values = evidence["observations"][name]
        if (
            not isinstance(values, list)
            or len(values) != 4
            or any(type(value) is not int or value not in (0, 1) for value in values)
        ):
            raise ValueError("Invalid delivery observation")
        events.append(name + " " + " ".join(map(str, values)))
    checked = decode("\n".join([*events, "cleanup", "complete", "exit 0"]), 0)
    if {key: value for key, value in evidence.items() if key != "capture_time_utc"} != checked:
        raise ValueError("Unexpected probe, exit state or proxy ARP result")
    total = len(wanted)
    return total - len(checked["mismatches"]), total


def main():
    if len(sys.argv) != 4:
        raise SystemExit(2)
    scratch, capture_dir = Path(sys.argv[1]), Path(sys.argv[2])
    try:
        report = decode((scratch / "progress").read_text("ascii"), int(sys.argv[3]))
    except (OSError, UnicodeError, ValueError):
        report = {"schema": "opennv.vyos.bridge-proxy.v1", "status": "invalid", "mismatch": None}
    report["capture_time_utc"] = datetime.now(timezone.utc).isoformat()
    capture_dir.mkdir(parents=True, exist_ok=True)
    with (capture_dir / "trial.json").open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    print("VyOS bridge proxy ARP", report["status"], "mismatch", report.get("mismatch"))
    return int(report["status"] != "matched")


if __name__ == "__main__":
    raise SystemExit(main())
