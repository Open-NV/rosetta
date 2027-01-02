"""Compare two isolated links using only counts, observed settings and command status."""

import argparse
import json
import re
from pathlib import Path

if __package__:
    from .replay_cdp_filter import parse_read
else:
    from replay_cdp_filter import parse_read

# Each tuple selects Capability, Software Version and Platform in that order.
ALL = (1, 1, 1)
GLOBAL = (0, 1, 0)
PORT = (1, 0, 1)
EXPECTED = {
    "baseline": (ALL, ALL),
    "global": (GLOBAL, GLOBAL),
    "override": (PORT, GLOBAL),
    "inherit": (GLOBAL, GLOBAL),
    "restored": (ALL, ALL),
}


def replay(data):
    if not data.endswith(b"\n") or len(data) > 4096 or not re.fullmatch(rb"[a-z0-9|, \n-]+", data):
        raise ValueError("Invalid CDP peer observations")
    rows = iter(data.decode("ascii")[:-1].split("\n"))
    result = {}
    for phase in EXPECTED:
        stage = {}
        if phase != "baseline":
            command = next(rows, "").split("|")
            if (
                command[:2] != ["command", phase]
                or len(command) != 3
                or command[2] not in {"accepted", "rejected", "error"}
            ):
                raise ValueError("Unexpected binding result")
            stage["command"] = command[2]
        stage["read"] = parse_read(next(rows, ""), phase)
        fields = next(rows, "").split("|")
        if len(fields) != 3 or fields[:2] != ["frames", phase]:
            raise ValueError("Missing CDP frame window")
        numbers = fields[2].split(" ")
        if len(numbers) != 8 or any(not re.fullmatch(r"0|[1-9][0-9]?", n) for n in numbers):
            raise ValueError("Invalid CDP counters")
        links = [list(map(int, numbers[:4])), list(map(int, numbers[4:]))]
        if any(max(link[1:]) > link[0] for link in links):
            raise ValueError("More occurrences than validated frames")
        stage["links"] = links
        result[phase] = stage
    if next(rows, None) is not None:
        raise ValueError("Extra CDP observations")
    return result


def counts(report):
    """Count matched two-link windows separately from the CLI readbacks."""
    passed = 0
    for phase, expected in EXPECTED.items():
        if phase != "baseline" and report[phase]["command"] != "accepted":
            continue
        if all(
            n >= 2 and fields == [n * flag for flag in flags]
            for (n, *fields), flags in zip(report[phase]["links"], expected, strict=True)
        ):
            passed += 1
    return passed, len(EXPECTED)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    args = parser.parse_args()
    try:
        evidence = replay(args.capture.read_bytes())
    except (OSError, ValueError):
        parser.error("Missing or invalid CDP peer capture")
    print(json.dumps(evidence, sort_keys=True))
