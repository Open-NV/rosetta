"""Validate the fixed DHCPv6 prefix-delegation command projection."""

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

PLAN = "7e23df076589f73dd08edfb9e69cb19d73fec35ae083d672b0343fe222fd9767"
EXTRA = "13c03b9cff26d347326ce94a131b8395323b33bcb8b7536b3335d60f497f230f"
PATH = Path(__file__).with_name("dhcpv6-pd.psv")
_RECORD = re.compile(rb"([a-z0-9-]+)\|(accepted|rejected|error|parent-rejected)\|([^|]+)\|([^|]+)")


def rows(*, initial=False):
    """Return rows only when the reviewed plan bytes still match the pin."""
    spec = PATH.read_bytes()
    if hashlib.sha256(spec).hexdigest() != PLAN:
        raise ValueError("Unexpected DHCPv6 PD plan")
    if not initial:
        extra = PATH.with_name("dhcpv6-iaid.psv").read_bytes()
        if hashlib.sha256(extra).hexdigest() != EXTRA:
            raise ValueError("Unexpected IAID plan")
        spec += extra
    if not spec.endswith(b"\n") or not spec.isascii():
        raise ValueError("Malformed DHCPv6 PD plan")
    result = [line.split("|") for line in spec.decode("ascii").splitlines()]
    if any(len(row) != 3 or not re.fullmatch(r"[a-z0-9-]+", row[0]) for row in result):
        raise ValueError("Malformed DHCPv6 PD plan")
    return result


def variants(command):
    """Enumerate only known synthetic alternatives, never arbitrary device output."""
    match = re.fullmatch(r"(.+) iaid (\S+)( lifetime .+)?", command)
    if not match:
        return {}
    start, value, lifetime = match.groups()
    suffix = lifetime or ""
    options = {"omitted": start + suffix}
    numbers = {int(value, 16)}
    if value.isdecimal():
        numbers.add(int(value))
    for number in sorted(numbers):
        if number > 0xFFFFFFFF:
            continue
        for text in (f"{number:x}", f"{number:08x}", str(number)):
            for token in (text, text.upper(), "0x" + text, "0x" + text.upper()):
                candidate = start + " iaid " + token + suffix
                if candidate != command:
                    options["id-" + token] = candidate
    return options


def replay(raw: bytes, *, initial=False):
    """Return bounded outcomes without including command or device text."""
    if not isinstance(raw, bytes) or len(raw) > 4096 or not raw.endswith(b"\n"):
        raise ValueError("Expected a complete DHCPv6 PD projection")
    if not raw.isascii() or any(ch != 10 and not 32 <= ch <= 126 for ch in raw):
        raise ValueError("Malformed DHCPv6 PD projection")
    expected = rows(initial=initial)
    lines = raw[:-1].split(b"\n")
    if len(lines) != len(expected):
        raise ValueError("Missing or extra DHCPv6 PD results")

    outcomes = {}
    counts = Counter()
    parent_states = {}
    for (key, parent, command), line in zip(expected, lines, strict=True):
        match = _RECORD.fullmatch(line)
        if match is None or match[1].decode("ascii") != key:
            raise ValueError("Unexpected DHCPv6 PD result")
        status = match[2].decode("ascii")
        before, after = match[3].decode("ascii"), match[4].decode("ascii")
        allowed = {"0", "1"}
        if not initial:
            allowed.update(variants(command))
        if before not in allowed or after not in allowed:
            raise ValueError("Unexpected DHCPv6 PD readback")
        if status != "accepted" and (before != "0" or after != "0"):
            raise ValueError("Contradictory DHCPv6 PD result")
        if status == "parent-rejected" and not parent:
            raise ValueError("Global DHCPv6 PD command has no parent")
        if parent:
            parent_states.setdefault(parent, set()).add(status == "parent-rejected")
        if status == "accepted":
            if before != after:
                outcome = "changed"
            else:
                outcome = {"1": "matched", "0": "missing"}.get(before, "rewritten")
        else:
            outcome = status
        outcomes[key] = outcome
        counts[outcome] += 1
    if any(len(states) != 1 for states in parent_states.values()):
        raise ValueError("Inconsistent DHCPv6 PD parent result")
    return {"counts": dict(counts), "by_id": outcomes}


if __name__ == "__main__":
    if sys.argv[1:] == ["--variants"]:
        for key, parent, command in rows():
            for label, alt in variants(command).items():
                print(f"{key}|{label}|{parent}|{alt}")
        raise SystemExit(0)
    try:
        report = replay(Path(sys.argv[1]).read_bytes())
    except (IndexError, OSError, ValueError):
        print("Invalid DHCPv6 PD projection", file=sys.stderr)
        raise SystemExit(2)
    print(json.dumps(report, sort_keys=True))
