"""Check the three fixed EPC trials without starting a guest or reading any packet."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

POINTS = {"IN1": (1, "in", 5), "OUT2": (2, "out", 10), "REV2": (2, "in", 5)}
ROWS = (
    "warm",
    "before",
    "port",
    "hosts",
    "buffer",
    "limit",
    "first-parameters",
    "first-status",
    "second-parameters",
    "second-status",
    "start",
    "active",
    "control",
    "control-count",
    "match",
    "match-count",
    "stop",
    "stopped",
    "final-count",
    "clear",
    "clear-count",
    "remove",
    "after",
)
WIRE = {"warm", "control", "match"}
CONFIG = r"config:(?:IN1|OUT2|REV2):"
INTERFACE = r"interface:[12]:(?:in|out|both)"
SETTINGS = re.compile(
    rf"{CONFIG}(?:{INTERFACE}|forward|reverse|other|(?:buffer|limit)"
    r"(?::(?:size|circular|linear|duration|packet-length|packets|pps|[0-9]{1,5})){1,9})"
)
STATE = re.compile(
    rf"point:(?:IN1|OUT2|REV2)|{INTERFACE}|status:(?:active|inactive|stopped)"
    r"|buffer:(?:linear|circular)|size:[0-9]{1,3}|duration:[0-9]{1,5}"
    r"|section|unlimited|(?:forward|reverse)-pair"
)
COUNTS = re.compile(r"(?:kib|packets|dropped):[0-9]{1,6}|statistic")
RESPONSES = {"empty", "absent", "unknown", "diagnostic", "transition"}
VERSION = ["guest", "version", "xe-17.18.5", "c8000v", "autonomous"]


def setup(point: str) -> str:
    """Requested setup in the exact spelling sent to the virtual router."""
    port, side, size = POINTS[point]
    src, dst = "192.0.2.53", "198.51.100.10"
    if point == "REV2":
        src, dst = dst, src
    return (
        f"monitor capture {point} interface GigabitEthernet {port} {side}\n"
        f"monitor capture {point} match ipv4 host {src} host {dst}\n"
        f"monitor capture {point} buffer circular size {size}\n"
        f"monitor capture {point} limit duration 60\n"
    )


def _clear_response(facts):
    # A confirmed disposal still requires a separate zero counter. Other
    # console lines remain visible in the unclassified lines check.
    known = [f for f in facts if f != "unknown"]
    return known in (["confirmed-clear"], ["confirmed-clear", "transition"])


def _read(point, key, fields):
    if key in WIRE:
        if (
            fields[:3] != ["wire", point, key]
            or len(fields) != 7
            or not all(re.fullmatch(r"[0-9]{1,2}", f) for f in fields[3:6])
            or fields[6] not in {"0", "1"}
        ):
            raise ValueError("Invalid isolated link counts")
        return list(map(int, fields[3:]))
    if fields[:2] != [point, key] or len(fields) < 3:
        raise ValueError("Missing or misplaced EPC observation")
    facts = fields[2:]
    if len(facts) > 1 and {"empty", "absent"}.intersection(facts):
        raise ValueError("Conflicting EPC observation")
    if key == "clear" and _clear_response(facts):
        return facts
    pattern = None
    if key.endswith("-parameters"):
        pattern = SETTINGS
    elif key.endswith("-status") or key in {"active", "stopped", "before", "after"}:
        pattern = STATE
    elif key.endswith("-count"):
        pattern = COUNTS
    if any(item not in RESPONSES and not (pattern and pattern.fullmatch(item)) for item in facts):
        raise ValueError("Unrecognized EPC label")
    return facts


def _report(name, data):
    port, direction, size = POINTS[name]
    reverse = name == "REV2"
    hosts = "reverse" if reverse else "forward"
    interface = f"interface:{port}:{direction}"
    prefix = f"config:{name}:"
    required = [prefix + interface, prefix + hosts, prefix + "limit:duration:60"]
    parameters = [
        Counter(required + [prefix + mode])
        for mode in (f"buffer:circular:size:{size}", f"buffer:size:{size}:circular")
    ]
    exact = all(Counter(data[f"{which}-parameters"]) in parameters for which in ("first", "second"))

    def status(key, expected):
        facts = [item for item in data[key] if item not in {"section", "unlimited", "unknown"}]
        core = [f"point:{name}", interface, "buffer:circular", f"size:{size}", "duration:60"]
        return any(
            Counter(facts) == Counter(core + [f"status:{value}"] + extra)
            for value in expected
            for extra in ([], [hosts + "-pair"])
        )

    def counter(key, n):
        ignored = {"statistic", "unknown"} if key == "clear-count" else {"statistic"}
        facts = [item for item in data[key] if item not in ignored]
        return Counter(facts) == Counter([f"kib:{size * 1024}", f"packets:{n}", "dropped:0"])

    def actions(*keys):
        return all(data[k] in (["empty"], ["transition"]) for k in keys)

    # Preserve a separate failure when additional status text did not
    # match a known label. Named fields and counters stand on their own.
    unclassified = {}
    for key, row in data.items():
        count = row.count("unknown") + row.count(prefix + "other")
        if count:
            unclassified[key] = count
    checks = {
        "all_lines_classified": not unclassified,
        "empty_before": data["before"] in (["empty"], ["absent"]),
        "setup": actions("port", "hosts", "buffer", "limit"),
        "parameters_twice": exact,
        "inactive_twice": all(status(f"{p}-status", ("inactive",)) for p in ("first", "second")),
        "warm": data["warm"] == [1, 0, 1, 0],
        "active": actions("start") and status("active", ("active",)),
        "controls_delivered": data["control"] == ([2, 2, 0, 0] if reverse else [0, 2, 2, 0]),
        "controls_excluded": counter("control-count", 0),
        "matches_delivered": data["match"] == ([0, 0, 3, 0] if reverse else [3, 0, 0, 0]),
        "matches_counted": counter("match-count", 3),
        "stopped": actions("stop") and status("stopped", ("inactive", "stopped")),
        "count_preserved": counter("final-count", 3),
        "cleared": (actions("clear") or _clear_response(data["clear"]))
        and counter("clear-count", 0),
        "removed": actions("remove") and data["after"] in (["empty"], ["absent"]),
    }
    selection = (
        "warm",
        "active",
        "controls_delivered",
        "controls_excluded",
        "matches_delivered",
        "matches_counted",
        "count_preserved",
    )
    return {
        "checks": checks,
        "traffic_counts_matched": all(checks[k] for k in selection),
        "unclassified_lines": unclassified,
        "passed": all(checks.values()),
    }


def summary(path: Path) -> dict:
    with Path(path).open("rb") as stream:
        payload = stream.read(65537)
    if (
        len(payload) > 65536
        or not payload.endswith(b"\n")
        or not re.fullmatch(rb"[-A-Za-z0-9.:|\n]+", payload)
    ):
        raise ValueError("Invalid EPC observation file")
    lines = payload.decode("ascii").splitlines()
    if len(lines) != 1 + len(ROWS) * len(POINTS) or lines[0].split("|") != VERSION:
        raise ValueError("Incomplete EPC observations or wrong guest release")
    rows = iter(lines[1:])
    return {
        point: _report(point, {key: _read(point, key, next(rows).split("|")) for key in ROWS})
        for point in POINTS
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", type=Path)
    args = parser.parse_args()
    try:
        report = summary(args.observations)
    except (OSError, ValueError):
        parser.error("Cannot read or validate EPC observations")
    print(json.dumps(report, indent=2))
    return int(not all(item["passed"] for item in report.values()))


if __name__ == "__main__":
    raise SystemExit(main())
