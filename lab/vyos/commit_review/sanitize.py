"""Redact guest reads to reviewed statements and enforce complete console framing."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shlex
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLANS = {
    "commit_review": {
        "discard": (0,),
        "revisions": (0,),
        "ipv4": (1, 2, 3),
        "ipv6": (4, 5, 6),
        "srv6": (9,),
        "snmp": (7, 8),
    },
    "bgp_review": {"ipv4": tuple(range(7)), "ipv6": (7, 8)},
    "icmp_review": {"ipv6": tuple(range(23))},
    "acl_review": {"ipv4": tuple(range(11)), "ipv6": tuple(range(11, 22))},
    "filter_review": {"ipv4": tuple(range(20)), "ipv6": tuple(range(20, 38))},
    "access_review": {
        "history": (0,),
        "operator": (1,),
        "openvpn": tuple(range(2, 10)),
        "wireguard": (10, 11),
    },
}
INPUTS = {
    "bgp_review": "4a814a2caec75b251179b962bd51dae73976f1ae93e081e79e33698f62c8e833",
    "commit_review": "0d3d5d765ef4c24bd5891a4ef524cee11b60cfa623aa265ff911bb3ce4ff5ed3",
    "access_review": "2bfe74c2809ed92564266bb09cf843bce9d1747c574d691bd26e761d523f4320",
    "icmp_review": "4ac9d5bfa943a1e20c937f0247c71d72a741be75e64d63569fb35af14f54f74b",
    "acl_review": "2561fe4dbc145cfaac45ed65f76b2368c1e986c4e3816c3fd55845358431b47c",
    "filter_review": "820663ac22ed3a8555ac99ab3567d58a0a792c11eb0e84dbe2e345a17f836303",
}
FIRST = "set system config-management commit-revisions "
OUTCOMES = {"prompt", "diagnostic", "warning"}


def require(value):
    if not value:
        raise ValueError("Unrecognized or incomplete VyOS review capture")


def inputs(plan):
    require(plan in PLANS)
    source = HERE.parent / plan / "candidate.set"
    if plan == "acl_review":
        source = HERE.parents[2] / "fixtures/devices/acl/vyos.cfg"
    data = source.read_bytes()
    require(hashlib.sha256(data).hexdigest() == INPUTS[plan])
    return [row for row in data.decode("ascii").splitlines() if row]


def sanitize(plan: str, raw: str, *, missing_monitor: bool = False):
    """Keep only known command tokens, optionally quoted as a complete word."""
    known = inputs(plan)
    # One signed live-CD default may precede both candidate values.
    whitelist_rows = (
        known if plan in {"filter_review", "acl_review", "icmp_review"} else known + [FIRST + "100"]
    )
    whitelist = {tuple(shlex.split(row)) for row in whitelist_rows}
    require(len(raw) < 131072 and raw.endswith("\n"))
    records = iter(raw.splitlines())

    def take(kind, tag=None):
        parts = next(records, "").split("\t")
        require(parts[0] == kind and len(parts) > 1)
        if tag is not None:
            require(parts[1] == tag)
        return parts[1:]

    def snapshot(tag):
        require(take("begin", tag) == [tag])
        rows = []
        unknown = 0
        seen = set()
        for line in records:
            if line == "end\t" + tag:
                if plan in {"filter_review", "acl_review", "icmp_review"}:
                    require(unknown == 0)
                return {"selected": rows, "unknown": unknown}
            require(line.startswith("row\t") and line.count("\t") == 1)
            item = line[4:]
            words = item.split(" ")
            tokens = tuple(
                w[1:-1] if len(w) >= 2 and w[0] in "\"'" and w[-1] == w[0] else w for w in words
            )
            if tokens not in whitelist:
                unknown += 1
                continue
            require(tokens not in seen)
            seen.add(tokens)
            rows.append(item)
        raise ValueError("Unterminated VyOS review capture")

    result = {
        "plan": plan,
        "candidate_sha256": INPUTS[plan],
        "baseline": snapshot("baseline"),
        "phases": {},
    }
    for stage, indices in PLANS[plan].items():
        states = []
        for idx in indices:
            record = take("set", stage)
            require(len(record) == 3 and record[1] == str(idx) and record[2] in OUTCOMES)
            states.append(record[2])
            if record[2] == "diagnostic":
                break
        outcome = take("commit", stage)
        require(len(outcome) == 2 and outcome[1] in OUTCOMES | {"discarded"})
        require((stage == "discard" or "diagnostic" in states) == (outcome[1] == "discarded"))
        result["phases"][stage] = {
            "set": states,
            "commit": outcome[1],
            "immediate": snapshot(stage + "-1"),
            "repeat": snapshot(stage + "-2"),
        }
    if missing_monitor:
        require(next(records, None) is None)
        result["monitor"] = "incomplete"
        return result
    monitor = take("monitor")
    require(
        len(monitor) == 1
        and re.fullmatch(r"(?:returned|(?:listening|unconfirmed)(?:-zero)?)", monitor[0])
    )
    require(next(records, None) is None)
    result["monitor"] = monitor[0]
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("plan", choices=PLANS)
    parser.add_argument("capture", type=Path)
    parser.add_argument(
        "--missing-monitor",
        action="store_true",
        help="Retain a failed trial ending immediately after the final configuration read",
    )
    args = parser.parse_args()
    with args.capture.open(encoding="ascii") as stream:
        data = sanitize(args.plan, stream.read(131072), missing_monitor=args.missing_monitor)
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    main()
