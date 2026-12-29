#!/usr/bin/env python3
"""Export only exact complete metric variants from private VyOS readback."""

from __future__ import annotations

import json
import re
import shlex
import sys
from pathlib import Path

from validate import EXPECTED, validate

START = "ROSETTA_METRIC_READBACK_START"
END = "ROSETTA_METRIC_READBACK_END"
INITIAL_START = "ROSETTA_METRIC_INITIAL_START"
INITIAL_END = "ROSETTA_METRIC_INITIAL_END"
ANSI = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07]*(?:\x07|\x1b\\))")
VARIANT_MARKER = re.compile(
    r"^ROSETTA_METRIC_VARIANT_(ACCEPTED|REJECTED):([1-8]):(LAB-METRIC-[A-Z0-9-]+)$"
)

# Candidate order is the serial execution order, which keeps rejection evidence
# tied to a stable index even when VyOS sorts its configuration readback.
VARIANTS = tuple(
    (EXPECTED[index], EXPECTED[index + 1], EXPECTED[index].split()[3])
    for index in range(0, len(EXPECTED), 2)
)
EXPECTED_TOKENS = {tuple(shlex.split(line)): line for pair in VARIANTS for line in pair[:2]}


def _tokens(line: str) -> tuple[str, ...] | None:
    try:
        return tuple(shlex.split(line, comments=False, posix=True))
    except ValueError as exc:
        raise ValueError("malformed shell quoting in configuration readback") from exc


def _scoped_rows(block: str) -> list[tuple[str, ...]]:
    rows = []
    for row in block.splitlines():
        tokens = _tokens(row.strip())
        if tokens and tokens[:3] == ("set", "policy", "route-map"):
            if len(tokens) > 3 and tokens[3].startswith("LAB-METRIC-"):
                rows.append(tokens)
    return rows


def _marker_outcomes(raw: str) -> dict[int, tuple[str, str]]:
    outcomes: dict[int, tuple[str, str]] = {}
    marker_order = []
    for row in raw.splitlines():
        line = ANSI.sub("", row).strip()
        if not line.startswith("ROSETTA_METRIC_VARIANT_"):
            continue
        match = VARIANT_MARKER.fullmatch(line)
        if not match:
            raise ValueError("malformed metric outcome marker")
        status, index_text, name = match.groups()
        index = int(index_text)
        if index in outcomes:
            raise ValueError("duplicate metric outcome marker")
        outcomes[index] = status, name
        marker_order.append(index)
    if set(outcomes) != set(range(1, 9)):
        raise ValueError("metric outcomes are missing or incomplete")
    if marker_order != list(range(1, 9)):
        raise ValueError("metric outcome markers are out of order")
    for index, (_, _, name) in enumerate(VARIANTS, start=1):
        if outcomes[index][1] != name:
            raise ValueError("metric outcome marker index/name mismatch")
    return outcomes


def sanitize(scratch: Path, output: Path) -> tuple[str, ...]:
    candidate = scratch / "metric.set"
    validate(candidate)
    raw_path = scratch / "metric.raw.txt"
    raw = ANSI.sub("", raw_path.read_text(encoding="utf-8"))
    raw = raw.replace("\r\n", "\n").replace("\r", "\n")
    if raw.count(START) != 1 or raw.count(END) != 1:
        raise ValueError("metric readback markers are missing or duplicated")
    start, end = raw.index(START), raw.index(END)
    if start >= end:
        raise ValueError("metric readback markers are reversed")
    if raw.count(INITIAL_START) != 1 or raw.count(INITIAL_END) != 1:
        raise ValueError("initial metric scope markers are missing or duplicated")
    before, after = raw.index(INITIAL_START), raw.index(INITIAL_END)
    if not before < after < start:
        raise ValueError("initial metric scope markers are reversed")
    initial = raw[before + len(INITIAL_START) : after]
    if _scoped_rows(initial):
        raise ValueError("fixed metric namespace existed before the trial")

    outcomes = _marker_outcomes(raw[after + len(INITIAL_END) : start])
    block = raw[start + len(START) : end]
    observed_rows = _scoped_rows(block)
    if len(observed_rows) != len(set(observed_rows)):
        raise ValueError("duplicate metric readback statement")
    unexpected = set(observed_rows) - set(EXPECTED_TOKENS)
    if unexpected:
        raise ValueError("unexpected route-map metric statement")
    observed = {tokens: EXPECTED_TOKENS[tokens] for tokens in observed_rows}

    expected_accepted = set()
    for index, (metric, action, _) in enumerate(VARIANTS, start=1):
        status, _ = outcomes[index]
        if status == "ACCEPTED":
            expected_accepted.update((tuple(shlex.split(metric)), tuple(shlex.split(action))))
        elif status != "REJECTED":
            raise ValueError("unknown metric outcome")
    if set(observed) != expected_accepted:
        raise ValueError("metric outcomes disagree with complete configuration readback")
    accepted_count = sum(outcomes[index][0] == "ACCEPTED" for index in outcomes)
    if accepted_count == 0 or not observed:
        raise ValueError("no metric variant was confirmed by configuration readback")

    # Preserve device order. Only quote and whitespace normalization is allowed.
    canonical = tuple(EXPECTED_TOKENS[tokens] for tokens in observed_rows)
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError("metric capture directory is not empty")
    (output / "running-readback.set").write_text(
        "".join(line + "\n" for line in canonical), encoding="ascii"
    )
    evidence = {
        "phase": "metric",
        "ordering": "device order with quotes and whitespace normalized",
        "readback_statement_count": len(canonical),
        "accepted_variant_count": accepted_count,
        "rejected_variant_count": 8 - accepted_count,
        "variant_outcomes": [
            {"index": index, "name": outcomes[index][1], "status": outcomes[index][0].lower()}
            for index in range(1, 9)
        ],
        "export_scope": "exact complete route-map metric/action pairs from fixed plan",
        "metric_behavior_asserted": False,
        "traffic_generated": False,
    }
    (output / "provenance.json").write_text(
        json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="ascii"
    )
    raw_path.unlink()
    return canonical


def main() -> int:
    try:
        if len(sys.argv) != 3:
            raise ValueError("usage")
        rows = sanitize(Path(sys.argv[1]), Path(sys.argv[2]))
    except (OSError, UnicodeError, ValueError):
        print("VyOS metric readback failed strict allowlist validation.", file=sys.stderr)
        return 1
    print(f"Exported {len(rows)} allowlisted metric statements.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
