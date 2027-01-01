"""Offline replay of the fixed WEB4/WEB6 Ethernet experiment. No device access."""

import json
import sys
from collections import deque
from pathlib import Path

from lab.c8000v.acl_portable_peer import CASES, FAMILIES, PHASES
from lab.eos.link.acl_frames import ORDERING, validate
from opennv_rosetta import check_sonic_acl
from opennv_rosetta.native import decode_json

PLAN = Path(__file__).with_name("c8000v") / "acl-portable.psv"
BOUND = {"attached", "reapplied", *ORDERING}
PERMITTED = {"udp-5300", "udp-5305", "udp-5310", "tcp-443", "reverse"}


def require(ok):
    if not ok:
        raise ValueError("Incomplete or inconsistent ACL observations")


def _plan():
    stages = {name: [] for name in PHASES}
    rules = {}
    for line in PLAN.read_text(encoding="ascii").splitlines():
        phase, key, parent, command = line.split("|")
        stages[phase].append("cmd|" + key + "|accepted")
        if phase == "attached" and "access-list" in parent:
            rules.setdefault(parent, []).append(command)
    return stages, rules


def _same_rule(expected, observed):
    # IOS XE can move IPv6 sequence numbers to the beginning. Never
    # invent a missing sequence or accept a renumbered rule.
    body, sep, number = expected.partition(" sequence ")
    choices = (expected, f"sequence {number} {body}") if sep else (expected,)
    return " ".join(observed.lower().split()).replace(" eq https", " eq 443") in choices


def _read(rows, label, phase, rules):
    require(rows.popleft() == f"read|{label}|ok")
    seen = {}
    bindings = []
    parent = None
    while rows and rows[0].startswith(("bind|", "head|", "ace|")):
        row = rows.popleft()
        if row.startswith("bind|"):
            bindings.append(row)
            parent = None
        elif row.startswith("head|"):
            parent = row.removeprefix("head|")
            require(parent in rules and parent not in seen)
            seen[parent] = []
        elif row.startswith("ace| "):
            require(parent in seen)
            seen[parent].append(row.removeprefix("ace|"))
        else:
            raise ValueError("Unrecognized ACL entry")
    expected = (
        {"bind|1| ip access-group WEB4 in", "bind|1| ipv6 traffic-filter WEB6 out"}
        if phase in BOUND
        else set()
    )
    require(len(bindings) == len(set(bindings)) and set(bindings) <= expected)
    require(seen.keys() == (set() if phase == "unbound" else rules.keys()))
    # Keep omissions distinct from changed rules. Only an ordered subset can
    # be reported as incomplete. Extra, reordered or unknown entries are invalid.
    missing = [row.split("|")[-1].strip() for row in sorted(expected - set(bindings))]
    for parent, entries in seen.items():
        pending = deque(entries)
        for expected_rule in rules[parent]:
            if pending and _same_rule(expected_rule, pending[0]):
                pending.popleft()
            else:
                missing.append(expected_rule)
        require(not pending)
    return {label: missing} if missing else {}


def iosxe(raw):
    """Verify preflight, commands, two independent configuration reads and all phases."""
    stages, rules = _plan()
    rows = deque(raw.splitlines())
    try:
        require(rows.popleft() == "version|1" and rows.popleft() == "read|before|ok")
        observations = {}
        for phase in PHASES:
            for expected in stages[phase]:
                require(rows.popleft() == expected)
            gaps = _read(rows, phase, phase, rules)
            fields = rows.popleft().split("|")
            require(len(fields) == 24 and fields[:2] == ["traffic", phase])
            require(fields[2] in ("0", "1") and fields[-1] in ("0", "1"))
            require(all(n in ("0", "1", "2", "3") for n in fields[3:-1]))
            observations[phase] = {
                "ready": fields[2] == "1",
                "counts": list(map(int, fields[3:-1])),
                "duplicates": fields[-1] == "1",
            }
            gaps.update(_read(rows, phase + "-late", phase, rules))
            if gaps:
                observations[phase]["incomplete_reads"] = gaps
        require(not rows)
        return observations
    except IndexError as exc:
        raise ValueError("Truncated ACL report") from exc


def eos(raw):
    from lab.eos.link.acl_traffic import selected

    report = decode_json(raw)
    require(report.keys() == {"complete", "network_mode", "phases"})
    require(report["complete"] is True and report["network_mode"] == "none")
    require(report["phases"].keys() == set(PHASES + ORDERING))
    observations = {}
    for phase in PHASES + ORDERING:
        entry = report["phases"][phase]
        require(entry.keys() == {"selected", "traffic"})
        require(selected(entry["selected"], phase) == entry["selected"])
        observations[phase] = validate(entry["traffic"])
    return observations


def sonic(raw):
    """Compare what VS programmed with observations on the two remote links."""
    from lab.sonic.acl_portable import forward, run

    report = decode_json(raw)
    require(report["network"] == "none" and report["removed"] is True)
    require(report["image_config_id"] == run.IMAGE and report["forwarding_tested"] is True)
    trial = report["observation"]
    require(trial["interfaces"] == forward.INTERFACES)
    installation = trial["installation"]
    status = check_sonic_acl(run.PLAN.read_text(), json.dumps(installation))
    require(status["passed_known_checks"] and installation["asic_counts"]["ACL_ENTRY"] == 6)
    require(trial["phases"].keys() == set(PHASES))
    observations = {}
    for phase in PHASES:
        row = trial["phases"][phase]
        require(row["entries"] == (6 if phase in BOUND else 0))
        observations[phase] = validate(row["traffic"])
        counters = row["cpu_port"]
        require(counters["ingress"] == 60 and counters["egress"] == sum(row["traffic"]["counts"]))
    return observations


def compare(observations):
    """Use independently declared outcomes, including delivery before and after removal."""
    require(tuple(observations) in (PHASES, PHASES + ORDERING))
    incomplete = {}
    differences = []
    received = 0
    for phase, row in observations.items():
        incomplete.update(row.get("incomplete_reads", {}))
        require(row["ready"] is True and row["duplicates"] is False)
        if "drops" in row:
            require(row["drops"] == 0)
        require(len(row["counts"]) == len(CASES) * len(FAMILIES))
        for i, family in enumerate(FAMILIES):
            for j, case in enumerate(CASES):
                expected = 3 if phase not in BOUND or case in PERMITTED else 0
                if phase == "early" and case in {"tcp-443", "udp-5300"}:
                    expected = 0
                actual = row["counts"][i * len(CASES) + j]
                require(type(actual) is int and actual in range(4))
                received += actual
                if actual != expected:
                    differences.append(
                        {
                            "phase": phase,
                            "family": family,
                            "case": case,
                            "expected": expected,
                            "received": actual,
                        }
                    )
    return {
        "sent": 3 * len(observations) * len(CASES) * len(FAMILIES),
        "received": received,
        "differences": differences,
        **({"incomplete_reads": incomplete} if incomplete else {}),
    }


def main(args):
    readers = {"eos": eos, "iosxe": iosxe, "sonic": sonic}
    if len(args) != 2 or args[0] not in readers:
        print("Use python -m lab.acl_delivery {eos|iosxe|sonic} CAPTURE", file=sys.stderr)
        return 2
    try:
        raw = Path(args[1]).read_text(encoding="ascii")
        result = compare(readers[args[0]](raw))
    except (ValueError, OSError, KeyError, TypeError, AttributeError, RuntimeError):
        print("Invalid or incomplete traffic evidence", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    if "incomplete_reads" in result:
        return 2
    return int(bool(result["differences"]))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
