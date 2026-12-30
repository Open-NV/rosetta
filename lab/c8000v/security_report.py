"""Replay a fixed C8000V security plan without access to a guest or raw output."""

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from .replay_routing import replay_rows

PLAN = Path(__file__).with_name("security.psv")
SHA256 = "ba5b438865403eb416d6805d6a5672eed1b9fd510c536835303f3c16deb5666b"
PACKAGES = {
    "none",
    "not-configured",
    "-",
    "unknown",
    "network-essentials",
    "network-advantage",
    "network-premier",
    "dna-essentials",
    "dna-advantage",
    "dna-premier",
}


def plan():
    raw = PLAN.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError("unexpected security plan")
    return [line.split("|") for line in raw.decode("ascii").splitlines()]


def replay(path):
    header, newline, data = Path(path).read_bytes().partition(b"\n")
    fields = header.decode("ascii").split("|")
    if not newline or len(fields) != 5 or fields[0] != "packages":
        raise ValueError("incomplete package header")
    packages = fields[1:]
    if packages != ["unstable"] * 4 and not set(packages) <= PACKAGES:
        raise ValueError("unrecognized package value")
    return packages, replay_rows(data, plan(), security=True)


def assemble(overrides=None):
    """Use only known plan lines unless an offline test explicitly overrides one."""
    overrides = overrides or {}
    steps = plan()
    if overrides.keys() - {step[0] for step in steps}:
        raise ValueError("unexpected setting identifier")
    depths = {"-": -1}
    lines = []
    for name, parent, _, command, _, _ in steps:
        line = overrides.get(name, command)
        if parent not in depths or line is None:
            continue
        depths[name] = depths[parent] + 1
        lines.append(" " * depths[name] + line)
    return "".join(line + "\n" for line in lines)


def selected(path):
    _, rows = replay(path)
    visible = {name: row["observed"] for name, row in rows.items()}
    for port in ("lan", "wan"):
        if rows[port]["grade"] == "preexisting" and visible[port + "-zone"]:
            del visible[port]
    return assemble(visible)


def summary(path):
    packages, rows = replay(path)
    grades = {name: row["grade"] for name, row in rows.items()}
    counts = Counter(grades.values())
    return {
        "perpetual": {"current": packages[0], "next": packages[1]},
        "subscription": {"current": packages[2], "next": packages[3]},
        "confirmed": counts["input"] + counts["alias"],
        "counts": dict(sorted(counts.items())),
        "by_id": grades,
    }


if __name__ == "__main__":
    print(json.dumps(summary(sys.argv[1]), indent=2))
