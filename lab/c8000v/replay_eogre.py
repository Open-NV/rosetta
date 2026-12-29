"""Review selected serial responses for the fixed autonomous EoGRE probe."""

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

PLAN = "74892a582fd71150d014efa31afe50a6bed04b16bbad3343f8efc17723e125df"
PATH = Path(__file__).with_name("eogre.psv")


def rows():
    spec = PATH.read_bytes()
    if hashlib.sha256(spec).hexdigest() != PLAN:
        raise ValueError("Unexpected EoGRE plan")
    return [line.split("|") for line in spec.decode("ascii").splitlines()]


def replay(payload):
    """Only return fixed plan IDs and discrete results, never serial output."""
    if not isinstance(payload, bytes) or len(payload) > 4096 or not payload.endswith(b"\n"):
        raise ValueError("Expected a complete EoGRE projection")
    counts = Counter()
    parents = {}
    for (key, parent, _), line in zip(rows(), payload[:-1].split(b"\n"), strict=True):
        match = re.fullmatch(rb"([a-z0-9-]+)\|(accepted|rejected|error)\|([01])\|([01])", line)
        if not match or match[1].decode("ascii") != key:
            raise ValueError("Unexpected EoGRE result")
        status = match[2].decode("ascii")
        a, b = match[3] == b"1", match[4] == b"1"
        if status != "accepted":
            if a or b:
                raise ValueError("Contradictory EoGRE result")
            state = status
        else:
            state = "changed" if a != b else "matched" if a else "missing"
        counts[state] += 1
        parents.setdefault(parent, {})[key] = state
    complete = [
        name
        for name, outcomes in parents.items()
        if name.startswith("interface Tunnel") and set(outcomes.values()) == {"matched"}
    ]
    return {"counts": dict(counts), "matched_tunnels": complete, "by_parent": parents}


if __name__ == "__main__":
    result = replay(Path(sys.argv[1]).read_bytes())
    print(json.dumps(result, indent=2))
