"""Replay the small, sanitized package and inactive capture survey."""

import json
import re
import sys
from collections import Counter
from pathlib import Path

from opennv_rosetta.capture_plan import parse_capture_plan

POINTS = {"LAB-CAP": (1, "both", 10), "ROSE2": (2, "in", 5)}
PASSES = ("first", "second")
LABEL = r"(?:none|not-configured|-|default|base|unknown|(?:dna|network)-(?:essentials|advantage|premier))"
POINT = r"(?:LAB-CAP|ROSE2)"
EPC = re.compile(
    rf"point:{POINT}|interface:[12]:(?:both|in|out)|status:(?:active|inactive|stopped)"
    rf"|buffer:(?:circular|linear)|size:(?:10|5)|match-any|hosts|address-pair"
    rf"|config:{POINT}:(?:interface:[12]:(?:both|in|out)|hosts|(?:circular|linear|size):(?:5|10)|other)"
    r"|capture-unavailable|section|other-setting"
)
FACTS = {
    "version": re.compile(
        rf"xe-17\.18\.5|c8000v|autonomous|controller-managed|package-heading"
        rf"|(?:perpetual|subscription):(?:unparsed|{LABEL}:{LABEL})|(?:level|next):{LABEL}"
    ),
    "summary": re.compile(rf"usage-heading|no-usage|other-in-use|in-use:{LABEL}"),
    "boot": re.compile(rf"boot-unparsed|boot:{LABEL}(?::{LABEL})?"),
    "epc": EPC,
}
CONTROL = {"accepted", "error", "rejected"}
OTHER = {"empty", "unrecognized", "notice", "diagnostic"}


def setup(name):
    """The three attempted commands for this point. No packet operations."""
    port, direction, size = POINTS[name]
    return (
        f"monitor capture {name} interface GigabitEthernet {port} {direction}\n"
        f"monitor capture {name} match ipv4 host 192.0.2.10 host 198.51.100.10\n"
        f"monitor capture {name} buffer circular size {size}\n"
    )


def rows(path, *, points_only=False):
    expected = (
        []
        if points_only
        else [(p, kind) for p in PASSES for kind in ("version", "summary", "boot")]
    )
    for name in POINTS:
        expected.append((name, "setup"))
        expected.extend((name, p + "-" + kind) for p in PASSES for kind in ("parameter", "status"))
        expected.extend(((name, "cleanup"), (name, "after")))
    return _read_rows(path, expected)


def _read_rows(path, expected):
    with Path(path).open("rb") as stream:
        raw = stream.read(65537)
    if len(raw) > 65536 or not raw.endswith(b"\n") or not re.fullmatch(rb"[-a-zA-Z0-9.|:\n]+", raw):
        raise ValueError("invalid survey input")
    lines = raw.decode("ascii").splitlines()
    if len(lines) != len(expected):
        raise ValueError("incomplete survey")
    parsed = {}
    for label, line in zip(expected, lines, strict=True):
        kind = label[1]
        parts = line.split("|")
        facts = parts[2:]
        if tuple(parts[:2]) != label or not facts:
            raise ValueError("unexpected survey row")
        if kind in ("setup", "cleanup"):
            if len(facts) != (3 if kind == "setup" else 1) or not set(facts) <= CONTROL:
                raise ValueError("invalid command status")
        else:
            allowed = FACTS.get(kind, EPC)
            if any(f not in OTHER and not allowed.fullmatch(f) for f in facts):
                raise ValueError("invalid survey fact")
            if len(facts) > 1 and set(facts) & {"empty", "unrecognized"}:
                raise ValueError("conflicting survey result")
        parsed[label] = facts
    return parsed


def _packages(version):
    """A missing, ambiguous or unsupported label is never a license finding."""
    if version.count("package-heading") != 1 or "diagnostic" in version or "notice" in version:
        return None
    result = {}
    for kind, stack in (("perpetual", "network"), ("subscription", "dna")):
        pairs = [fact.split(":")[1:] for fact in version if fact.startswith(kind + ":")]
        if len(pairs) != 1 or len(pairs[0]) != 2:
            return None
        current, next_boot = pairs[0]
        for item in (current, next_boot):
            if item not in {
                "none",
                "-",
                "not-configured",
                "base",
                "default",
            } and not item.startswith(stack + "-"):
                return None
        result[kind] = {"current": current, "next_boot": next_boot}
    return result


