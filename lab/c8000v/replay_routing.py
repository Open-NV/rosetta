"""Replay bounded C8000V observations without handling console data."""

import hashlib
import json
import sys
from pathlib import Path

PLAN = Path(__file__).with_name("routing.psv")
PLAN_SHA256 = "fcb741f2c7c1104bdb8dbbd5d7c8ecc4511423ccb731e538264a78c10619b7a1"


def plan():
    data = PLAN.read_bytes()
    if hashlib.sha256(data).hexdigest() != PLAN_SHA256:
        raise ValueError("unrecognized routing plan")
    return [line.split("|") for line in data.decode("ascii").splitlines()]


def replay(path):
    data = Path(path).read_bytes()
    steps = plan()
    if not data.endswith(b"\n") or data.count(b"\n") != len(steps):
        raise ValueError("incomplete routing capture")
    seen = {}
    outcomes = {}
    for step, line in zip(steps, data[:-1].decode("ascii").split("\n"), strict=True):
        name, parent, _, command, alias = step
        key, status, base, first, second = line.split("|")
        if key != name or base != "absent":
            raise ValueError("unexpected order or nonempty baseline")
        valid = {"input", "absent"}
        if alias:
            valid.add("alias")
        if (
            status not in {"accepted", "rejected", "error", "skipped"}
            or not {first, second} <= valid
        ):
            raise ValueError("invalid routing observation")
        blocked = parent != "-" and seen[parent][0] != "accepted"
        if blocked != (status == "skipped"):
            raise ValueError("inconsistent command context")
        if parent != "-":
            for present, ancestor in zip((first, second), seen[parent][1:], strict=True):
                if present != "absent" and ancestor == "absent":
                    raise ValueError("missing readback context")
        seen[name] = status, first, second
        if first != second:
            grade = "unstable"
        elif status != "accepted":
            grade = status if first == "absent" else "conflict"
        elif first == "absent":
            grade = "unobserved"
        elif parent != "-" and outcomes[parent]["observed"] is None:
            grade = "unconfirmed-context"
        else:
            grade = first
        outcomes[name] = {
            "grade": grade,
            "observed": {"input": command, "alias": alias}.get(grade),
        }
    return outcomes


if __name__ == "__main__":
    print(json.dumps(replay(sys.argv[1]), indent=2))
