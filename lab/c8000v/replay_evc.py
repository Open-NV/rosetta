"""Replay bounded C8000V EVC observations without handling console data."""

import hashlib
import sys
from pathlib import Path

PLAN = Path(__file__).with_name("evc.psv")
PLAN_SHA256 = "75a08deefcc927b89bae560d2c006360091445d78a2ea25da33cd896ab83d9b8"


def plan():
    data = PLAN.read_bytes()
    if hashlib.sha256(data).hexdigest() != PLAN_SHA256:
        raise ValueError("unrecognized EVC plan")
    rows = [
        line.split("|")
        for line in data.decode("ascii").splitlines()
        if line and not line.startswith("#")
    ]
    if any(len(row) != 5 for row in rows):
        raise ValueError("invalid EVC plan shape")
    return rows


def replay(path):
    data = Path(path).read_bytes()
    steps = plan()
    if not data.endswith(b"\n") or data.count(b"\n") != len(steps):
        raise ValueError("incomplete EVC capture")
    seen = {}
    outcomes = {}
    for step, line in zip(steps, data[:-1].decode("ascii").split("\n"), strict=True):
        name, parent, _, command, alias = step
        key, status, base, first, second = line.split("|")
        if key != name or any(
            value not in {"present", "absent"} for value in (base, first, second)
        ):
            raise ValueError("unexpected EVC order or state")
        if status not in {"accepted", "rejected", "error", "skipped", "baseline"}:
            raise ValueError("invalid EVC command outcome")
        if name in {"interface", "no-ip"}:
            if status == "baseline" and base != "present":
                raise ValueError("unsubstantiated interface startup baseline")
            if status != "baseline" and base != "absent":
                raise ValueError("unexpected interface startup baseline")
        elif base != "absent":
            raise ValueError("candidate configuration existed before the probe")
        blocked = parent != "-" and seen[parent][0] not in {"accepted", "baseline"}
        if blocked != (status == "skipped"):
            raise ValueError("inconsistent EVC command context")
        if status == "baseline" and name not in {"interface", "no-ip"}:
            raise ValueError("baseline status outside startup interface defaults")
        if parent != "-" and any(
            child == "present" and owner != "present"
            for child, owner in zip((base, first, second), seen[parent][1:], strict=True)
        ):
            raise ValueError("EVC child observed without parent")
        if first != second:
            grade = "unstable"
        elif status == "baseline":
            grade = "baseline-default" if first == "present" else "conflict"
        elif status != "accepted":
            grade = status if first == "absent" else "conflict"
        else:
            grade = "readback" if first == "present" else "unobserved"
        outcomes[name] = {
            "grade": grade,
            "observed": {"readback": alias or command, "baseline-default": alias or command}.get(
                grade
            ),
        }
        seen[name] = (status, base, first, second)
    return outcomes


if __name__ == "__main__":
    for name, row in replay(sys.argv[1]).items():
        print(f"{name}: {row['grade']}")
