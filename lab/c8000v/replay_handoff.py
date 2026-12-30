"""Validate a redacted three-snapshot handoff result against its immutable plan."""

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

PLAN = "9aa521348ce939f1ae45f3bf7516803b763b2672cb5f9dbc7ac789fa66a0738c"
PATH = Path(__file__).with_name("handoff.psv")
_RECORD = re.compile(
    rb"([a-z0-9-]+)\|(accepted|(?:parent-)?(?:rejected|error))\|([01])\|([01])\|([01])"
)


def rows():
    spec = PATH.read_bytes()
    if hashlib.sha256(spec).hexdigest() != PLAN:
        raise ValueError("Unexpected handoff plan")
    return [line.split("|") for line in spec.decode("ascii").splitlines()]


def replay(payload):
    """Count only new, repeatable exact matches with an accepted prompt."""
    if not isinstance(payload, bytes) or len(payload) > 8192 or not payload.endswith(b"\n"):
        raise ValueError("Expected a complete handoff projection")
    outcomes = {}
    headers = {}
    for (key, parent, _, _), line in zip(rows(), payload[:-1].split(b"\n"), strict=True):
        record = _RECORD.fullmatch(line)
        if not record or record[1].decode("ascii") != key:
            raise ValueError("Unexpected handoff result")
        status, before, first, second = (item.decode("ascii") for item in record.groups()[1:])
        header = status if status.startswith("parent-") else "accepted"
        if parent:
            if headers.setdefault(parent, header) != header:
                raise ValueError("Inconsistent parent result")
        elif header != "accepted":
            raise ValueError("Unexpected parent on a global command")
        if status != "accepted":
            if before == "0" and "1" in (first, second):
                raise ValueError("New line after unsuccessful command")
            outcome = status
        elif first != second:
            outcome = "changed"
        elif before == "1":
            outcome = "pre-existing" if first == "1" else "disappeared"
        else:
            outcome = "matched" if first == "1" else "not-observed"
        outcomes[key] = outcome
    return {"counts": dict(Counter(outcomes.values())), "by_id": outcomes}


if __name__ == "__main__":
    print(json.dumps(replay(Path(sys.argv[1]).read_bytes()), indent=2))
