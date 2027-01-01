"""Validate the fixed DHCPv6 prefix-delegation command projection."""

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

PLAN = "7e23df076589f73dd08edfb9e69cb19d73fec35ae083d672b0343fe222fd9767"
PATH = Path(__file__).with_name("dhcpv6-pd.psv")
_RECORD = re.compile(rb"([a-z0-9-]+)\|(accepted|rejected|error|parent-rejected)\|([01])\|([01])")


def rows():
    """Return rows only when the reviewed plan bytes still match the pin."""
    spec = PATH.read_bytes()
    if hashlib.sha256(spec).hexdigest() != PLAN:
        raise ValueError("Unexpected DHCPv6 PD plan")
    if not spec.endswith(b"\n") or not spec.isascii():
        raise ValueError("Malformed DHCPv6 PD plan")
    result = [line.split("|") for line in spec.decode("ascii").splitlines()]
    if any(len(row) != 3 or not re.fullmatch(r"[a-z0-9-]+", row[0]) for row in result):
        raise ValueError("Malformed DHCPv6 PD plan")
    return result


def replay(raw: bytes):
    """Return bounded outcomes without including command or device text."""
    if not isinstance(raw, bytes) or len(raw) > 4096 or not raw.endswith(b"\n"):
        raise ValueError("Expected a complete DHCPv6 PD projection")
    if not raw.isascii() or any(ch != 10 and not 32 <= ch <= 126 for ch in raw):
        raise ValueError("Malformed DHCPv6 PD projection")
    expected = rows()
    lines = raw[:-1].split(b"\n")
    if len(lines) != len(expected):
        raise ValueError("Missing or extra DHCPv6 PD results")

    outcomes = {}
    counts = Counter()
    parent_states = {}
    for (key, parent, _), line in zip(expected, lines, strict=True):
        match = _RECORD.fullmatch(line)
        if match is None or match[1].decode("ascii") != key:
            raise ValueError("Unexpected DHCPv6 PD result")
        status = match[2].decode("ascii")
        before, after = match[3] == b"1", match[4] == b"1"
        if status != "accepted" and (before or after):
            raise ValueError("Contradictory DHCPv6 PD result")
        if status == "parent-rejected" and not parent:
            raise ValueError("Global DHCPv6 PD command has no parent")
        if parent:
            parent_states.setdefault(parent, set()).add(status == "parent-rejected")
        if status == "accepted":
            outcome = "matched" if before and after else "changed" if before != after else "missing"
        else:
            outcome = status
        outcomes[key] = outcome
        counts[outcome] += 1
    if any(len(states) != 1 for states in parent_states.values()):
        raise ValueError("Inconsistent DHCPv6 PD parent result")
    return {"counts": dict(counts), "by_id": outcomes}


if __name__ == "__main__":
    try:
        report = replay(Path(sys.argv[1]).read_bytes())
    except (IndexError, OSError, ValueError):
        print("Invalid DHCPv6 PD projection", file=sys.stderr)
        raise SystemExit(2)
    print(json.dumps(report, sort_keys=True))