def levels(path):
    """Read the standalone two-pass check. Usage never supplies a missing package."""
    kinds = ("version", "summary")
    data = _read_rows(path, [(p, kind) for p in PASSES for kind in kinds])
    stable = {kind: data["first", kind] == data["second", kind] for kind in kinds}
    version = data["first", "version"] if stable["version"] else []
    usage = data["first", "summary"] if stable["summary"] else []
    modes = [v for v in version if v in {"autonomous", "controller-managed"}]
    identified = all(version.count(key) == 1 for key in ("c8000v", "xe-17.18.5"))
    clean = not OTHER.intersection(version)
    observed = usage.count("usage-heading") == 1 and not OTHER.intersection(usage)
    records = [item for item in usage if item != "usage-heading"]
    if "no-usage" in records and len(records) != 1:
        observed = False
    return {
        "stable": stable,
        "matched_platform_and_release": identified and clean,
        "reported_mode": modes[0] if clean and len(modes) == 1 else None,
        "reported_packages": _packages(version)
        if clean and identified and len(modes) == 1
        else None,
        "usage_observations": records if observed and records else None,
    }


def _point(data, name):
    port, direction, size = POINTS[name]
    parameters = [data[name, p + "-parameter"] for p in PASSES]
    states = [data[name, p + "-status"] for p in PASSES]
    desired = Counter(
        [
            f"config:{name}:interface:{port}:{direction}",
            f"config:{name}:hosts",
            f"config:{name}:circular:{size}",
        ]
    )
    setup_ok = data[name, "setup"] == ["accepted"] * 3
    matches = setup_ok and all(Counter(items) == desired for items in parameters)
    # A status view can corroborate the point and buffer. An address pair
    # alone cannot establish the protocol, masks or match clause.
    expected = Counter(
        [
            f"point:{name}",
            f"interface:{port}:{direction}",
            "status:inactive",
            "buffer:circular",
            f"size:{size}",
        ]
    )
    status_ok = (
        setup_ok
        and states[0] == states[1]
        and all(
            Counter(x for x in state if x not in {"section", "hosts", "address-pair"}) == expected
            for state in states
        )
    )
    return {
        "setup_accepted": setup_ok,
        "parameters_match_twice": matches,
        "repeated_parameter_labels": sorted(
            fact for fact in desired if all(items.count(fact) == 1 for items in parameters)
        ),
        "repeated_status_labels": sorted(
            fact for fact in expected if all(items.count(fact) == 1 for items in states)
        ),
        "status_views_identical": states[0] == states[1],
        "inactive_target_and_buffer_match_twice": status_ok,
        "cleanup_accepted": data[name, "cleanup"] == ["accepted"],
        "post_cleanup_observation": data[name, "after"],
        "plan_from_parameters": parse_capture_plan("iosxe", setup(name)) if matches else None,
    }


def checkpoint(path):
    """Replay just the completed point queries. Never infer package or full-run success."""
    data = rows(path, points_only=True)
    return {name: _point(data, name) for name in POINTS}


def summary(path):
    """Keep reported software, requested settings and runtime state distinct."""
    data = rows(path)
    same = {
        kind: data["first", kind] == data["second", kind] for kind in ("version", "summary", "boot")
    }
    version = data["first", "version"] if same["version"] else []
    return {
        "stable": same,
        "reported_packages": _packages(version),
        "points": {name: _point(data, name) for name in POINTS},
    }


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--levels":
        print(json.dumps(levels(sys.argv[2]), indent=2, sort_keys=True))
        raise SystemExit(0)
    if len(sys.argv) == 3 and sys.argv[1] == "--points":
        print(json.dumps(checkpoint(sys.argv[2]), indent=2, sort_keys=True))
        raise SystemExit(0)
    if len(sys.argv) != 2:
        raise SystemExit(
            "usage: python -m lab.c8000v.survey_report [--points | --levels] SURVEY.psv"
        )
    print(json.dumps(summary(sys.argv[1]), indent=2, sort_keys=True))
